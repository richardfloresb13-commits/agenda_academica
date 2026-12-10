"""I04. Comprueba una actividad guardada desde el formulario real de Windows."""

import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from verificar import Acceptance, ROOT, check, local_minutes, serve

TITLE = "I04 Actividad desde Windows"
TOOLS = Path(__file__).resolve().parent


def compile_client(work):
    shutil.copytree(ROOT / "Fuentes", work / "Fuentes")
    powershell = shutil.which("pwsh") or shutil.which("powershell")
    subprocess.run([powershell, "-NoProfile", "-File", str(work / "Fuentes" / "Compilar.ps1")],
                   check=True, cwd=work, timeout=30)
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework/v4.0.30319/csc.exe"
    launcher = work / "EnsayoEntreRamos.exe"
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/codepage:65001",
                    "/reference:System.Windows.Forms.dll", "/reference:System.Web.Extensions.dll",
                    f"/reference:{work / 'Academia.exe'}", f"/out:{launcher}",
                    str(TOOLS / "ArranqueWinForms.cs")], check=True, timeout=30)
    return launcher


def wait_for_activity(test, client, work):
    deadline = monotonic() + 420
    while monotonic() < deadline:
        error = work / "error-ensayo"
        if error.is_file():
            raise RuntimeError(error.read_text(encoding="utf-8-sig"))
        response = test.get(client, "agenda")
        check(response.status_code, 200)
        matches = [row for row in response.json["activities"] if row["title"] == TITLE]
        if matches:
            check(len(matches), 1)
            return matches[0]
        sleep(0.6)
    raise TimeoutError("No se observa la actividad guardada desde Windows dentro de siete minutos.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--capturas", type=Path)
    parser.add_argument("--node", default="node")
    parser.add_argument("--version-prototipo", default="d0145ac")
    args = parser.parse_args()
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", args.version_prototipo + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()
    subprocess.run(["git", "diff", "--exit-code", commit, "--", "Academia.exe", "Fuentes", "Servidor"],
                   check=True, cwd=ROOT)
    captures = args.capturas.resolve() if args.capturas else None
    if captures:
        captures.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="entreramos-winforms-", ignore_cleanup_errors=True) as directory:
        work = Path(directory)
        test = Acceptance(work)
        launcher = compile_client(work)
        credentials = test.credentials("demo-1")
        fixture = work / "sesion-ensayo.json"
        fixture.write_text(json.dumps(dict(url=test.url, **credentials)), encoding="utf-8")
        client = test.login()
        agenda = test.get(client, "agenda").json
        check(sum(row["title"] == TITLE for row in agenda["activities"]), 0)
        subject = next(s for s in agenda["subjects"] if s["id"] == "demo-1-ramo")
        due = local_minutes((test.now + timedelta(days=1)).replace(hour=9, minute=0))
        browser_image = captures / "I04-lectura-web.png" if captures else None
        try:
            with serve(test.base, test.url):
                print(f"Abra {launcher}", flush=True)
                print(f"Nueva actividad: {TITLE}, {subject['name']}, Prueba, Media, {due}, aviso desactivado.",
                      flush=True)
                row = wait_for_activity(test, client, work)
                expected = dict(id=row["id"], title=TITLE, subject=subject["id"], subjectName=subject["name"],
                                due=due, type="Prueba", priority="Media", alarm_enabled=False)
                for field in ("title", "subject", "due", "type", "priority", "alarm_enabled"):
                    check(row[field], expected[field])
                run = subprocess.run([args.node, str(TOOLS / "confirmar_winforms.cjs")], input=json.dumps(
                    dict(url=test.url, credentials=credentials, expected=expected,
                         screenshot=str(browser_image) if browser_image else None)),
                    capture_output=True, encoding="utf-8", timeout=45,
                )
                if run.returncode:
                    raise RuntimeError(run.stderr.replace(credentials["rut"], "demo-1")
                                       .replace(credentials["password"], "[clave de ensayo]"))
                verified = json.loads(run.stdout)
                evidence = dict(caso="I04", estado="Satisfactoria", version_git=commit,
                                inicio_santiago=test.now.isoformat(timespec="minutes"),
                                entorno=dict(api=test.url, base="SQLite temporal", cuenta="demo-1",
                                             cliente="Academia.exe compilado en modo local",
                                             navegador=verified["navegador"]),
                                coincidencias_antes=0, coincidencias_despues=1,
                                lectura_http=verified["status"], datos={**expected, "id": verified["row"]["id"]})
                args.salida.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"I04 Satisfactoria. Chrome mostró una actividad con los valores esperados. HTTP {verified['status']}.",
                      flush=True)
                if captures:
                    print("Captura nativa: guarda I04-guardado-winforms.png en el directorio de capturas.", flush=True)
                    capture_deadline = monotonic() + 90
                    while not (captures / "I04-guardado-winforms.png").is_file() and monotonic() < capture_deadline:
                        sleep(0.5)
        finally:
            (work / "fin-ensayo").touch()
            for _ in range(20):
                if fixture.exists() or (work / "cerrado-ensayo").exists():
                    break
                sleep(0.25)


if __name__ == "__main__":
    main()
