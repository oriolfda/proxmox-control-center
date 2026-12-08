# Proxmox Control Center (PCC)

[English](README.md) · [Català](README.ca.md) · [Español](README.es.md) · [Galego](README.gl.md) · [Euskara](README.eu.md)

Proxmox Control Center (PCC) és una plataforma web de control autoallotjada per a Proxmox VE i els serveis associats. Està dissenyada per a instal·lacions independents de Proxmox, amb proveïdors configurables i sense supòsits sobre una infraestructura concreta.

## Què fa PCC

- **Visió general:** ginys configurables per a la salut de la infraestructura, els recursos, l'emmagatzematge, la xarxa, les còpies de seguretat i els desplegaments.
- **Contenidors:** inventari de màquines virtuals (VM) i contenidors (CT) de Proxmox, amb l'estat, l'ús de recursos, les aplicacions en execució a cada CT configurat i les operacions d'engegada i aturada admeses.
- **Apps i Descobrir:** descobreix i gestiona aplicacions Docker existents en hosts autoritzats explícitament, consulta les aplicacions disponibles, instal·la'n de noves, revisa els registres, actualitza i desinstal·la segons els permisos del host.
- **Xarxa:** informació d'interfícies i ponts de xarxa, monitorització del trànsit i proves de velocitat mitjançant l'accés SSH configurat.
- **Discos:** inventari de discos i emmagatzematge de Proxmox i informació externa de TrueNAS/ZFS.
- **Proxy / Dominis:** integració amb Nginx Proxy Manager quan està configurat.
- **Còpies de seguretat:** monitorització de només lectura de la cobertura, la programació, l'historial d'execucions i les destinacions d'emmagatzematge. PCC no gestiona ni modifica les tasques de còpia.
- **Projectes:** desplega els teus propis projectes de programari entre entorns de proves (QA) i producció, amb validació i promoció controlades. El desplegament de projectes és independent del catàleg Apps i de la gestió d'aplicacions.
- **Configuració:** proveïdors, infraestructura, identitats SSH, funcionalitats, preferències i configuració de desplegament.

En aquesta documentació, CT significa Container (contenidor LXC de Proxmox). Les funcionalitats opcionals estan disponibles quan es configuren els proveïdors i permisos necessaris.

## Primera instal·lació

### Instal·lació estàndard (main)

Al **node Proxmox de destinació**, com a root, descarrega, revisa i executa l'instal·lador:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
less install.sh
bash install.sh
```

La branca main és el canal de versions estàndard. L'instal·lador inicial de Proxmox està disponible actualment a qa i la comanda de main serà aplicable quan s'hi hagi promocionat.

### Provar els propers canvis (qa)

Utilitza la branca de desenvolupament si vols provar canvis encara no incorporats a main. Fes les proves preferentment en un entorn que no sigui de producció.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

### Opcions d'instal·lació

L'instal·lador interactiu de Proxmox ofereix tres modalitats:

| Modalitat | Comportament |
|---|---|
| CT nou | Tria ID lliure, nom de host, emmagatzematge actiu, plantilla Debian 12/13, pont de xarxa, DHCP o IPv4 fixa, CPU, RAM, disc i port. PCC crea un CT sense privilegis amb nesting/keyctl i prepara Docker Engine i Compose v2. |
| CT existent amb Docker | Selecciona un CT local compatible en execució. PCC reutilitza Docker i Compose operatius sense modificar paquets ni configuració LXC. |
| CT existent sense Docker | Selecciona un CT compatible Debian 12/13 en execució amb les funcionalitats LXC necessàries ja habilitades. PCC prepara Docker i Compose amb aprovació explícita; no modifica la configuració LXC existent. |

Alternativament, instal·la PCC des d'una còpia completa del repositori en un host Linux amb Docker Engine i Compose v2 operatius, mitjançant `./install.sh`. Consulta la [guia d'instal·lació](docs/INSTALL.ca.md) per als ports explícits, noms d'instància, comprovacions prèvies i opcions no interactives.

El port predeterminat de la interfície és 8080 si està lliure; la selecció automàtica utilitza un altre port disponible si cal. L'instal·lador Proxmox instal·la a `/opt/proxmox-control-center`, fixa el commit d'origen, comprova la salut de l'aplicació i mostra l'URL. Rebutja directoris d'instal·lació desconeguts i instal·lacions completades; només es pot reprendre un estat incomplet propietat de l'instal·lador. No destrueix CT. Consulta [INSTALL.ca.md](docs/INSTALL.ca.md) per recuperar una instal·lació.

## Requisits del sistema i de xarxa

- **Instal·lador Proxmox:** root al node PVE local de destinació, pct/pvesm/pveam i Python 3 operatius, accés a emmagatzematge i pont de xarxa adequats, ID de CT lliure per a un CT nou i accés de xarxa/DNS a descàrregues del codi, repositoris Debian i Docker i registres d'imatges.
- **Host Docker:** Docker Engine i Compose v2 operatius; amd64 o arm64 per a l'instal·lador local. Debian 12/13 per preparar Docker automàticament. Els CT existents necessiten configuració nesting/keyctl compatible. Es rebutgen instal·lacions Docker parcials o no operatives.
- **Recursos:** reserva almenys 2 GiB lliures per a la compilació inicial i l'execució local; la compilació, els registres i les dades poden necessitar més espai. Valors predeterminats del CT nou: 2 nuclis CPU, 2 GiB RAM i 16 GiB de disc. Monitoritza l'ús real d'emmagatzematge, especialment amb thin provisioning.
- **Connectivitat:** accés del navegador al port TCP de PCC seleccionat, connectivitat de PCC amb l'API HTTPS de Proxmox (habitualment 8006) i SSH (habitualment 22) als hosts de les funcionalitats que utilitzen SSH explícitament. Els altres endpoints depenen de la configuració.
- **Seguretat:** mantén la interfície en una xarxa de confiança i utilitza HTTPS per a les credencials. No exposis públicament una interfície administrativa insegura. Verifica els certificats dels servidors i les claus SSH dels hosts; desactiva la verificació TLS només si acceptes deliberadament un certificat autosignat conegut i de confiança.

## Configuració web inicial i assistents

La instal·lació de PCC és independent de la preparació d'un host gestionat i de la instal·lació d'aplicacions. PCC ofereix assistents guiats per habilitar les funcionalitats necessàries.

1. **Proxmox:** obre l'URL que mostra l'instal·lador. L'assistent ofereix configuració automàtica o manual. La configuració automàtica utilitza credencials administratives temporals per crear una identitat de servei, un rol i un token API dedicats. La contrasenya d'administrador està dissenyada per mantenir-se només en memòria durant l'operació i descartar-se després, sense desar-la a la configuració ni als registres. La configuració manual utilitza credencials existents amb permisos adequats. El rol PCCOperator està dissenyat al voltant dels privilegis Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options i VM.PowerMgmt. Revisa les ACL i els permisos reals del token en lloc de concedir accés administratiu general per a operacions rutinàries. Si tens dubtes sobre com PCC tracta la contrasenya d'administrador de Proxmox, demana al teu assistent d'IA preferit que inspeccioni el codi font públic, incloent-hi el tractament de credencials i el flux de configuració inicial. No comparteixis la contrasenya amb l'assistent d'IA.
2. **Contenidors:** l'inventari està disponible després de configurar Proxmox. Configura les funcionalitats addicionals que necessitis; la descoberta per si sola no concedeix permisos.
3. **Apps:** prepara o selecciona explícitament un host gestionat d'aplicacions (Managed App Host) mitjançant l'assistent. Revisa l'estat de Docker/Compose, la identitat SSH i la confiança del host, les ordres remotes restringides, els permisos, les arrels d'emmagatzematge i la política. Es poden descobrir aplicacions Docker existents. Les polítiques managed, limited i readonly regulen les accions permeses; els hosts readonly i limited no són candidats a allotjar noves aplicacions.
4. **Xarxa:** utilitza l'assistent per configurar una identitat SSH per al host de xarxa corresponent, verifica la clau del host i autoritza només les ordres necessàries. És opcional per a les altres funcionalitats.
5. **Emmagatzematge extern / TrueNAS:** habilita el servei SSH a TrueNAS i utilitza l'assistent de PCC per triar host i usuari, crear o seleccionar una identitat SSH, verificar la clau del servidor i autoritzar la clau pública per a les operacions de lectura necessàries. PCC utilitza aquest accés per obtenir informació d'emmagatzematge i ZFS.
6. **Nginx Proxy Manager i Projectes:** configura els seus endpoints, credencials i polítiques quan sigui necessari; no són requisits previs per instal·lar PCC.

No incorporis mai credencials ni dades d'execució al repositori Git. Utilitza el magatzem de credencials, conserva les dades persistents durant les actualitzacions i limita l'abast de les identitats i permisos. Evita repetir la configuració automàtica des de diverses instàncies PCC contra la mateixa destinació fins que s'hagi verificat el comportament davant de col·lisions d'identitats.

## Documentació

- [Instal·lació i recuperació](docs/INSTALL.ca.md)
- [Guia del producte per a agents](README_AGENTS.md)
- [Directrius de desenvolupament per a agents](AGENTS.md)

Els canvis de desenvolupament es preparen a qa, es validen mitjançant CI i entorns de proves aïllats, i es promocionen a main després de validar-los. Els entorns de producció no s'utilitzen per a proves de desenvolupament.
