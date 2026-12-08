# PCC — Traspàs de validació de l'instal·lador i correcció d'incidències

Data: 8 de desembre de 2026. Branca qa. Baseline provada: 58711cc823d25520185c906b2e42eb10965275cd.

## Objectiu de la nova conversa

Implementar les correccions següents directament a GitHub qa, en quatre blocs coherents. Revisar el codi real abans de modificar-lo; les causes indicades són hipòtesis quan no estan demostrades. Preservar funcionalitats, permisos, configuració persistent, cinc idiomes i flux de desplegament. No fer proves redundants ni redissenys innecessaris. Retornar commits reals i estat CI; no afirmar validacions no executades. No modificar main, P01 ni infraestructura de producció.

## Baseline i resultats

Tres modalitats d'instal·lació executades amb èxit i wizard accessible:
- CT nou: crea CT, Docker i PCC.
- CT existent amb Docker: no canvia paquets ni LXC; selecciona 8081 perquè 8080 està ocupat.
- CT existent Debian 13 sense Docker: prepara Docker/Compose i desplega PCC, fins i tot amb 512 MiB RAM i disc de 4 GiB (no és mínim suportat).
- Només la primera instància ha completat els wizards de Proxmox, Apps, Xarxa i TrueNAS. L'usuari confirma descoberta dels 5 recursos, arrencada de VM, Nginx descobert, lectura de xarxa i pool ZFS. Cal F5 després del bootstrap; Discos Proxmox, accions Apps i Speedtest tenen incidències.
- Confirmar Nginx després de la segona instal·lació i comprovar que una segona instància PCC no invalida les identitats/tokens d'una primera abans de repetir bootstrap. No reproduir credencials.
- El LAB és nested PVE amb Debian 13, TrueNAS SCALE 25.10.6 i tres CT previs més el CT creat per PCC. Els identificadors i noms de laboratori són fixtures, no valors de producte. Conservar les instal·lacions per a regressió. No publicar adreces privades ni configuracions locals en documentació pública.
- La VM es considera Running abans que TrueNAS respongui: comportament esperat, NO issue.
- Thin pool sobreassignat: vigilar ús físic i RAM durant les proves. No mantenir totes les instàncies actives si no cal.

## Bloc A — Instal·lador

| ID | Prioritat | Evidència i correcció esperada | Acceptació |
|---|---|---|---|
| 10 | Baixa | Perl repeteix warnings LANG=en_US.UTF-8 / locale no disponible en Debian net. Fixar locale vàlida per subprocessos o preparar-la explícitament sense modificar un CT existent amb Docker. | No warnings de locale; errors reals visibles; no regressió d'idioma. |
| 11 | Baixa | Resum mostra localhost, IP LAN i 172.17/172.18 de bridges Docker. Mostrar URL útil del CT, filtrar interfícies Docker pel seu origen, no pel rang 172. | URL LAN correcta, també en xarxes privades 172; suport de més d'una interfície legítima si escau. |
| 12 | Mitjana | PVE avisa de thin provisioning després de confirmar: 70 GiB virtuals sobre pool d'uns 20 GiB. Advertir abans de crear; distingir espai físic de capacitat virtual i no confondre sobreassignació amb pool ple. | Pla informa de risc i recursos; insuficiència real rebutjada de forma segura; no canvis sense confirmació. |
| 19 | Mitjana | Apply the displayed plan? [y/N]: yes retorna Cancelled; y funciona. | Acceptar y/yes i afirmatius dels cinc idiomes; entrada invàlida repregunta, buit/negativa no aplica. |
| 20 | Baixa | La detecció d'absència de Docker mostra lxc-attach Failed to exec "docker". | Detectar absència sense error tècnic; distingir Docker absent d'instal·lació parcial o daemon KO. |

## Bloc B — Onboarding i interfície

| ID | Prioritat | Evidència i correcció esperada | Acceptació |
|---|---|---|---|
| 01 | Alta | POST /api/providers/proxmox/bootstrap 200 OK, usuari i rol creats, pestanyes actives; wizard continua "Creant i validant..." fins F5. | Transició automàtica a estat configurat o següent pas, errors explícits, sense F5 ni repetir bootstrap; persistència després de recàrrega. |
| 07 | Mitjana | Wizard preemplena https://proxmox.example:8006 tot i instal·lar des del node PVE. | Passar suggeriment d'URL del node origen sense credencials, editable; no assumir host en instal·lació local ni sobreescriure configuració existent. |
| 08 | Mitjana | Header Connectat abans de configurar provider Proxmox. | Distingir backend disponible i Proxmox configurat/operatiu; no fals verd. |
| 09 | Baixa | Personalitzar Overview i controls relacionats disponibles durant onboarding inicial. | Ocultar/desactivar fins que la vista sigui aplicable. |
| 13 | Mitjana | Header roman Visió general en Contenidors, Apps, Xarxa, Discos, Backups i Projectes. | Títol dinàmic de la pestanya activa en cinc idiomes, incloent Configuració. |
| 14 | Baixa | Textos visibles Running, Stopped, Resource info, Application info, Cerca a Installed i Discover, Unknown!, off i altres residuals. | Traduir labels i estats visibles en cinc idiomes; preservar valors interns, sortida tècnica necessària i textos de catàleg extern. |
| 15 | Baixa | Camp Nom de la identitat en wizard SSH té estil blanc/natiu inconsistent. | Mateix estil que controls PCC en tots els wizards. |
| 16 | Mitjana | TrueNAS SSH apagat: No s'ha pogut detectar la clau del servidor, sense instrucció útil. Activar SSH resol. | Missatge localitzat explica servei SSH/port/connectivitat; distingir host key canviada; no saltar verificació. |
| 18 | Baixa | Selector Idioma de Configuració blanc/natiu. | Estil coherent i selecció persistent. |

## Bloc C — Apps

| ID | Prioritat | Evidència i correcció esperada | Acceptació |
|---|---|---|---|
| 03 | Alta | Aturar Nginx independent retorna remote command failed; causa exacta no confirmada. | Revisar API, wrapper, autorització i comanda real; stop/start/restart/logs per Docker independent i Compose segons permisos, errors informatius sense secrets. |
| 04 | Alta | Reiniciar Nginx creat amb docker run retorna compose directory unavailable. | Detectar desplegament independent vs Compose; no exigir directori Compose si no aplica; no fer fallback que esquivi política ni manipuli altres contenidors. |

Reproducció: Nginx alpine creat amb docker run, nom nginx-test, port host 8080 -> contenidor 80; Apps el descobreix i mostra Running. No convertir-lo a Compose per adaptar-lo a PCC. Validar també els apps Compose existents, hosts managed/limited/readonly i refresc d'estat. L'usuari sospita que Aturar/Reiniciar també fallen en el seu entorn; no confirmat. No tocar producció. Verificar Obrir amb port publicat real i Registres.

## Bloc D — Discos, Xarxa i TrueNAS

| ID | Prioritat | Evidència i correcció esperada | Acceptació |
|---|---|---|---|
| 02 | Alta | GET /nodes/proxmox/disks/list, /disks/zfs, /storage retorna 500 hostname lookup 'proxmox' failed; node real proxmox-lab. | Descobrir nodes via API/configuració real; eliminar supòsits de nom en tot el circuit de Discos i revisar altres usos. Provar node amb nom arbitrari i comportament multinode sense barrejar dades ni ocultar errors parcials. |
| 05 | Alta | Speedtest LAB retorna Sense mesures vàlides; causa no confirmada. | Revisar prerequisits, wrapper, sortida i parser, distingir error/absència real de mesures; prova vàlida en LAB si disponible. |
| 06 | Alta | A T01 el refresc periòdic de Xarxa impedeix veure bé les mesures parcials del Speedtest. | Separar estat/progrés/resultats del refresc d'1 segon; no perdre mesures ni resultat final; mantenir gràfics de trànsit i canvi de pestanya ràpid. |
| 17 | Alta | Integracions marca TrueNAS No disponible mentre Discos mostra lab-data ONLINE, Mirror 2 discos i 4.50 GiB. | Alinear health amb transport configurat i capacitats reals; distingir SSH operatiu d'API no configurada; no fals verd ni fals vermell. |

## Validacions transversals i tancament

1. Llegir README.md, README_AGENTS.md, AGENTS.md i docs/INSTALL.md; inspeccionar implementació actual.
2. Corregir per blocs amb tests dirigits i regressió de permisos, i18n, secrets i persistència.
3. Publicar commits reals a qa, verificar CI i desplegament T01. No promocionar automàticament.
4. Validar amb les instàncies LAB existents; per regressió d'instal·lació usar CT disposable o reinstal·lació explícitament autoritzada. No destruir la configuració de referència. Provar bootstrap amb una nova identitat sense invalidar la primera, rebuig d'instal·lació completa i resume segur en entorn disposable. Verificar Nginx abans/després i port.
5. Validació manual T01 de les regressions d'Apps, Discos, Xarxa/Speedtest i UI. Usuari confirma CI OK / T01 OK / PCC UI OK, amb evidències de LAB quan pertoqui.
6. Actualitzar documentació si canvia el contracte; només després de validació i aprovació de l'usuari promocionar a main/P01.

## Incidències auxiliars del constructor de LAB (fora dels 20 issues PCC)

El script de TrueNAS auxiliar va crear discos sense serial i va deixar ISO com a primera arrencada. Es va resoldre manualment assignant serials únics als tres discos i retirant ISO després d'instal·lar. Si es reutilitza el constructor, corregir aquests valors i documentar el post-install; no modificar els discos reals. El script de LAB i la configuració de TrueNAS no formen part del primer instal·lador de PCC.

## Prompt per reprendre

Implementa els quatre blocs d'incidències de docs/QA_INSTALLER_HANDOFF.md de proxmox-control-center/qa. Comença pel bloc A, publica commits reals i comprova els CI; continua amb els blocs següents segons validació, preservant funcionalitats i configuracions. No facis canvis a producció. No et limitis al diagnòstic ni demanis repetir dades ja documentades. Utilitza el laboratori per reproduir les incidències i T01 per regressions. Mantén les proves proporcionades.
