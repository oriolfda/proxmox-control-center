# Instalación de Proxmox Control Center

[English](INSTALL.md) · [Català](INSTALL.ca.md) · [Español](INSTALL.es.md) · [Galego](INSTALL.gl.md) · [Euskara](INSTALL.eu.md)

Esta guía permite instalar Proxmox Control Center (PCC). Non instala aplicacións de Descubrir nin prepara hosts Docker para aplicacións.

## Instalación inicial desde Proxmox VE

No nodo Proxmox de destino, como root, descarga e revisa o punto de entrada:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

O instalador interactivo enumera os CT (contedores) locais en execución ou crea un CT Debian 12/13 sen privilexios utilizando almacenamento e unha ponte de rede activos. Se non hai ningún modelo compatible descargado, ofrece descargar un modelo oficial de Proxmox. Escolle DHCP ou IPv4 fixa/CIDR e pasarela. Nos CT novos, Docker Engine e Compose v2 instálanse desde o repositorio Debian asinado de Docker. Un CT Debian existente en execución sen Docker pode prepararse tras confirmación explícita, sempre que as súas funcionalidades LXC xa sexan compatibles. Reutilízanse as instalacións Docker operativas; rexéitanse as parciais ou non operativas e nunca se modifica a configuración LXC existente.

O instalador resolve main a un commit inmutable antes de descargar PCC. A ruta de destino é `/opt/proxmox-control-center`. Só se pode retomar unha instalación incompleta cun marcador de estado propio do instalador, conservando o commit e o porto fixados. Rexéitanse os directorios descoñecidos e as instalacións completadas. Non se destrúe ningún CT. Se a preparación de Docker falla antes de crear o marcador, revisa e repara Docker primeiro. Utiliza o URL mostrado tras a comprobación de saúde para completar a configuración inicial web de PCC.

Esta versión só admite o nodo local. Para probar cambios de QA non é necesario clonar o repositorio:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o /tmp/pcc-install-qa.sh && bash /tmp/pcc-install-qa.sh --ref qa
```

Escolle un CT novo e prescindible cun ID libre e o nome de host `pcc-install-test`. Comproba o URL mostrado, `/api/health` e a configuración inicial. Executa de novo a mesma orde, selecciona ese CT e comproba que se rexeitan as instalacións completadas. Para probar a continuación dunha instalación, interrompe unha instalación prescindible durante a compilación con Compose e volve seleccionar o CT. Comproba que se conservan o commit fixado, os datos existentes e o porto. Nunca utilices produción nin un CT con servizos existentes para realizar probas de interrupción.

## Requisitos previos

- Host Linux.
- Docker Engine instalado e utilizable polo usuario actual.
- Docker Compose v2 (`docker compose ...`).
- Polo menos 2 GiB de disco libre para a compilación inicial e a execución.
- Un porto TCP dispoñible para a interface web.
- Arquitectura de CPU compatible: `amd64`/`x86_64` ou `arm64`/`aarch64`.

O instalador local para un host Docker non instala Docker automaticamente nin solicita valores de Proxmox, TrueNAS, Nginx Proxy Manager, host Docker, ID de CT, almacenamento, clave SSH ou token API. Estes corresponden á configuración inicial web e aos asistentes posteriores dos provedores.

## Instalación

Desde unha copia acabada de clonar do repositorio:

```bash
./install.sh
```

O instalador executa comprobacións previas, crea directorios persistentes locais, compila as dúas imaxes Docker, inicia os servizos con Docker Compose e agarda a que `/api/health` responda.

O contedor auxiliar renderer mantén un contorno de execución restrinxido: sistema de ficheiros de só lectura, `network_mode: none`, `cap_drop: ALL`, `no-new-privileges`, límites de memoria e PID, e unicamente o directorio compartido do socket Unix montado desde `data/renderer-run`.

Por defecto utiliza o porto `8080` se está dispoñible. Para escoller un porto explicitamente:

```bash
./install.sh --port 8090
```

A identidade de Docker Compose tamén é propia de cada instalación. O nome de proxecto predeterminado é `proxmox-control-center`. Para executar outra instancia illada de PCC no mesmo host Docker, utiliza un directorio de instalación, un porto e un nome de instancia diferentes:

```bash
./install.sh --port 8082 --instance-name proxmox-control-center-fresh
```

Os nomes de instancia deben utilizar letras minúsculas, díxitos, guións ou guións baixos e comezar cunha minúscula ou un díxito. Volver executar o instalador nunha instalación existente reutiliza o valor persistente de `COMPOSE_PROJECT_NAME`.

Para automatizar sen preguntas:

```bash
./install.sh --non-interactive
```

Para executar unicamente as comprobacións previas:

```bash
./install.sh --preflight-only
```

Tras unha instalación correcta, abre o URL mostrado:

```text
http://<host>:<port>/
```

O seguinte paso é a configuración inicial de Proxmox no navegador.

## Persistencia do porto

O porto seleccionado e a identidade da instancia gárdanse en `.env`. Docker Compose le ese ficheiro automaticamente:

```text
PCC_PORT=8080
COMPOSE_PROJECT_NAME=proxmox-control-center
```

Volver executar o instalador conserva o ficheiro `.env` existente.

## Datos persistentes

Os datos de execución gárdanse en `./data`, separados do código fonte:

- `data/site/`: configuración do sitio.
- `data/secrets/`: metadatos e segredos do almacén de credenciais dos provedores.
- `data/app-secrets/`, `data/app-config/`, `data/app-lifecycle/`, `data/app-icons/`: metadatos das aplicacións xestionadas por PCC.
- `data/install-sessions/` e `data/update-sessions/`.
- `data/network-speedtests.json` cando se realizan probas de rede.
- `data/renderer-run/`: directorio de execución do socket Unix do renderer.

`docker compose down` e `docker compose up` non eliminan estes datos. As actualizacións de código non deben eliminar `./data`.

## Iniciar e deter

Detén os contedores conservando os datos:

```bash
docker compose down
```

Volve inicialos:

```bash
docker compose up -d
```

Volve compilar tras actualizar o código:

```bash
docker compose build
docker compose up -d
```

Comproba o estado:

```bash
curl -fsS http://localhost:${PCC_PORT:-8080}/api/health
```

## Desinstalación

Elimina os contedores pero conserva os datos:

```bash
docker compose down
```

Elimina os contedores e as imaxes locais conservando os datos:

```bash
docker compose down --rmi local
```

Elimina completamente os datos da instalación só cando teñas a certeza de que xa non necesitas a configuración do sitio (SiteConfig) nin o almacén de credenciais:

```bash
docker compose down
rm -rf data .env
```

**Esta última orde é destrutiva.**

## Resolución de problemas

- Se Docker non é utilizable, engade o usuario actual ao grupo Docker ou executa desde unha conta que poida utilizar Docker.
- Se o porto seleccionado está ocupado, volve executar con `--port <free-port>`.
- Se a comprobación de saúde non é correcta, revisa os rexistros:

```bash
docker compose logs --tail=200 control-center
docker compose logs --tail=200 renderer
```

- Se a configuración inicial non pode conectar con Proxmox, resólveo no asistente do navegador; non introduzas segredos de Proxmox en `.env` nin en Compose.

## Instalación opcional do Default Orchestrator prevista (aínda non implementada)

O instalador actual **non** aprovisiona nin inicia o Default Orchestrator nativo. A configuración inicial futura deberá ofrecer PCC e un compoñente Default nativo opcional, seleccionable de xeito independente. O host Linux/Docker ou CT de destino debe poder seleccionarse sen supoñer que o instalador se executa nese CT. O despregamento remoto require un transporte autorizado explicitamente e comprobacións previas; non debe modificar implicitamente hosts Proxmox nin infraestrutura protexida.

O instalador deberá aprovisionar configuración persistente, un token aleatorio, un certificado TLS válido para o nome do host e confianza na CA, a referencia ao almacén de credenciais de PCC e a entrada do rexistro nativo, e executar a comprobación de conectividade de só lectura antes de informar do éxito. Os segredos e as claves privadas nunca deben incorporarse a Git nin mostrarse. As reexecucións deben conservar a configuración e as credenciais existentes e fallar de xeito seguro ante instancias incompatibles. Os usuarios deben poder engadir o servizo opcional máis adiante sen reinstalar PCC. Non se inclúen cambios de orquestración antiga nin de despregamento en produción.

Ata que se implemente e probe esta funcionalidade, utiliza as comprobacións previas de QA illadas de [DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md](DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md); non deas por feito que o instalador xa configurou o servizo nativo.
