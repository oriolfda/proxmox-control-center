# Instal·lació de Proxmox Control Center

[English](INSTALL.md) · [Català](INSTALL.ca.md) · [Español](INSTALL.es.md) · [Galego](INSTALL.gl.md) · [Euskara](INSTALL.eu.md)

Aquesta guia instal·la Proxmox Control Center (PCC). No instal·la aplicacions de Descobrir ni prepara hosts Docker per a aplicacions.

## Instal·lació inicial des de Proxmox VE

Al node Proxmox de destinació, com a root, descarrega i revisa el punt d'entrada:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

L'instal·lador interactiu enumera els CT (contenidors) locals en execució o crea un CT Debian 12/13 sense privilegis utilitzant un emmagatzematge i un pont de xarxa actius. Si no hi ha cap plantilla compatible descarregada, ofereix descarregar una plantilla oficial de Proxmox. Tria DHCP o IPv4 fixa/CIDR i passarel·la. En els CT nous, Docker Engine i Compose v2 s'instal·len des del repositori Debian signat de Docker. Un CT Debian existent en execució sense Docker es pot preparar amb confirmació explícita, sempre que les seves funcionalitats LXC ja siguin compatibles. Es reutilitzen les instal·lacions Docker operatives; es rebutgen les parcials o no operatives i no es modifica mai la configuració LXC existent.

L'instal·lador resol main a un commit immutable abans de descarregar PCC. La ruta de destinació és `/opt/proxmox-control-center`. Només es pot reprendre una instal·lació incompleta amb un marcador d'estat propi de l'instal·lador, conservant el commit i el port fixats. Es rebutgen directoris desconeguts i instal·lacions completades. No es destrueix cap CT. Si la preparació de Docker falla abans de crear el marcador, revisa i repara primer Docker. Utilitza l'URL que apareix després de la comprovació de salut per completar la configuració inicial web de PCC.

Aquesta versió només admet el node local. Per provar canvis de QA no cal clonar el repositori:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o /tmp/pcc-install-qa.sh && bash /tmp/pcc-install-qa.sh --ref qa
```

Tria un CT nou i prescindible, amb un ID lliure i el nom de host `pcc-install-test`. Comprova l'URL mostrada, `/api/health` i la configuració inicial. Executa de nou la mateixa comanda, selecciona aquest CT i comprova que es rebutgen les instal·lacions completades. Per provar la represa, interromp una instal·lació prescindible durant la compilació amb Compose i torna a seleccionar el CT. Comprova que es conserven el commit fixat, les dades existents i el port. No utilitzis mai producció ni un CT amb serveis existents per fer proves d'interrupció.

## Requisits previs

- Host Linux.
- Docker Engine instal·lat i utilitzable per l'usuari actual.
- Docker Compose v2 (`docker compose ...`).
- Almenys 2 GiB lliures de disc per a la compilació inicial i l'execució.
- Un port TCP disponible per a la interfície web.
- Arquitectura de CPU compatible: `amd64`/`x86_64` o `arm64`/`aarch64`.

L'instal·lador local per a un host Docker no instal·la Docker automàticament ni demana valors de Proxmox, TrueNAS, Nginx Proxy Manager, host Docker, ID de CT, emmagatzematge, clau SSH o token API. Aquests corresponen a la configuració inicial web i als assistents posteriors dels proveïdors.

## Instal·lació

Des d'una còpia nova del repositori:

```bash
./install.sh
```

L'instal·lador executa comprovacions prèvies, crea directoris persistents locals, compila les dues imatges Docker, inicia els serveis amb Docker Compose i espera que `/api/health` respongui.

El contenidor auxiliar renderer manté un entorn d'execució restringit: sistema de fitxers de només lectura, `network_mode: none`, `cap_drop: ALL`, `no-new-privileges`, límits de memòria i PID, i únicament el directori compartit del socket Unix muntat des de `data/renderer-run`.

Per defecte utilitza el port `8080` si està disponible. Per triar un port explícitament:

```bash
./install.sh --port 8090
```

La identitat de Docker Compose també és pròpia de cada instal·lació. El nom de projecte predeterminat és `proxmox-control-center`. Per executar una altra instància aïllada de PCC al mateix host Docker, utilitza un directori d'instal·lació, un port i un nom d'instància diferents:

```bash
./install.sh --port 8082 --instance-name proxmox-control-center-fresh
```

Els noms d'instància han d'utilitzar minúscules, dígits, guions o guions baixos, i començar per una minúscula o un dígit. Tornar a executar l'instal·lador en una instal·lació existent reutilitza el valor persistent de `COMPOSE_PROJECT_NAME`.

Per automatitzar sense preguntes:

```bash
./install.sh --non-interactive
```

Per executar només les comprovacions prèvies:

```bash
./install.sh --preflight-only
```

Després d'una instal·lació correcta, obre l'URL mostrada:

```text
http://<host>:<port>/
```

El pas següent és la configuració inicial de Proxmox al navegador.

## Persistència del port

El port seleccionat i la identitat de la instància es desen a `.env`. Docker Compose llegeix aquest fitxer automàticament:

```text
PCC_PORT=8080
COMPOSE_PROJECT_NAME=proxmox-control-center
```

Tornar a executar l'instal·lador conserva el fitxer `.env` existent.

## Dades persistents

Les dades d'execució es desen a `./data`, separades del codi font:

- `data/site/`: configuració del lloc.
- `data/secrets/`: metadades i secrets del magatzem de credencials dels proveïdors.
- `data/app-secrets/`, `data/app-config/`, `data/app-lifecycle/`, `data/app-icons/`: metadades de les aplicacions gestionades per PCC.
- `data/install-sessions/` i `data/update-sessions/`.
- `data/network-speedtests.json` quan es fan proves de xarxa.
- `data/renderer-run/`: directori d'execució del socket Unix del renderer.

`docker compose down` i `docker compose up` no eliminen aquestes dades. Les actualitzacions de codi no han d'eliminar `./data`.

## Iniciar i aturar

Atura els contenidors conservant les dades:

```bash
docker compose down
```

Torna a iniciar-los:

```bash
docker compose up -d
```

Torna a compilar després d'actualitzar el codi:

```bash
docker compose build
docker compose up -d
```

Comprova la salut:

```bash
curl -fsS http://localhost:${PCC_PORT:-8080}/api/health
```

## Desinstal·lació

Elimina els contenidors però conserva les dades:

```bash
docker compose down
```

Elimina els contenidors i les imatges locals conservant les dades:

```bash
docker compose down --rmi local
```

Elimina completament les dades de la instal·lació només quan estiguis segur que ja no necessites la configuració del lloc (SiteConfig) ni el magatzem de credencials:

```bash
docker compose down
rm -rf data .env
```

**Aquesta última comanda és destructiva.**

## Resolució de problemes

- Si Docker no és utilitzable, afegeix l'usuari actual al grup Docker o executa des d'un compte que pugui utilitzar Docker.
- Si el port seleccionat està ocupat, torna a executar amb `--port <free-port>`.
- Si la comprovació de salut no és correcta, revisa els registres:

```bash
docker compose logs --tail=200 control-center
docker compose logs --tail=200 renderer
```

- Si la configuració inicial no pot connectar amb Proxmox, resol-ho des de l'assistent al navegador; no posis secrets de Proxmox a `.env` ni a Compose.

## Instal·lació opcional del Default Orchestrator prevista (encara no implementada)

L'instal·lador actual **no** aprovisiona ni inicia el Default Orchestrator natiu. La configuració inicial futura haurà d'oferir PCC i un component Default natiu opcional, seleccionable independentment. El host Linux/Docker o CT de destinació s'ha de poder seleccionar sense assumir que l'instal·lador s'executa en aquest CT. El desplegament remot necessita un transport autoritzat explícitament i comprovacions prèvies; no ha de modificar implícitament hosts Proxmox ni infraestructura protegida.

L'instal·lador haurà d'aprovisionar configuració persistent, un token aleatori, un certificat TLS vàlid per al nom del host i confiança en la CA, la referència al magatzem de credencials de PCC i l'entrada al registre natiu, i executar la comprovació de connectivitat de només lectura abans d'informar de l'èxit. Els secrets i claus privades no s'han d'incorporar mai a Git ni mostrar-se. Les reexecucions han de conservar la configuració i les credencials existents i fallar de manera segura davant d'instàncies incompatibles. Els usuaris han de poder afegir el servei opcional més endavant sense reinstal·lar PCC. No s'inclouen canvis d'orquestració antiga ni de desplegament en producció.

Fins que aquesta funcionalitat s'implementi i es provi, utilitza les comprovacions prèvies de QA aïllades de [DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md](DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md); no assumeixis que l'instal·lador ja ha configurat el servei natiu.
