# Proxmox Control Center instalatzea

[English](INSTALL.md) · [Català](INSTALL.ca.md) · [Español](INSTALL.es.md) · [Galego](INSTALL.gl.md) · [Euskara](INSTALL.eu.md)

Gida honek Proxmox Control Center (PCC) instalatzeko jarraibideak ematen ditu. Ez ditu Discover ataleko aplikazioak instalatzen, ezta aplikazioetarako Docker ostalariak prestatzen ere.

## Hasierako instalazioa Proxmox VE-tik

Helburuko Proxmox nodoan, root erabiltzaile gisa, deskargatu eta aztertu sarrera-puntua:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

Instalatzaile interaktiboak exekutatzen ari diren CT (edukiontzi) lokalak zerrendatzen ditu edo pribilegiorik gabeko Debian 12/13 CT berri bat sortzen du, biltegiratze eta sare-zubi aktiboak erabiliz. Deskargatutako txantiloi bateragarririk ez badago, Proxmoxeko txantiloi ofizial bat deskargatzea eskaintzen du. Aukeratu DHCP edo IPv4 finkoa/CIDR eta atebidea. CT berrietan, Docker Engine eta Compose v2 Dockerren Debian biltegi sinatutik instalatzen dira. Dockerrik gabeko Debian CT bat martxan badago, berariazko baiezkoaren ondoren presta daiteke, LXC funtzionalitateak dagoeneko bateragarriak badira. Funtzionatzen duten Docker instalazioak berrerabiltzen dira; instalazio partzialak edo behar bezala ez dabiltzanak baztertzen dira, eta lehendik dagoen LXC konfigurazioa ez da inoiz aldatzen.

Instalatzaileak main adarra commit aldaezin batera ebazten du PCC deskargatu aurretik. Helburuko bidea `/opt/proxmox-control-center` da. Instalatzailearen beraren egoera-markatzailea duen instalazio osatugabe bati soilik berrekin dakioke, finkatutako commita eta ataka mantenduz. Direktorio ezezagunak eta amaitutako instalazioak baztertzen dira. Ez da CTrik suntsitzen. Docker prestatzeak huts egiten badu markatzailea sortu aurretik, aztertu eta konpondu Docker lehenik. Erabili egoera-egiaztapenaren ondoren erakusten den URLa PCCren hasierako web konfigurazioa osatzeko.

Bertsio honek nodo lokala soilik onartzen du. QA aldaketak probatzeko ez da biltegia klonatu behar:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o /tmp/pcc-install-qa.sh && bash /tmp/pcc-install-qa.sh --ref qa
```

Aukeratu proben ondoren ezaba daitekeen CT berri bat, ID libre batekin eta `pcc-install-test` ostalari-izenarekin. Egiaztatu erakutsitako URLa, `/api/health` eta hasierako konfigurazioa. Exekutatu berriro komando bera, hautatu CT hori eta egiaztatu amaitutako instalazioak baztertzen direla. Instalazioa berriz hasteko aukera probatzeko, eten probako instalazioa Compose bidezko konpilazioan eta hautatu berriro CTa. Egiaztatu finkatutako commita, lehendik dauden datuak eta ataka mantentzen direla. Ez erabili inoiz produkzio-ingurunea edo zerbitzuak dituen CT bat etenaldi-probetarako.

## Aurretiazko eskakizunak

- Linux ostalaria.
- Docker Engine instalatuta eta uneko erabiltzaileak erabiltzeko moduan.
- Docker Compose v2 (`docker compose ...`).
- Gutxienez 2 GiB disko libre hasierako konpilaziorako eta exekuziorako.
- TCP ataka erabilgarri bat web interfazerako.
- CPU arkitektura bateragarria: `amd64`/`x86_64` edo `arm64`/`aarch64`.

Docker ostalarirako instalatzaile lokalak ez du Docker automatikoki instalatzen, eta ez du Proxmox, TrueNAS, Nginx Proxy Manager, Docker ostalari, CT ID, biltegiratze, SSH gako edo API token baliorik eskatzen. Horiek hasierako web konfigurazioari eta ondorengo hornitzaileen konfigurazio-laguntzaileei dagozkie.

## Instalazioa

Biltegiaren kopia klonatu berri batetik:

```bash
./install.sh
```

Instalatzaileak aurretiazko egiaztapenak egiten ditu, direktorio lokal iraunkorrak sortzen ditu, bi Docker irudiak konpilatzen ditu, Docker Compose bidez zerbitzuak abiarazten ditu eta `/api/health` erantzun arte itxaroten du.

Renderer edukiontzi laguntzaileak exekuzio-ingurune mugatua mantentzen du: irakurtzeko soilik den fitxategi-sistema, `network_mode: none`, `cap_drop: ALL`, `no-new-privileges`, memoria- eta PID-mugak, eta `data/renderer-run` direktoriotik muntatutako Unix socketaren direktorio partekatua soilik.

Lehenespenez `8080` ataka erabiltzen du, erabilgarri badago. Ataka berariaz aukeratzeko:

```bash
./install.sh --port 8090
```

Docker Compose identitatea ere instalazio bakoitzari dagokio. Proiektuaren izen lehenetsia `proxmox-control-center` da. Docker ostalari berean PCCren beste instantzia isolatu bat exekutatzeko, erabili instalazio-direktorio, ataka eta instantzia-izen desberdinak:

```bash
./install.sh --port 8082 --instance-name proxmox-control-center-fresh
```

Instantzien izenek letra xeheak, digituak, marratxoak edo azpimarrak erabili behar dituzte, eta letra xehe edo digitu batekin hasi. Instalatzailea lehendik dagoen instalazio batean berriro exekutatzean, gordetako `COMPOSE_PROJECT_NAME` balioa berrerabiltzen da.

Galderarik gabeko automatizaziorako:

```bash
./install.sh --non-interactive
```

Aurretiazko egiaztapenak soilik exekutatzeko:

```bash
./install.sh --preflight-only
```

Instalazioa behar bezala amaitu ondoren, ireki erakutsitako URLa:

```text
http://<host>:<port>/
```

Hurrengo urratsa Proxmoxen hasierako konfigurazioa nabigatzailean egitea da.

## Atakaren iraunkortasuna

Hautatutako ataka eta instantziaren identitatea `.env` fitxategian gordetzen dira. Docker Composek fitxategi hori automatikoki irakurtzen du:

```text
PCC_PORT=8080
COMPOSE_PROJECT_NAME=proxmox-control-center
```

Instalatzailea berriro exekutatzean, lehendik dagoen `.env` fitxategia mantentzen da.

## Datu iraunkorrak

Exekuzio-datuak `./data` direktorioan gordetzen dira, iturburu-kodetik bereizita:

- `data/site/`: gunearen konfigurazioa.
- `data/secrets/`: hornitzaileen kredentzial-biltegiaren metadatuak eta sekretuak.
- `data/app-secrets/`, `data/app-config/`, `data/app-lifecycle/`, `data/app-icons/`: PCCk kudeatutako aplikazioen metadatuak.
- `data/install-sessions/` eta `data/update-sessions/`.
- `data/network-speedtests.json`, sare-probak erabiltzen direnean.
- `data/renderer-run/`: renderer osagaiaren Unix socketaren exekuzio-direktorioa.

`docker compose down` eta `docker compose up` komandoek ez dituzte datu horiek ezabatzen. Kode-eguneratzeek ez dute `./data` ezabatu behar.

## Abiarazi eta gelditu

Gelditu edukiontziak datuak mantenduz:

```bash
docker compose down
```

Abiarazi berriro:

```bash
docker compose up -d
```

Konpilatu berriro kodea eguneratu ondoren:

```bash
docker compose build
docker compose up -d
```

Egiaztatu egoera:

```bash
curl -fsS http://localhost:${PCC_PORT:-8080}/api/health
```

## Desinstalazioa

Ezabatu edukiontziak, baina mantendu datuak:

```bash
docker compose down
```

Ezabatu edukiontziak eta irudi lokalak datuak mantenduz:

```bash
docker compose down --rmi local
```

Ezabatu instalazioaren datu guztiak soilik gunearen konfigurazioa (SiteConfig) eta kredentzial-biltegia gehiago behar ez dituzula ziur zaudenean:

```bash
docker compose down
rm -rf data .env
```

**Azken komando hori suntsitzailea da.**

## Arazoak konpontzea

- Docker erabili ezin bada, gehitu uneko erabiltzailea Docker taldeari edo exekutatu Docker erabiltzeko baimena duen kontu batetik.
- Hautatutako ataka okupatuta badago, exekutatu berriro `--port <free-port>` erabiliz.
- Egoera-egiaztapena ondo amaitzen ez bada, aztertu erregistroak:

```bash
docker compose logs --tail=200 control-center
docker compose logs --tail=200 renderer
```

- Hasierako konfigurazioa ezin bada Proxmoxera konektatu, konpondu arazoa nabigatzaileko konfigurazio-laguntzailean; ez sartu Proxmoxeko sekreturik `.env` fitxategian edo Compose konfigurazioan.

## Default Orchestrator aukerako instalazioa aurreikusita (oraindik ez dago inplementatuta)

Uneko instalatzaileak **ez** du Default Orchestrator natiboa hornitzen edo abiarazten. Etorkizuneko hasierako konfigurazioak PCC eta bereiz hauta daitekeen aukerako Default osagai natibo bat eskaini beharko ditu. Helburuko Linux/Docker ostalaria edo CTa hautatu ahal izan behar da, instalatzailea CT horretan exekutatzen dela suposatu gabe. Urruneko hedapenak berariaz baimendutako garraioa eta aurretiazko egiaztapenak behar ditu; ez ditu Proxmox ostalariak edo babestutako azpiegitura inplizituki aldatu behar.

Instalatzaileak konfigurazio iraunkorra, ausazko token bat, ostalari-izenerako baliozko TLS ziurtagiria eta CArekiko konfiantza, PCCren kredentzial-biltegiko erreferentzia eta erregistro natiboko sarrera hornitu beharko ditu, eta arrakasta jakinarazi aurretik irakurtzeko soilik den konektibitate-egiaztapena egin beharko du. Sekretuak eta gako pribatuak ez dira inoiz Git biltegian sartu edo erakutsi behar. Berriz exekutatzean, lehendik dauden konfigurazioa eta kredentzialak mantendu behar dira, eta instantzia bateraezinen aurrean modu seguruan huts egin behar da. Erabiltzaileek aukerako zerbitzua geroago gehitu ahal izan behar dute PCC berriro instalatu gabe. Ez dira aurreko orkestrazio-sistemaren edo produkzioko hedapenaren aldaketak sartzen.

Funtzionalitate hau inplementatu eta probatu arte, erabili [DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md](DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md) dokumentuko QA egiaztapen isolatuak; ez suposatu instalatzaileak zerbitzu natiboa dagoeneko konfiguratu duenik.
