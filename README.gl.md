# Proxmox Control Center (PCC)

[English](README.md) · [Català](README.ca.md) · [Español](README.es.md) · [Galego](README.gl.md) · [Euskara](README.eu.md)

Proxmox Control Center (PCC) é unha plataforma web de control autoaloxada para Proxmox VE e os seus servizos asociados. Está deseñada para instalacións independentes de Proxmox, con provedores configurables e sen presupostos sobre unha infraestrutura concreta.

## Que fai PCC

- **Vista xeral:** widgets configurables para o estado da infraestrutura, os recursos, o almacenamento, a rede, as copias de seguridade e os despregamentos.
- **Contedores:** inventario de máquinas virtuais (VM) e contedores (CT) de Proxmox, co estado, o uso de recursos, as aplicacións en execución en cada CT configurado e as operacións de acendido e apagado admitidas.
- **Apps e Descubrir:** descubre e xestiona aplicacións Docker existentes en hosts autorizados explicitamente, consulta as aplicacións dispoñibles, instala novas aplicacións, revisa os rexistros, actualiza e desinstala segundo os permisos do host.
- **Rede:** información de interfaces e pontes de rede, monitorización do tráfico e probas de velocidade mediante o acceso SSH configurado.
- **Discos:** inventario de discos e almacenamento de Proxmox e información externa de TrueNAS/ZFS.
- **Proxy / Dominios:** integración con Nginx Proxy Manager cando está configurado.
- **Copias de seguridade:** monitorización de só lectura da cobertura, programación, historial de execucións e destinos de almacenamento. PCC non xestiona nin modifica as tarefas de copia.
- **Proxectos:** desprega os teus propios proxectos de software entre contornos de probas (QA) e produción, con validación e promoción controladas. O despregamento de proxectos é independente do catálogo Apps e da xestión de aplicacións.
- **Configuración:** provedores, infraestrutura, identidades SSH, funcionalidades, preferencias e configuración de despregamento.

Nesta documentación, CT significa Container (contedor LXC de Proxmox). As funcionalidades opcionais están dispoñibles cando se configuran os provedores e permisos necesarios.

## Primeira instalación

### Instalación estándar (main)

No **nodo Proxmox de destino**, como root, descarga, revisa e executa o instalador:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
less install.sh
bash install.sh
```

A rama main é a canle estándar de versións. O instalador inicial de Proxmox está dispoñible actualmente en qa e a orde de main será aplicable cando o instalador se promova a esa rama.

### Probar os próximos cambios (qa)

Utiliza a rama de desenvolvemento se queres probar cambios aínda non incorporados a main. Emprega preferentemente un contorno que non sexa de produción.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

### Opcións de instalación

O instalador interactivo de Proxmox ofrece tres modalidades:

| Modalidade | Comportamento |
|---|---|
| CT novo | Escolle un ID libre, nome do host, almacenamento activo, modelo Debian 12/13, ponte de rede, DHCP ou IPv4 fixa, CPU, RAM, disco e porto. PCC crea un CT sen privilexios con nesting/keyctl e prepara Docker Engine e Compose v2. |
| CT existente con Docker | Selecciona un CT local compatible en execución. PCC reutiliza Docker e Compose operativos sen cambiar paquetes nin a configuración LXC. |
| CT existente sen Docker | Selecciona un CT compatible Debian 12/13 en execución coas funcionalidades LXC necesarias xa habilitadas. PCC prepara Docker e Compose tras aprobación explícita; non modifica a configuración LXC existente. |

Como alternativa, instala desde unha copia completa do repositorio nun host Linux con Docker Engine e Compose v2 operativos mediante `./install.sh`. Consulta a [guía de instalación](docs/INSTALL.gl.md) para especificar portos, nomes de instancia, comprobacións previas e opcións non interactivas.

O porto predeterminado da interface é 8080 se está libre; a selección automática utiliza outro porto dispoñible se é necesario. O instalador Proxmox instala en `/opt/proxmox-control-center`, fixa o commit de orixe, comproba o estado da aplicación e mostra o URL. Rexeita directorios de instalación descoñecidos e instalacións completadas; só se pode retomar un estado incompleto pertencente ao instalador. Non destrúe CT. Consulta [INSTALL.gl.md](docs/INSTALL.gl.md) para as instrucións de recuperación.

## Requisitos do sistema e da rede

- **Instalador Proxmox:** root no nodo PVE local de destino, pct/pvesm/pveam e Python 3 operativos, acceso a almacenamento e ponte de rede adecuados, ID de CT libre para un CT novo e acceso de rede/DNS ás descargas de código, repositorios Debian e Docker e rexistros de imaxes.
- **Host Docker:** Docker Engine e Compose v2 operativos; amd64 ou arm64 para o instalador local. Debian 12/13 para preparar Docker automaticamente. Os CT existentes necesitan unha configuración nesting/keyctl compatible. Rexéitanse instalacións Docker parciais ou non operativas.
- **Recursos:** reserva polo menos 2 GiB de disco libre para a compilación inicial e a execución local; a compilación, os rexistros e os datos poden precisar máis espazo. Valores predeterminados do CT novo: 2 núcleos CPU, 2 GiB RAM e 16 GiB de disco. Monitoriza o uso real do almacenamento, especialmente con thin provisioning.
- **Conectividade:** acceso do navegador ao porto TCP de PCC seleccionado, conectividade de PCC coa API HTTPS de Proxmox (habitualmente 8006) e SSH (habitualmente 22) aos hosts das funcionalidades que utilizan SSH explicitamente. Os demais endpoints dependen da configuración.
- **Seguridade:** mantén a interface nunha rede de confianza e utiliza HTTPS para as credenciais. Non expoñas publicamente unha interface administrativa insegura. Verifica os certificados dos servidores e as claves SSH dos hosts; desactiva a verificación TLS só cando aceptes deliberadamente un certificado autoasinado coñecido e de confianza.

## Configuración web inicial e asistentes

A instalación de PCC é independente da preparación dun host xestionado e da instalación de aplicacións. PCC ofrece asistentes guiados para habilitar as funcionalidades necesarias.

1. **Proxmox:** abre o URL que mostra o instalador. O asistente ofrece configuración automática ou manual. A configuración automática utiliza credenciais administrativas temporais para crear unha identidade de servizo, un rol e un token API dedicados. O contrasinal de administración está deseñado para permanecer só na memoria durante esta operación e descartarse despois, sen gardarse na configuración nin nos rexistros. A configuración manual utiliza credenciais existentes con permisos adecuados. O rol PCCOperator está deseñado arredor dos privilexios Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options e VM.PowerMgmt. Revisa as ACL e os permisos reais do token en lugar de conceder acceso administrativo xeral para operacións rutineiras. Se tes dúbidas sobre como PCC trata o contrasinal de administración de Proxmox, pídelle ao teu asistente de IA preferido que inspeccione o código fonte público, incluído o tratamento de credenciais e o fluxo de configuración inicial. Non compartas o contrasinal co asistente de IA.
2. **Contedores:** o inventario está dispoñible tras configurar Proxmox. Configura as funcionalidades adicionais que precises; o descubrimento por si só non concede permisos.
3. **Apps:** prepara ou selecciona explicitamente un host xestionado de aplicacións (Managed App Host) mediante o asistente. Revisa o estado de Docker/Compose, a identidade SSH e a confianza do host, as ordes remotas restrinxidas, os permisos, as raíces de almacenamento e a política. Pódense descubrir aplicacións Docker existentes. As políticas managed, limited e readonly regulan as accións permitidas; os hosts readonly e limited non son candidatos para aloxar novas aplicacións.
4. **Rede:** utiliza o asistente para configurar unha identidade SSH para o host de rede correspondente, verifica a clave do host e autoriza só as ordes necesarias. É opcional para as demais funcionalidades.
5. **Almacenamento externo / TrueNAS:** habilita o servizo SSH en TrueNAS e utiliza o asistente de PCC para escoller host e usuario, crear ou seleccionar unha identidade SSH, verificar a clave do servidor e autorizar a clave pública para as operacións de lectura necesarias. PCC utiliza este acceso para obter información de almacenamento e ZFS.
6. **Nginx Proxy Manager e Proxectos:** configura os seus endpoints, credenciais e políticas cando sexa necesario; non son requisitos previos para instalar PCC.

Nunca incorpores credenciais nin datos de execución ao repositorio Git. Utiliza o almacén de credenciais, conserva os datos persistentes durante as actualizacións e limita o alcance das identidades e permisos. Evita repetir a configuración automática desde varias instancias PCC contra o mesmo destino ata que se verifique o comportamento ante colisións de identidades.

## Documentación

- [Instalación e recuperación](docs/INSTALL.gl.md)
- [Guía do produto para axentes](README_AGENTS.md)
- [Directrices de desenvolvemento para axentes](AGENTS.md)

Os cambios de desenvolvemento prepáranse en qa, valídanse mediante CI e contornos de probas illados, e promóvense a main tras a validación. Os contornos de produción non se utilizan para probas de desenvolvemento.
