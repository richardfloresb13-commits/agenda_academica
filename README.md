# EntreRamos

EntreRamos es una agenda académica para organizar clases, actividades, mallas y avisos. La aplicación de Windows y la versión web guardan los datos en la misma base SQLite en Alwaysdata. Al iniciar sesión con tu cuenta desde otro equipo, verás los cambios que guardaste.

## Abrir la aplicación

- **Windows.** Extrae el ZIP y abre `Academia.exe` con .NET Framework 4.8. El ejecutable viene conectado a Alwaysdata. [Descargar EntreRamos para Windows](https://github.com/richardfloresb13-commits/agenda_academica/releases/download/windows-2026.12.03/EntreRamos-Windows-Alwaysdata.zip)
- **Navegador.** Abre EntreRamos directamente desde cualquier equipo con internet. [Abrir EntreRamos](https://alexanderpaz.alwaysdata.net/entreramos/)
- **Código fuente.** En GitHub, **Code → Download ZIP** incluye el código y la misma compilación conectada de Windows. [Descargar el código de la rama principal](https://github.com/richardfloresb13-commits/agenda_academica/archive/refs/heads/main.zip)

En ambas versiones se ingresa con RUT y contraseña. Para crear una cuenta en el sitio publicado, solicita una invitación a Administración y espera su activación. Las cuentas de presentación se entregan por separado.

## Cómo usar EntreRamos

1. En **Mi malla**, selecciona institución, carrera y plan. Al guardar, se cargan los ramos disponibles de ese plan. Puedes revisar la malla por semestre. Las carreras con malla pendiente quedan identificadas como tales. [Cobertura del catálogo](Servidor/Agenda-Academica-Servidor/COBERTURA.md)
2. En **Horario**, agrega una clase eligiendo su ramo, día de la semana y horas de inicio y término. El **Calendario** muestra las clases recurrentes del día seleccionado y una banderita en las fechas con actividades.
3. Crea una **Nueva actividad** con un ramo y una fecha y hora de entrega. Con **Activar aviso**, elige por separado cuándo quieres recibir el recordatorio, usando la hora de Santiago.
4. En **Avisos**, revisa los recordatorios y activa el sonido. La web recupera avisos pendientes al abrir la sesión. En Windows, con una sesión académica activa, la aplicación puede seguir en el área de notificaciones al cerrar la ventana. **Salir de EntreRamos** finaliza el proceso.

Para comprobar la sincronización, guarda una actividad en Windows y entra con el mismo RUT desde otro navegador o equipo. La actividad quedará disponible en **Actividades** y en el día de su entrega en **Calendario**.

## Perfiles y acceso

| Perfil | Acceso |
|---|---|
| Estudiante y docente | Consultan su malla, gestionan su agenda y reciben sus propios avisos. |
| Tutor académico | Consulta el contenido académico de agendas asignadas. La bandeja de avisos pertenece a su destinatario. |
| Coordinación académica | Gestiona solicitudes de revisión de mallas. |
| Administrador | Consulta fichas y mallas de alumnos, controla acceso, revisa motivos y gestiona invitaciones. |

El servidor reconoce el perfil al iniciar sesión. Cinco contraseñas incorrectas seguidas activan un bloqueo de 15 minutos para las cuentas de uso académico. Administración puede levantarlo antes del vencimiento desde **Alumnos** o **Personas**. Las cuentas administradoras están exentas del bloqueo por cuenta y siguen sujetas al límite de intentos por IP.

## Desarrollo y operación

El cliente de Windows usa C# y WinForms. La interfaz web usa HTML, CSS y JavaScript. Ambos clientes usan una API Flask con SQLite. Alwaysdata ejecuta la API como sitio Python WSGI en `/entreramos`. Para desarrollo local, la API se sirve con Waitress.

- [API, rutas y arranque local](Servidor/Agenda-Academica-Servidor/README.md)
- [Despliegue en Alwaysdata, respaldo y recuperación](Servidor/Agenda-Academica-Servidor/GUIA_SERVIDOR.md)
- [Pruebas de la entrega y resultados](Servidor/Agenda-Academica-Servidor/PRUEBAS.md)
- [Evaluación IV de Ingeniería de Software](docs/evaluacion-iv/README.md)
- [Ficha en móvil](docs/ficha-360.png) · [Alumnos en escritorio](docs/alumnos-escritorio.png) · [Aviso en móvil](docs/aviso-360.png)

En PowerShell, ejecuta `.\Fuentes\Compilar.ps1` para reconstruir el cliente de desarrollo. Agrega `-Publicado` para integrar la dirección de Alwaysdata. Los cambios de código que subas a GitHub se incorporan al sitio web cuando se despliega una nueva versión en Alwaysdata.
