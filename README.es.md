# Proxmox Control Center (PCC)

[English](README.md) · [Català](README.ca.md) · [Español](README.es.md) · [Galego](README.gl.md) · [Euskara](README.eu.md)

Proxmox Control Center (PCC) es una plataforma web de control autoalojada para Proxmox VE y sus servicios asociados. Está diseñada para instalaciones independientes de Proxmox, con proveedores configurables y sin presuposiciones sobre una infraestructura concreta.

## Qué hace PCC

- **Vista general:** widgets configurables de salud de la infraestructura, recursos, almacenamiento, red, copias de seguridad y despliegues.
- **Contenedores:** inventario de máquinas virtuales (VM) y contenedores (CT) de Proxmox, con estado, uso de recursos, aplicaciones en ejecución en cada CT configurado y operaciones de encendido y apagado admitidas.
- **Apps y Descubrir:** descubre y gestiona aplicaciones Docker existentes en hosts autorizados explícitamente, explora aplicaciones disponibles, instala nuevas aplicaciones, consulta registros, actualiza y desinstala según los permisos del host.
- **Red:** información de interfaces y puentes de red, monitorización de tráfico y pruebas de velocidad mediante el acceso SSH configurado.
- **Discos:** inventario de discos y almacenamiento de Proxmox e información externa de TrueNAS/ZFS.
- **Proxy / Dominios:** integración con Nginx Proxy Manager cuando está configurado.
- **Copias de seguridad:** monitorización de solo lectura de cobertura, programación, historial de ejecuciones y destinos de almacenamiento. PCC no gestiona ni modifica las tareas de copia.
- **Proyectos:** despliega tus propios proyectos de software entre entornos de pruebas (QA) y producción, con validación y promoción controladas. El despliegue de proyectos es independiente del catálogo Apps y de la gestión de aplicaciones.
- **Configuración:** proveedores, infraestructura, identidades SSH, funcionalidades, preferencias y configuración de despliegue.

En esta documentación, CT significa Container (contenedor LXC de Proxmox). Las funcionalidades opcionales están disponibles cuando se configuran sus proveedores y permisos necesarios.

## Primera instalación

### Instalación estándar (main)

En el **nodo Proxmox de destino**, como root, descarga, revisa y ejecuta el instalador:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
less install.sh
bash install.sh
```

La rama main es el canal estándar de versiones. El instalador inicial de Proxmox está disponible actualmente en qa y el comando de main será aplicable cuando se haya promovido el instalador a dicha rama.

### Probar los próximos cambios (qa)

Utiliza la rama de desarrollo si quieres probar cambios que todavía no se han incorporado a main. Utiliza preferentemente un entorno que no sea de producción.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

### Opciones de instalación

El instalador interactivo de Proxmox ofrece tres modalidades:

| Modalidad | Comportamiento |
|---|---|
| CT nuevo | Elige ID libre, nombre de host, almacenamiento activo, plantilla Debian 12/13, puente de red, DHCP o IPv4 fija, CPU, RAM, disco y puerto. PCC crea un CT sin privilegios con nesting/keyctl y prepara Docker Engine y Compose v2. |
| CT existente con Docker | Selecciona un CT local compatible en ejecución. PCC reutiliza Docker y Compose operativos sin cambiar paquetes ni configuración LXC. |
| CT existente sin Docker | Selecciona un CT compatible Debian 12/13 en ejecución con las funcionalidades LXC necesarias ya habilitadas. PCC prepara Docker y Compose tras aprobación explícita; no cambia la configuración LXC existente. |

Como alternativa, instala desde una copia completa del repositorio en un host Linux con Docker Engine y Compose v2 operativos mediante `./install.sh`. Consulta la [guía de instalación](docs/INSTALL.es.md) para especificar puertos, nombres de instancia, comprobaciones previas y opciones no interactivas.

El puerto predeterminado de la interfaz es 8080 si está libre; la selección automática utiliza otro puerto disponible si es necesario. El instalador de Proxmox instala en `/opt/proxmox-control-center`, fija el commit de origen, comprueba el estado de la aplicación y muestra la URL. Rechaza directorios de instalación desconocidos e instalaciones completadas; solo puede reanudarse un estado incompleto propiedad del instalador. No destruye CT. Consulta [INSTALL.es.md](docs/INSTALL.es.md) para las instrucciones de recuperación.

## Requisitos del sistema y de red

- **Instalador Proxmox:** root en el nodo PVE local de destino, pct/pvesm/pveam y Python 3 operativos, acceso a almacenamiento y puente de red adecuados, ID de CT libre para un CT nuevo y acceso de red/DNS a descargas de código, repositorios Debian y Docker y registros de imágenes.
- **Host Docker:** Docker Engine y Compose v2 operativos; amd64 o arm64 para el instalador local. Debian 12/13 para preparar Docker automáticamente. Los CT existentes necesitan una configuración nesting/keyctl compatible. Se rechazan instalaciones Docker parciales o no operativas.
- **Recursos:** reserva al menos 2 GiB de disco libre para la compilación inicial y ejecución local; la compilación, los registros y los datos pueden requerir más. Valores predeterminados del CT nuevo: 2 núcleos CPU, 2 GiB RAM y 16 GiB de disco. Monitoriza el uso real del almacenamiento, especialmente con thin provisioning.
- **Conectividad:** acceso del navegador al puerto TCP de PCC seleccionado, conectividad de PCC con la API HTTPS de Proxmox (habitualmente 8006) y SSH (habitualmente 22) a los hosts de las funcionalidades que usan SSH explícitamente. Los demás endpoints dependen de la configuración.
- **Seguridad:** mantén la interfaz en una red de confianza y usa HTTPS para las credenciales. No expongas públicamente una interfaz administrativa insegura. Verifica los certificados de los servidores y las claves SSH de los hosts; desactiva la verificación TLS solo si aceptas deliberadamente un certificado autofirmado conocido y de confianza.

## Configuración web inicial y asistentes

La instalación de PCC es independiente de la preparación de un host gestionado y de la instalación de aplicaciones. PCC ofrece asistentes guiados para habilitar las funcionalidades necesarias.

1. **Proxmox:** abre la URL que muestra el instalador. El asistente ofrece configuración automática o manual. La configuración automática utiliza credenciales administrativas temporales para crear una identidad de servicio, un rol y un token API dedicados. La contraseña del administrador está diseñada para mantenerse solo en memoria durante la operación y descartarse después, sin guardarse en la configuración ni en los registros. La configuración manual utiliza credenciales existentes con permisos adecuados. El rol PCCOperator está diseñado en torno a los privilegios Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options y VM.PowerMgmt. Revisa las ACL y los permisos reales del token en lugar de conceder acceso administrativo general para operaciones rutinarias. Si tienes dudas sobre cómo PCC trata la contraseña de administrador de Proxmox, pide a tu asistente de IA preferido que inspeccione el código fuente público, incluido el tratamiento de credenciales y el flujo de configuración inicial. No compartas tu contraseña con el asistente de IA.
2. **Contenedores:** el inventario está disponible tras configurar Proxmox. Configura las funcionalidades adicionales que necesites; el descubrimiento por sí solo no concede permisos.
3. **Apps:** prepara o selecciona explícitamente un host gestionado de aplicaciones (Managed App Host) mediante el asistente. Revisa el estado de Docker/Compose, la identidad SSH y la confianza del host, los comandos remotos restringidos, los permisos, las raíces de almacenamiento y la política. Se pueden descubrir aplicaciones Docker existentes. Las políticas managed, limited y readonly regulan las acciones permitidas; los hosts readonly y limited no son candidatos para alojar nuevas aplicaciones.
4. **Red:** utiliza el asistente para configurar una identidad SSH para el host de red correspondiente, verifica la clave del host y autoriza solo los comandos necesarios. Es opcional para las demás funcionalidades.
5. **Almacenamiento externo / TrueNAS:** habilita el servicio SSH en TrueNAS y utiliza el asistente de PCC para elegir host y usuario, crear o seleccionar una identidad SSH, verificar la clave del servidor y autorizar la clave pública para las operaciones de lectura necesarias. PCC utiliza este acceso para recuperar información de almacenamiento y ZFS.
6. **Nginx Proxy Manager y Proyectos:** configura sus endpoints, credenciales y políticas cuando sea necesario; no son requisitos previos para instalar PCC.

Nunca incorpores credenciales ni datos de ejecución al repositorio Git. Utiliza el almacén de credenciales, conserva los datos persistentes durante las actualizaciones y limita el alcance de las identidades y los permisos. Evita repetir la configuración automática desde varias instancias PCC contra el mismo destino hasta que se haya verificado el comportamiento ante colisiones de identidades.

## Documentación

- [Instalación y recuperación](docs/INSTALL.es.md)
- [Guía del producto para agentes](README_AGENTS.md)
- [Directrices de desarrollo para agentes](AGENTS.md)

Los cambios de desarrollo se preparan en qa, se validan mediante CI y entornos de pruebas aislados, y se promocionan a main tras la validación. Los entornos de producción no se utilizan para pruebas de desarrollo.
