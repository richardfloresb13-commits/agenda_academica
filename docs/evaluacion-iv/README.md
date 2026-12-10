# Evaluación IV de Ingeniería de Software

El informe documenta **23 comprobaciones** con EntreRamos, versión `d0145ac` de `main`. El total es **23 satisfactorias, 0 fallidas y 0 pendientes**. Las 21 de la matriz local cubren la API, la web y la integración WinForms–web con bases SQLite temporales. Las dos comprobaciones complementarias corresponden a Alwaysdata. La suite habitual del servidor también aprobó 22 pruebas, reportadas por separado.

- [Informe de evaluación en Word](Informe-Evaluacion-IV-EntreRamos.docx)
- [Anexo A. Registro consolidado de los 21 casos locales y las 2 comprobaciones de Alwaysdata](resultados.json)
- [Anexo B. Consultas públicas en Alwaysdata y comprobación del paquete Windows](resultados-publicacion.json)
- [Anexo C. Capturas de la repetición en Chrome](capturas/registro.json)
- [Anexo D. Resultado I04 del guardado en Windows y la lectura en Chrome](caso-I04.json)
- [Anexo E. Resultado P02 de la sincronización Windows–web en Alwaysdata](caso-P02.json)
- [Anexo F. Resultado P01 de los permisos por perfil en Alwaysdata](caso-P01.json)
- [Registro de ejecución original de los 20 casos automatizados](resultados-automatizados.json)

Estos archivos forman parte de la rama `codex/evaluacion-iv` del [pull request #2](https://github.com/richardfloresb13-commits/agenda_academica/pull/2).

## Resultados de la matriz local por tipo

| Tipo | Casos | Satisfactorias | Fallidas | Pendientes | Comprobaciones |
| --- | --- | ---: | ---: | ---: | --- |
| Funcional | F01–F07 | 7 | 0 | 0 | Registro, malla, horario, plazos, avisos, estados y catálogo |
| Integración | I01–I04 | 4 | 0 | 0 | Guardado web y lectura por API, exportación ICS, rutas de la subruta WSGI y sincronización Windows–web |
| Seguridad | S01–S04 | 4 | 0 | 0 | Sesión, fichas, permisos del tutor y umbral de bloqueo |
| Confiabilidad | C01–C02 | 2 | 0 | 0 | Conflictos de edición, reintentos y entrega única de avisos |
| Recuperación | R01–R02 | 2 | 0 | 0 | Restauración de SQLite y rechazo completo de un lote inválido |
| Usabilidad | U01–U02 | 2 | 0 | 0 | Ingreso por teclado y calendario a 360 px |
| **Total local** | | **21** | **0** | **0** | |

## Evidencia y alcance en Alwaysdata

En esta evaluación, la página y el punto de salud respondieron con HTTP 200. La consulta de sesión sin autenticación devolvió 401 y una ruta inexistente devolvió 404. El ejecutable del release coincidió con el incluido en el repositorio. El guardado de I04 se ejecutó en una base temporal local.

La documentación del proyecto del 3 de diciembre de 2026 registra que Windows leyó una actividad creada en la web y que luego una sesión web independiente leyó una edición guardada desde Windows en Alwaysdata. Es un antecedente de la entrega publicada. [Registro de pruebas publicado el 3 de diciembre](https://github.com/richardfloresb13-commits/agenda_academica/blob/d0145ac7deba31b745bdd16bee136e467eb69428/Servidor/Agenda-Academica-Servidor/PRUEBAS.md#entrega-publicada-el-3-de-diciembre-de-2026)

| Caso | Estado en esta evaluación | Resultado observado |
| --- | --- | --- |
| P01. Acceso y permisos por perfil | Satisfactoria. Ejecutada el 10 de diciembre de 2026. | Con la sesión de estudiante, la página de administración volvió a Hoy y la API del listado devolvió «Permiso de administración requerido». Con la sesión de administrador se cargó el listado de Alumnos. [Registro de P01](caso-P01.json) |
| P02. Sincronización Windows–web | Satisfactoria. Ejecutada el 9 de diciembre de 2026. | Una actividad creada desde WinForms apareció al recargar la web de Alwaysdata con la misma cuenta. Coincidieron el título, el ramo, el plazo y la prioridad. [Registro de P02](caso-P02.json) |

## Capturas de ejecución

El Anexo C contiene cinco capturas de una repetición en Chrome. El Anexo D muestra I04 en local. Los anexos E y F documentan P02 y P01 en Alwaysdata.

| Caso | Capturas |
| --- | --- |
| I01 | [Actividad guardada](capturas/I01-actividad-guardada.png) |
| U01 | [Mensaje de error de acceso](capturas/U01-error-ingreso.png) y [pantalla Hoy tras corregir la clave](capturas/U01-ingreso-recuperado.png) |
| U02 | [Clase del sábado 5](capturas/U02-calendario-sabado-1.png) y [la misma clase el sábado 12](capturas/U02-calendario-sabado-2.png) |
| I04 | [Actividad guardada en WinForms](capturas/I04-guardado-winforms.png) y [lectura desde Chrome](capturas/I04-lectura-web.png) |
| P02 | [Actividad guardada en WinForms](capturas/P02-alwaysdata-windows.png) y [lectura desde la web de Alwaysdata](capturas/P02-alwaysdata-web.png) |
| P01 | [Denegación al estudiante](capturas/P01-estudiante-denegado.png) y [listado habilitado a la administración](capturas/P01-administracion-alumnos.png) |

En U01 se cubren los campos de RUT y contraseña. Las capturas de P02 se recortan al área de la actividad. En P01 se ocultan los datos personales del listado administrativo. Los archivos tienen fecha y sumas SHA-256 en el [registro de la repetición](capturas/registro.json), el [resultado I04](caso-I04.json), el [resultado P02](caso-P02.json) y el [resultado P01](caso-P01.json).

## Datos de ensayo de F01

`REG-01` es el registro sintético «Prueba Evaluación», con correo `eval4@example.invalid`. [El generador en `verificar.py`](verificar.py) toma una base de RUT fija y calcula su dígito con `dv`. El método `registration` prueba el valor generado y una variante que reemplaza el dígito por `!`. Usa la misma clave temporal para contraseña y confirmación en el formulario de alta.

## Repetir la matriz

Ejecuta los comandos desde la raíz del repositorio en PowerShell. Se requiere Python 3.12, Node.js con npm y Chrome instalado.

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r Servidor/Agenda-Academica-Servidor/requirements.txt
$agendaHerramientas = Join-Path $env:TEMP 'entreramos-evaluacion-iv'
npm install --prefix $agendaHerramientas playwright@1.62.1
$env:NODE_PATH = Join-Path $agendaHerramientas 'node_modules'
& .\.venv\Scripts\python.exe docs/evaluacion-iv/verificar.py --version-prototipo d0145ac --salida (Join-Path $agendaHerramientas 'resultados-automatizados.json') --capturas (Join-Path $agendaHerramientas 'capturas')
```

El verificador crea una base de datos temporal, usa un puerto libre en `127.0.0.1` y controla Chrome con Playwright. Las fechas de los casos se calculan en la zona de Santiago a partir del momento de la ejecución. Los identificadores de los casos coinciden con el informe.

### Repetir I04 en Windows

Se requiere Windows con .NET Framework 4.8 o posterior, además del entorno Python y Playwright preparado arriba. La ejecución registrada usa 4.8.1.

```powershell
& .\.venv\Scripts\python.exe docs/evaluacion-iv/verificar_winforms.py --salida (Join-Path $agendaHerramientas 'caso-I04.json')
```

Abre el ejecutable temporal que indica el comando. El arranque autentica la cuenta sintética contra la API local y abre el formulario original de Academia.exe. En **Nueva actividad**, completa los valores mostrados en la terminal y guarda desde la interfaz. El verificador abre Chrome con otra sesión y comprueba que la web y su API leen una sola actividad con el mismo identificador y datos. El parámetro `--capturas` permite guardar la captura de Chrome. Para incorporar la captura nativa durante el ensayo, guarda en ese mismo directorio `I04-guardado-winforms.png` cuando la lista de Windows muestre la actividad.

La suite habitual del servidor se ejecuta por separado con `python -m unittest -v test_servidor` desde `Servidor/Agenda-Academica-Servidor`, usando el mismo entorno virtual.
