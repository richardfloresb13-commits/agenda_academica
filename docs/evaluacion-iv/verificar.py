"""Ejecuta la matriz de aceptación local y registra los resultados por caso."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from secrets import token_urlsafe
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from time import monotonic, sleep
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "Servidor" / "Agenda-Academica-Servidor"
PASSWORD = token_urlsafe(18)
INVALID_PASSWORD = "incorrecta-ensayo"


def local_minutes(date):
    return date.strftime("%Y-%m-%dT%H:%M")


def check(actual, expected):
    if actual != expected:
        raise AssertionError(f"Se observó {actual!r}. Se esperaba {expected!r}.")
    return actual


def manage(action, path, *args):
    return subprocess.run(
        [sys.executable, str(SERVER / "gestionar.py"), action, *map(str, args)],
        env={**os.environ, "AGENDA_DB": str(path)}, check=True,
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    ).stdout.strip()


@contextmanager
def serve(base, url):
    process = subprocess.Popen(
        [sys.executable, str(SERVER / "gestionar.py"), "servir"],
        env={**os.environ, "AGENDA_DB": str(base)},
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Waitress finalizó antes de responder.")
            try:
                with urlopen(url + "/health", timeout=0.5) as response:
                    check(response.status, 200)
                break
            except URLError:
                sleep(0.1)
        else:
            raise RuntimeError("Waitress no respondió en el tiempo previsto.")
        yield
    finally:
        process.terminate()
        process.wait(timeout=5)


class Acceptance:
    def __init__(self, workspace):
        self.workspace = workspace
        self.base = workspace / "agenda.sqlite3"
        with closing(socket.socket()) as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.origin = f"http://127.0.0.1:{port}"
        self.url = self.origin + "/entreramos"
        os.environ.update(
            AGENDA_ENV="test", AGENDA_DB=str(self.base), PUBLIC_URL=self.url,
            BIND="127.0.0.1", PORT=str(port), PYTHONIOENCODING="utf-8",
        )
        sys.path.insert(0, str(SERVER))
        from gestionar import demo
        from renovar_demo import sample_rut
        from storage import dv, load_catalog, migrate

        migrate()
        load_catalog()
        with patch("gestionar.secrets.token_urlsafe", return_value=PASSWORD):
            demo()
        from app import app

        self.app = app
        self.accounts = {f"demo-{i}": sample_rut(f"demo-{i}") for i in range(1, 9)}
        self.new_rut = "98222001-" + dv("98222001")
        self.now = datetime.now(ZoneInfo("America/Santiago")).replace(second=0, microsecond=0)
        self.due = (self.now + timedelta(days=30)).replace(hour=10, minute=0)
        self.reminder = self.due - timedelta(days=1, minutes=30)

    def post(self, client, route, payload):
        return client.post(
            "/entreramos/api/" + route, json=payload, base_url=self.origin,
            headers={"X-Agenda-Request": "agenda", "Origin": self.origin},
        )

    def get(self, client, route):
        return client.get("/entreramos/api/" + route, base_url=self.origin)

    def credentials(self, account, password=PASSWORD):
        return {"rut": self.accounts[account], "password": password}

    def login(self, account="demo-1"):
        client = self.app.test_client()
        check(self.post(client, "login", self.credentials(account)).status_code, 200)
        return client

    def activity(self, client, record_id):
        agenda = self.get(client, "agenda").json
        return next(row for row in agenda["activities"] if row["id"] == record_id)

    def activity_data(self, token, title, **options):
        return dict(
            action="new-activity", token=token, subject="demo-1-ramo", title=title,
            type="Trabajo", priority="Media", due=local_minutes(self.due),
            alarm_enabled=False,
        ) | options

    def save(self, client, data):
        response = self.post(client, "change", data)
        if response.status_code != 200:
            raise AssertionError(f"El servidor devolvió HTTP {response.status_code}: {response.json}")
        return response.json["id"]

    def registration(self):
        client = self.app.test_client()
        data = dict(first="Prueba", last="Evaluación", email="eval4@example.invalid",
                    rut=self.new_rut, password=PASSWORD, confirm=PASSWORD)
        wrong = self.new_rut[:-1] + "!"
        invalid = self.post(client, "register", data | {"rut": wrong})
        valid = self.post(client, "register", data)
        check((invalid.status_code, valid.status_code, valid.json["pending"]), (400, 200, False))
        check(self.post(client, "login", {"rut": self.new_rut, "password": PASSWORD}).status_code, 200)
        profile = check(self.get(client, "session").json["user"]["perfil"], "Estudiante")
        return f"REG-01 con dígito «!» devolvió HTTP 400. REG-01 con dígito válido obtuvo HTTP 200, pending=false y perfil {profile} al ingresar."

    def curriculum(self):
        client = self.login("demo-4")
        plan = "uchile-derecho"
        courses = self.get(client, f"malla?plan={plan}").json["courses"]
        selected = sorted(row["id"] for row in courses if row["term"] == 1)
        foreign = next(row["id"] for row in courses if row["term"] == 2)
        data = dict(plan=plan, institution="UNIVERSIDAD DE CHILE", career="DERECHO", semester=1)
        invalid = self.post(client, "perfil", data | {"courses": selected + [foreign]})
        valid = self.post(client, "perfil", data | {"courses": selected})
        actual = self.get(client, "plan").json
        enrolled = sorted(row["course"] for row in actual["enrolled"] if row["course"].startswith(plan + "/"))
        check((invalid.status_code, valid.status_code, actual["semester"], enrolled),
              (400, 200, 1, selected))
        self.curriculum_inputs = {"semestre_1": selected, "semestre_2": foreign}
        return f"Con {foreign} devolvió HTTP 400. La solicitud válida devolvió HTTP 200 y dejó inscritos {len(enrolled)} ramos del semestre 1."

    def schedule(self):
        client = self.login()
        data = dict(subject="demo-1-ramo", day=6, start="14:40", finish="15:25")
        invalid = self.post(client, "slot", data | {"finish": "14:40"})
        valid = self.post(client, "slot", data)
        slots = self.get(client, "agenda").json["slots"]
        actual = [(slot["day"], slot["start"], slot["finish"]) for slot in slots if slot["start"] == "14:40"]
        check((invalid.status_code, valid.status_code, actual), (400, 200, [(6, "14:40", "15:25")]))
        return "El término igual al inicio devolvió HTTP 400. La agenda devolvió exactamente una clase nueva, sábado de 14:40 a 15:25."

    def deadline(self):
        client = self.login()
        data = self.activity_data("eval4-fecha", "Entrega en el futuro")
        past = local_minutes(self.now)
        invalid = self.post(client, "change", data | {"due": past})
        record = self.activity(client, self.save(client, data))
        check((invalid.status_code, record["due"]), (400, data["due"]))
        return f"La entrega en el minuto actual ({past}) devolvió HTTP 400. La entrega futura se guardó con {record['due']}."

    def alert_time(self):
        client = self.login()
        reminder = local_minutes(self.reminder)
        data = self.activity_data("eval4-aviso", "Entrega con aviso", alarm_enabled=True, reminder=reminder)
        later = local_minutes(self.due + timedelta(minutes=1))
        invalid = self.post(client, "change", data | {"reminder": later})
        record_id = self.save(client, data)
        task = self.activity(client, record_id)
        edit = data | dict(action="edit-activity", id=record_id, revision=task["revision"],
                           due=local_minutes(self.due + timedelta(days=2)),
                           reason="Ajustar la entrega", token="eval4-aviso-editar")
        self.save(client, edit)
        saved = self.activity(self.login(), record_id)
        check((invalid.status_code, saved["due"], saved["reminder_local"]), (400, edit["due"], reminder))
        return f"El aviso posterior devolvió HTTP 400. Al ingresar de nuevo, la entrega era {saved['due']} y el aviso seguía en {reminder}."

    def lifecycle(self):
        client = self.login()
        record_id = self.save(client, self.activity_data("eval4-ciclo", "Ciclo de entrega"))
        results = []
        for action, reason in (("complete", "Entrega revisada"), ("reopen", "Falta un anexo")):
            task = self.activity(client, record_id)
            self.save(client, dict(action=action, reason=reason, token="eval4-ciclo-" + action,
                                   id=record_id, revision=task["revision"]))
            results.append(self.activity(client, record_id)["completed"])
        history = self.get(client, "agenda").json["history"]
        logged = {e["action"]: e["reason"] for e in history if e["recordId"] == record_id}
        check((results, logged.get("complete"), logged.get("reopen")), ([1, 0], "Entrega revisada", "Falta un anexo"))
        return "Al cerrar, completed=1. Al reabrir, completed=0. El historial conservó ambos motivos."

    def catalog(self):
        client = self.login()
        valid = self.get(client, "ofertas?q=derecho")
        absent = self.get(client, "ofertas?q=eval4-sin-oferta-999")
        check((valid.status_code, absent.status_code, absent.json), (200, 200, []))
        check(1 <= len(valid.json) <= 50 and all("derecho" in r["career"].lower() for r in valid.json), True)
        return f"«derecho» devolvió {len(valid.json)} filas con Derecho en la carrera. «eval4-sin-oferta-999» devolvió 0."

    def calendar_file(self):
        client = self.login()
        data = self.activity_data("eval4-ics", "Exposición, sección A")
        record_id = self.save(client, data)
        response = self.get(client, "ics")
        check((response.status_code, response.mimetype), (200, "text/calendar"))
        lines = response.get_data(as_text=True).splitlines()
        start = lines.index("UID:" + record_id + "@agenda.invalid")
        utc = self.due.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        check((lines[0], lines[start + 2:start + 4], lines[-1]),
              ("BEGIN:VCALENDAR", ["DTSTART:" + utc, r"SUMMARY:Exposición\, sección A"], "END:VCALENDAR"))
        return f"El ICS devolvió HTTP 200 y text/calendar. Incluyó el evento con la coma escapada y DTSTART:{utc}."

    def mount(self):
        client = self.app.test_client()
        page = client.get("/entreramos/login", base_url=self.origin)
        assets = [client.get("/entreramos/" + name, base_url=self.origin).status_code
                  for name in ("style.css", "app.js")]
        outside = client.get("/login", base_url=self.origin).status_code
        login = self.post(client, "login", self.credentials("demo-1"))
        cookie = client.get_cookie("entreramos_session", domain="127.0.0.1", path="/entreramos")
        check((page.status_code, assets, outside, login.status_code, cookie.path,
               self.get(client, "session").status_code), (200, [200, 200], 404, 200, "/entreramos", 200))
        check('content="/entreramos/"' in page.get_data(as_text=True), True)
        return "Formulario, CSS, JavaScript y sesión respondieron HTTP 200 bajo /entreramos. La cookie quedó en /entreramos y /login devolvió 404."

    def no_session(self):
        response = self.get(self.app.test_client(), "agenda")
        check((response.status_code, response.json), (401, {"error": "Inicia sesión para continuar."}))
        return "HTTP 401. El cuerpo solo incluyó «Inicia sesión para continuar.», sin datos académicos."

    def administrator(self):
        student = self.get(self.login(), "alumnos")
        manager = self.get(self.login("demo-6"), "alumnos")
        check((student.status_code, "items" in student.json, manager.status_code), (403, False, 200))
        check(len(manager.json["items"]) > 0, True)
        return f"Estudiante recibió HTTP 403 sin listado. Administrador recibió HTTP 200 con {len(manager.json['items'])} fichas."

    def tutor(self):
        client = self.login("demo-5")
        assigned = self.get(client, "agenda?owner=demo-1")
        other = self.get(client, "agenda?owner=demo-2")
        denied = self.post(client, "change", self.activity_data("eval4-tutor", "Prueba de tutor", owner="demo-1"))
        check((assigned.status_code, other.status_code, denied.status_code), (200, 403, 403))
        check(any(item["title"] == "Entrega de Antonia" for item in assigned.json["activities"]), True)
        return "La agenda asignada devolvió HTTP 200 e incluyó «Entrega de Antonia». La agenda ajena y la escritura devolvieron HTTP 403."

    def lock(self):
        from app import time

        active = self.login("demo-2")
        client = self.app.test_client()
        credentials = self.credentials("demo-2")
        wrong = credentials | {"password": INVALID_PASSWORD}
        with patch.object(time, "time", return_value=self.now.timestamp()):
            responses = [self.post(client, "login", wrong).status_code for _ in range(4)]
            before = self.get(active, "session").status_code
            fifth = self.post(client, "login", wrong).status_code
            after = self.get(active, "session").status_code
            locked = self.post(client, "login", credentials).status_code
        check((responses, before, fifth, after, locked), ([401] * 4, 200, 401, 401, 423))
        with patch.object(time, "time", return_value=self.now.timestamp() + 900):
            resumed = check(self.post(client, "login", credentials).status_code, 200)
        return f"Cuatro fallos devolvieron 401 con sesión vigente. El quinto revocó la sesión (401) y el acceso válido recibió 423. A los 15 minutos exactos respondió {resumed}."

    def concurrent_edits(self):
        clients = [self.login(), self.login()]
        base = self.activity_data("eval4-concurrencia", "Edición concurrente")
        record_id = self.save(clients[0], base)
        current = self.activity(clients[0], record_id)["revision"]
        barrier = Barrier(2, timeout=5)

        def edit(index):
            payload = base | dict(action="edit-activity", id=record_id, revision=current,
                                  reason="Actualizar texto", title=f"Edición {index + 1}",
                                  token=f"eval4-concurrencia-{index + 1}")
            barrier.wait()
            return self.post(clients[index], "change", payload).status_code, payload

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(edit, range(2)))
        check(sorted(code for code, _ in results), [200, 409])
        winner = next(payload for code, payload in results if code == 200)
        check(self.save(clients[0], winner), record_id)
        task = self.activity(clients[0], record_id)
        check((task["title"], task["revision"]), (winner["title"], current + 1))
        return f"Las ediciones devolvieron {results[0][0]} y {results[1][0]}, respectivamente. Quedó «{task['title']}» en revisión {task['revision']}, incluso después del reintento."

    def single_alarm(self):
        import avisos

        first, second = self.login(), self.login()
        data = self.activity_data("eval4-aviso-unico", "Aviso entre dos sesiones", alarm_enabled=True,
                                  reminder=local_minutes(self.reminder))
        record_id = self.save(first, data)

        def alert(client):
            return next(a for a in self.get(client, "avisos").json["items"] if a["activity"] == record_id)

        item = alert(first)
        check(item["state"], "scheduled")
        request = {"generation": item["generation"]}
        with patch.object(avisos, "now", return_value=item["scheduled_at"]):
            check(alert(second)["state"], "due")
            a = self.post(first, "avisos/claim", request).json["claimed"]
            b = self.post(second, "avisos/claim", request).json["claimed"]
            read = self.post(second, "avisos/read", request).json["read"]
            check((a, b, read, alert(first)["state"]), (True, False, True, "read"))
        return "Estados scheduled → due → read. La primera sesión obtuvo claimed=true y la segunda claimed=false. La lectura se reflejó en ambas."

    def restore_database(self):
        client = self.login()
        data = self.activity_data("eval4-restaurar", "Entrega restaurada", alarm_enabled=True,
                                  reminder=local_minutes(self.reminder))
        record_id = self.save(client, data)
        backup = self.workspace / "respaldo.sqlite3"
        restored = self.workspace / "restaurada.sqlite3"
        manage("respaldo", self.base, backup)
        manage("restaurar", restored, backup)
        audit = check(manage("auditar", restored), "Integridad: ok Errores de relación: 0")
        with closing(sqlite3.connect(restored)) as connection:
            row = connection.execute(
                "SELECT a.title, a.due, a.reminder, s.scheduled_at FROM activities a "
                "JOIN alarms s ON s.activity=a.id WHERE a.id=?", (record_id,),
            ).fetchone()
        check(row, (data["title"], data["due"], data["reminder"], int(self.reminder.timestamp())))
        return f"La copia restaurada conservó «{row[0]}», entrega {row[1]} y aviso {row[2]}. {audit}."

    def invalid_import(self):
        client = self.login()
        blob = self.get(client, "backup").json
        valid = blob["activities"][0] | {"id": "eval4-import-valida", "title": "Fila válida", "reminder": ""}
        invalid = valid | {"id": "eval4-import-invalida", "subject": "ramo-ausente"}
        response = self.post(client, "import", {"backup": blob | {"activities": [valid, invalid]}})
        rows = self.get(client, "agenda").json["activities"]
        saved = [row["id"] for row in rows if row["id"] in (valid["id"], invalid["id"])]
        check((response.status_code, saved), (404, []))
        return f"El lote se rechazó con HTTP {response.status_code} («{response.json['error']}»). La consulta posterior encontró 0 de las 2 filas."

    def browser(self, node, capture_dir):
        inputs = dict(url=self.url, credentials=self.credentials("demo-1"),
                      due=local_minutes(self.due), wrongPassword=INVALID_PASSWORD,
                      captureDirectory=str(capture_dir) if capture_dir else None)
        with serve(self.base, self.url):
            result = subprocess.run([node, str(Path(__file__).with_name("navegador.cjs"))],
                                    input=json.dumps(inputs), capture_output=True,
                                    encoding="utf-8", check=True, timeout=60)
        return json.loads(result.stdout)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--node", default="node")
    parser.add_argument("--capturas", type=Path, help="Guarda capturas de I01, U01 y U02 en este directorio")
    parser.add_argument("--version-prototipo", default="HEAD", help="Commit que contiene la versión probada")
    args = parser.parse_args()
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", args.version_prototipo + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()
    subprocess.run(["git", "diff", "--exit-code", commit, "--", "Academia.exe", "Fuentes", "Servidor"],
                   cwd=ROOT, check=True)
    trials = {
        "F01": "registration", "F02": "curriculum", "F03": "schedule", "F04": "deadline",
        "F05": "alert_time", "F06": "lifecycle", "F07": "catalog", "I02": "calendar_file",
        "I03": "mount", "S01": "no_session", "S02": "administrator", "S03": "tutor",
        "S04": "lock", "C01": "concurrent_edits", "C02": "single_alarm",
        "R01": "restore_database", "R02": "invalid_import",
    }
    with TemporaryDirectory(prefix="entreramos-eval4-") as temp:
        test = Acceptance(Path(temp))
        cases = {}
        for case, method in trials.items():
            start = monotonic()
            try:
                observation = getattr(test, method)()
                status = "Satisfactoria"
            except Exception as exc:
                observation = f"{type(exc).__name__}: {exc}"
                status = "Fallida"
            cases[case] = dict(estado=status, obtenido=observation, segundos=round(monotonic() - start, 3))
        capture_dir = args.capturas.resolve() if args.capturas else None
        if capture_dir:
            capture_dir.mkdir(parents=True, exist_ok=True)
        browser = test.browser(args.node, capture_dir)
        cases.update(browser["casos"])
        replacements = {rut: account for account, rut in test.accounts.items()}
        replacements.update({test.new_rut: "REG-01", test.new_rut[:-1] + "!": "REG-01 con dígito «!»",
                             PASSWORD: "[clave de ensayo]", INVALID_PASSWORD: "[clave inválida]"})
        for result in cases.values():
            for value, alias in replacements.items():
                result["obtenido"] = result["obtenido"].replace(value, alias)
        evidence = {
            "version_git": commit,
            "inicio_santiago": test.now.isoformat(timespec="minutes"),
            "entrega_santiago": local_minutes(test.due),
            "aviso_santiago": local_minutes(test.reminder),
            "caso_registro": "REG-01", "cuentas_sinteticas": list(test.accounts),
            "seleccion_malla": getattr(test, "curriculum_inputs", {}),
            "ambiente": {"sistema": platform.platform(), "python": platform.python_version(),
                         "sqlite": sqlite3.sqlite_version, "flask": version("flask"),
                         "waitress": version("waitress"), "chromium": browser["navegador"],
                         "node": browser["node"], "playwright": browser["playwright"], "url": test.url},
            "casos": dict(sorted(cases.items())),
        }
        if capture_dir:
            evidence["capturas"] = browser["capturas"]
        args.salida.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for case, result in evidence["casos"].items():
            print(case, result["estado"], result["obtenido"])
        return int(any(result["estado"] != "Satisfactoria" for result in cases.values()))


if __name__ == "__main__":
    raise SystemExit(run())
