# Proxmox Control Center (PCC)

[English](README.md) · [Català](README.ca.md) · [Español](README.es.md) · [Galego](README.gl.md) · [Euskara](README.eu.md)

Proxmox Control Center (PCC) Proxmox VE eta hari lotutako zerbitzuetarako web bidezko kontrol-plataforma autoostatatua da. Proxmox instalazio independenteetarako diseinatuta dago, hornitzaile konfiguragarriekin eta azpiegitura jakin bati buruzko aurresuposiziorik gabe.

## Zer egiten du PCCk?

- **Ikuspegi orokorra:** azpiegituraren egoera, baliabideak, biltegiratzea, sarea, segurtasun-kopiak eta hedapenak ikusteko widget konfiguragarriak.
- **Edukiontziak:** Proxmoxeko makina birtualen (VM) eta edukiontzien (CT) inbentarioa, egoera, baliabideen erabilera, konfiguratutako CT bakoitzean exekutatzen diren aplikazioak eta onartutako pizteko eta itzaltzeko eragiketak barne.
- **Apps eta Aurkitu:** esplizituki baimendutako ostalarietan dauden Docker aplikazioak aurkitu eta kudeatu, eskuragarri dauden aplikazioak arakatu, berriak instalatu, erregistroak ikusi, eguneratu eta desinstalatu, ostalariaren baimenen arabera.
- **Sarea:** sare-interfazeen eta zubien informazioa, trafikoaren monitorizazioa eta abiadura-probak, konfiguratutako SSH sarbidearen bidez.
- **Diskoak:** Proxmoxeko diskoen eta biltegiratzearen inbentarioa eta kanpoko TrueNAS/ZFS informazioa.
- **Proxy / Domeinuak:** Nginx Proxy Manager-ekiko integrazioa, konfiguratuta dagoenean.
- **Segurtasun-kopiak:** estalduraren, programazioaren, exekuzio-historiaren eta biltegiratze-helburuen irakurtzeko soilik den monitorizazioa. PCCk ez ditu segurtasun-kopien atazak kudeatzen edo aldatzen.
- **Proiektuak:** zure software-proiektuak proba-inguruneetan (QA) eta produkzio-inguruneetan hedatu, inguruneen arteko baliozkotze eta sustapen kontrolatuaren bidez. Proiektuen hedapena Apps katalogotik eta aplikazioen kudeaketatik independentea da.
- **Konfigurazioa:** hornitzaileak, azpiegitura, SSH identitateak, funtzionalitateak, hobespenak eta hedapen-konfigurazioa.

Dokumentazio honetan, CT siglek Container esan nahi dute (Proxmoxeko LXC edukiontzia). Aukerako funtzionalitateak eskuragarri daude beharrezko hornitzaileak eta baimenak konfiguratzean.

## Lehen instalazioa

### Instalazio estandarra (main)

**Helburuko Proxmox nodoan**, root erabiltzaile gisa, deskargatu, aztertu eta exekutatu instalatzailea:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
less install.sh
bash install.sh
```

main adarra bertsioak argitaratzeko kanal estandarra da. Proxmoxeko hasierako instalatzailea qa adarrean dago eskuragarri une honetan, eta main adarreko komandoa instalatzailea adar horretara sustatutakoan erabili ahal izango da.

### Hurrengo aldaketak probatu (qa)

Erabili garapen-adarra main adarrean oraindik sartu ez diren aldaketak probatu nahi badituzu. Ahal dela, erabili produkziokoa ez den ingurune bat.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

### Instalazio-aukerak

Proxmoxeko instalatzaile interaktiboak hiru instalazio-modalitate eskaintzen ditu:

| Modalitatea | Portaera |
|---|---|
| CT berria | Aukeratu ID libre bat, ostalari-izena, biltegiratze aktiboa, Debian 12/13 txantiloia, sare-zubia, DHCP edo IPv4 finkoa, CPUa, RAMa, diskoa eta ataka. PCCk pribilegiorik gabeko CT bat sortzen du nesting/keyctl aukerekin, eta Docker Engine eta Compose v2 prestatzen ditu. |
| Docker duen lehendik dagoen CTa | Hautatu exekutatzen ari den CT lokal bateragarri bat. PCCk funtzionatzen duten Docker eta Compose berrerabiltzen ditu, paketeak edo LXC konfigurazioa aldatu gabe. |
| Dockerrik gabeko lehendik dagoen CTa | Hautatu exekutatzen ari den Debian 12/13 CT bateragarri bat, beharrezko LXC funtzionalitateak gaituta dituena. PCCk Docker eta Compose prestatzen ditu baimen esplizitua jaso ondoren; ez du lehendik dagoen LXC konfigurazioa aldatzen. |

Bestela, instalatu biltegiaren kopia oso batetik, Docker Engine eta Compose v2 behar bezala dabiltzan Linux ostalari batean, `./install.sh` erabiliz. Ikusi [instalazio-gida](docs/INSTALL.eu.md) atakak, instantzien izenak, aurretiazko egiaztapenak eta aukera ez-interaktiboak zehazteko.

Interfazearen ataka lehenetsia 8080 da libre badago; hautaketa automatikoak beste ataka erabilgarri bat erabiltzen du beharrezkoa bada. Proxmoxeko instalatzaileak `/opt/proxmox-control-center` direktorioan instalatzen du, iturburuaren commita finkatzen du, aplikazioaren egoera egiaztatzen du eta URLa erakusten du. Instalazio-direktorio ezezagunak eta amaitutako instalazioak baztertzen ditu; instalatzailearen beraren egoera osatugabea soilik berrekin daiteke. Ez du CTrik suntsitzen. Ikusi [INSTALL.eu.md](docs/INSTALL.eu.md) berreskuratzeko jarraibideetarako.

## Sistema- eta sare-eskakizunak

- **Proxmoxeko instalatzailea:** root sarbidea helburuko PVE nodo lokalean, pct/pvesm/pveam eta Python 3 erabilgarri, biltegiratze eta sare-zubi egokietarako sarbidea, CT berrirako ID libre bat eta kodearen deskargetara, Debian eta Docker biltegietara eta irudi-erregistroetara sare/DNS sarbidea.
- **Docker ostalaria:** Docker Engine eta Compose v2 erabilgarri; amd64 edo arm64 instalatzaile lokalerako. Debian 12/13 Docker automatikoki prestatzeko. Lehendik dauden CTek nesting/keyctl konfigurazio bateragarria behar dute. Docker instalazio partzialak edo behar bezala ez dabiltzanak baztertzen dira.
- **Baliabideak:** gutxienez 2 GiB disko libre utzi hasierako konpilaziorako eta exekuzio lokalerako; konpilazioak, erregistroek eta datuek leku gehiago behar dezakete. CT berriaren balio lehenetsiak: 2 CPU nukleo, 2 GiB RAM eta 16 GiB disko. Monitorizatu biltegiratzearen benetako erabilera, batez ere thin provisioning erabiltzean.
- **Konektibitatea:** nabigatzailetik hautatutako PCC TCP atakarako sarbidea, PCCtik Proxmoxeko HTTPS APIrako konexioa (normalean 8006) eta SSH sarbidea (normalean 22) SSH esplizituki erabiltzen duten funtzionalitateen ostalarietara. Gainerako konexio-helburuak konfigurazioaren araberakoak dira.
- **Segurtasuna:** mantendu interfazea konfiantzazko sare batean eta erabili HTTPS kredentzialetarako. Ez jarri administrazio-interfaze ez-segururik jendaurrean. Egiaztatu zerbitzarien ziurtagiriak eta ostalarien SSH gakoak; desgaitu TLS egiaztapena soilik ezagutzen duzun eta konfiantzazkoa den ziurtagiri autosinatu bat berariaz onartzean.

## Hasierako web konfigurazioa eta laguntzaileak

PCCren instalazioa aplikazioen ostalari kudeatu bat prestatzetik eta aplikazio bat instalatzetik bereizita dago. PCCk konfigurazio-laguntzaile gidatuak eskaintzen ditu behar dituzun funtzionalitateak gaitzeko.

1. **Proxmox:** ireki instalatzaileak erakutsitako URLa. Laguntzaileak konfigurazio automatikoa edo eskuzkoa eskaintzen du. Konfigurazio automatikoak aldi baterako administrazio-kredentzialak erabiltzen ditu zerbitzu-identitate, rol eta API token dedikatuak sortzeko. Administratzailearen pasahitza eragiketan zehar memorian soilik gordetzeko eta ondoren baztertzeko diseinatuta dago, konfigurazioan edo erregistroetan gorde gabe. Eskuzko konfigurazioak baimen egokiak dituzten lehendik dauden kredentzialak erabiltzen ditu. PCCOperator rola Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options eta VM.PowerMgmt pribilegioen inguruan diseinatuta dago. Berrikusi benetako ACLak eta tokenaren baimenak, ohiko eragiketetarako administrazio-sarbide orokorra eman beharrean. PCCk Proxmoxeko administratzailearen pasahitza nola erabiltzen duen zalantzarik baduzu, eskatu zure AA laguntzaile gogokoenari iturburu-kode publikoa aztertzeko, kredentzialen tratamendua eta hasierako konfigurazio-fluxua barne. Ez partekatu pasahitza AA laguntzailearekin.
2. **Edukiontziak:** inbentarioa Proxmox konfiguratu ondoren dago eskuragarri. Konfiguratu behar dituzun funtzionalitate osagarriak; aurkikuntzak berez ez du baimenik ematen.
3. **Apps:** prestatu edo hautatu esplizituki aplikazioen ostalari kudeatu bat (Managed App Host) laguntzailearen bidez. Berrikusi Docker/Compose egoera, SSH identitatea eta ostalariarekiko konfiantza, urruneko komando mugatuak, baimenak, biltegiratze-erroak eta politika. Lehendik dauden Docker aplikazioak aurki daitezke. managed, limited eta readonly politikek baimendutako ekintzak arautzen dituzte; readonly eta limited ostalariak ez dira aplikazio berriak kokatzeko hautagai.
4. **Sarea:** erabili laguntzailea dagokion sare-ostalariaren SSH identitatea konfiguratzeko, egiaztatu ostalariaren gakoa eta baimendu beharrezko komandoak soilik. Aukerakoa da gainerako funtzionalitateetarako.
5. **Kanpoko biltegiratzea / TrueNAS:** gaitu SSH zerbitzua TrueNASen eta erabili PCCren laguntzailea ostalaria eta erabiltzailea aukeratzeko, SSH identitatea sortu edo hautatzeko, zerbitzariaren gakoa egiaztatzeko eta gako publikoa beharrezko irakurketa-eragiketetarako baimentzeko. PCCk sarbide hori erabiltzen du biltegiratze- eta ZFS informazioa eskuratzeko.
6. **Nginx Proxy Manager eta Proiektuak:** konfiguratu dagozkien konexio-helburuak, kredentzialak eta politikak beharrezkoa denean; ez dira PCCren hasierako instalaziorako ezinbestekoak.

Ez sartu inoiz kredentzialik edo exekuzio-daturik Git biltegian. Erabili kredentzialen biltegia, mantendu datu iraunkorrak eguneratzeetan eta mugatu identitateen eta baimenen irismena. Saihestu PCCren hainbat instantziatik helburu beraren aurkako konfigurazio automatikoa errepikatzea, identitate-gatazken aurreko portaera egiaztatu arte.

## Dokumentazioa

- [Instalazioa eta berreskuratzea](docs/INSTALL.eu.md)
- [Agenteentzako produktu-gida](README_AGENTS.md)
- [Agenteentzako garapen-jarraibideak](AGENTS.md)

Garapen-aldaketak qa adarrean prestatzen dira, CI eta proba-ingurune isolatuen bidez baliozkotzen dira, eta baliozkotu ondoren main adarrera sustatzen dira. Produkzio-inguruneak ez dira garapen-probetarako erabiltzen.
