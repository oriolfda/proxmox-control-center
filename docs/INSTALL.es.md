# Instalación de Proxmox Control Center

[English](INSTALL.md) · [Català](INSTALL.ca.md) · [Español](INSTALL.es.md) · [Galego](INSTALL.gl.md) · [Euskara](INSTALL.eu.md)

Esta guía permite instalar Proxmox Control Center (PCC). No instala aplicaciones de Descubrir ni prepara hosts Docker para aplicaciones.

## Instalación inicial desde Proxmox VE

En el nodo Proxmox de destino, como root, descarga y revisa el punto de entrada:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

El instalador interactivo enumera los CT (contenedores) locales en ejecución o crea un CT Debian 12/13 sin privilegios utilizando almacenamiento y un puente de red activos. Si no existe una plantilla compatible descargada, ofrece descargar una plantilla oficial de Proxmox. Elige DHCP o IPv4 fija/CIDR y puerta de enlace. En los CT nuevos, Docker Engine y Compose v2 se instalan desde el repositorio Debian firmado de Docker. Un CT Debian existente en ejecución sin Docker puede prepararse tras confirmación explícita, siempre que sus funcionalidades LXC ya sean compatibles. Se reutilizan las instalaciones Docker operativas; se rechazan las parciales o no operativas y nunca se modifica la configuración LXC existente.

El instalador resuelve main a un commit inmutable antes de descargar PCC. La ruta de destino es `/opt/proxmox-control-center`. Solo se puede reanudar una instalación incompleta con un marcador de estado propio del instalador, conservando el commit y el puerto fijados. Se rechazan los directorios desconocidos y las instalaciones completadas. No se destruye ningún CT. Si la preparación de Docker falla antes de crear el marcador, revisa y repara Docker primero. Utiliza la URL mostrada tras la comprobación de salud para completar la configuración inicial web de PCC.

Esta versión solo admite el nodo local. Para probar cambios de QA no hace falta clonar el repositorio:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o /tmp/pcc-install-qa.sh && bash /tmp/pcc-install-qa.sh --ref qa
```

Elige un CT nuevo y desechable con un ID libre y el nombre de host `pcc-install-test`. Comprueba la URL mostrada, `/api/health` y la configuración inicial. Ejecuta de nuevo el mismo comando, selecciona ese CT y comprueba que las instalaciones completadas se rechazan. Para probar la reanudación, interrumpe una instalación desechable durante la compilación con Compose y vuelve a seleccionar el CT. Comprueba que se conservan el commit fijado, los datos existentes y el puerto. Nunca uses producción ni un CT con servicios existentes para realizar pruebas de interrupción.

## Requisitos previos

- Host Linux.
- Docker Engine instalado y utilizable por el usuario actual.
- Docker Compose v2 (`docker compose ...`).
- Al menos 2 GiB de disco libre para la compilación inicial y la ejecución.
- Un puerto TCP disponible para la interfaz web.
- Arquitectura de CPU compatible: `amd64`/`x86_64` o `arm64`/`aarch64`.

El instalador local para un host Docker no instala Docker automáticamente ni solicita valores de Proxmox, TrueNAS, Nginx Proxy Manager, host Docker, ID de CT, almacenamiento, clave SSH o token API. Estos corresponden a la configuración inicial web y a los asistentes posteriores de los proveedores.

## Instalación

Desde una copia recién clonada del repositorio:

```bash
./install.sh
```

El instalador ejecuta comprobaciones previas, crea directorios persistentes locales, compila las dos imágenes Docker, inicia los servicios con Docker Compose y espera a que `/api/health` responda.

El contenedor auxiliar renderer mantiene su entorno de ejecución restringido: sistema de archivos de solo lectura, `network_mode: none`, `cap_drop: ALL`, `no-new-privileges`, límites de memoria y PID, y únicamente el directorio compartido del socket Unix montado desde `data/renderer-run`.

De forma predeterminada utiliza el puerto `8080` si está disponible. Para elegir un puerto explícitamente:

```bash
./install.sh --port 8090
```

La identidad de Docker Compose también es propia de cada instalación. El nombre de proyecto predeterminado es `proxmox-control-center`. Para ejecutar otra instancia aislada de PCC en el mismo host Docker, utiliza un directorio de instalación, un puerto y un nombre de instancia diferentes:

```bash
./install.sh --port 8082 --instance-name proxmox-control-center-fresh
```

Los nombres de instancia deben usar letras minúsculas, dígitos, guiones o guiones bajos y comenzar con una minúscula o un dígito. Volver a ejecutar el instalador en una instalación existente reutiliza el valor persistente de `COMPOSE_PROJECT_NAME`.

Para automatizar sin preguntas:

```bash
./install.sh --non-interactive
```

Para ejecutar únicamente las comprobaciones previas:

```bash
./install.sh --preflight-only
```

Tras una instalación correcta, abre la URL mostrada:

```text
http://<host>:<port>/
```

El siguiente paso es la configuración inicial de Proxmox en el navegador.

## Persistencia del puerto

El puerto seleccionado y la identidad de la instancia se guardan en `.env`. Docker Compose lee ese archivo automáticamente:

```text
PCC_PORT=8080
COMPOSE_PROJECT_NAME=proxmox-control-center
```

Volver a ejecutar el instalador conserva el archivo `.env` existente.

## Datos persistentes

Los datos de ejecución se guardan en `./data`, separados del código fuente:

- `data/site/`: configuración del sitio.
- `data/secrets/`: metadatos y secretos del almacén de credenciales de los proveedores.
- `data/app-secrets/`, `data/app-config/`, `data/app-lifecycle/`, `data/app-icons/`: metadatos de las aplicaciones gestionadas por PCC.
- `data/install-sessions/` y `data/update-sessions/`.
- `data/network-speedtests.json` cuando se realizan pruebas de red.
- `data/renderer-run/`: directorio de ejecución del socket Unix del renderer.

`docker compose down` y `docker compose up` no eliminan estos datos. Las actualizaciones de código no deben eliminar `./data`.

## Iniciar y detener

Detén los contenedores conservando los datos:

```bash
docker compose down
```

Vuelve a iniciarlos:

```bash
docker compose up -d
```

Vuelve a compilar después de actualizar el código:

```bash
docker compose build
docker compose up -d
```

Comprueba el estado:

```bash
curl -fsS http://localhost:${PCC_PORT:-8080}/api/health
```

## Desinstalación

Elimina los contenedores pero conserva los datos:

```bash
docker compose down
```

Elimina los contenedores y las imágenes locales conservando los datos:

```bash
docker compose down --rmi local
```

Elimina completamente los datos de instalación solo cuando tengas la certeza de que ya no necesitas la configuración del sitio (SiteConfig) ni el almacén de credenciales:

```bash
docker compose down
rm -rf data .env
```

**Este último comando es destructivo.**

## Resolución de problemas

- Si Docker no es utilizable, añade el usuario actual al grupo Docker o ejecuta desde una cuenta que pueda utilizar Docker.
- Si el puerto seleccionado está ocupado, vuelve a ejecutar con `--port <free-port>`.
- Si la comprobación de salud no es correcta, revisa los registros:

```bash
docker compose logs --tail=200 control-center
docker compose logs --tail=200 renderer
```

- Si la configuración inicial no puede conectar con Proxmox, resuélvelo en el asistente del navegador; no introduzcas secretos de Proxmox en `.env` ni en Compose.

## Instalación opcional del Default Orchestrator prevista (aún no implementada)

El instalador actual **no** aprovisiona ni inicia el Default Orchestrator nativo. La configuración inicial futura deberá ofrecer PCC y un componente Default nativo opcional, seleccionable de forma independiente. El host Linux/Docker o CT de destino debe poder seleccionarse sin asumir que el instalador se ejecuta en ese CT. El despliegue remoto requiere un transporte autorizado explícitamente y comprobaciones previas; no debe modificar implícitamente hosts Proxmox ni infraestructura protegida.

El instalador deberá aprovisionar configuración persistente, un token aleatorio, un certificado TLS válido para el nombre del host y confianza en la CA, la referencia al almacén de credenciales de PCC y la entrada del registro nativo, y ejecutar la comprobación de conectividad de solo lectura antes de informar del éxito. Los secretos y las claves privadas nunca deben incorporarse a Git ni mostrarse. Las reejecuciones deben conservar la configuración y las credenciales existentes y fallar de forma segura ante instancias incompatibles. Los usuarios deben poder añadir el servicio opcional más adelante sin reinstalar PCC. No se incluyen cambios de orquestación antigua ni de despliegue en producción.

Hasta que se implemente y pruebe esta funcionalidad, utiliza las comprobaciones previas de QA aisladas de [DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md](DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md); no des por hecho que el instalador ya ha configurado el servicio nativo.
