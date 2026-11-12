# QA Suite Default Lab — preparat, no desplegat

Aplicació de prova autònoma: cap dada, volum, credencial o xarxa de QA-Suite.

- `default-deployer.config.example.json`: configuració **inerta** que compleix l'esquema del Default Deployer. El domini `forgejo.example.invalid` és deliberadament no resoluble: no s'ha creat cap repositori.
- `compose.yaml`: servei web sense ports publicats, sense volums i amb xarxa interna exclusiva de Compose.
- `Dockerfile` i `index.html`: aplicació mínima de prova, identificable per versió.

## Abans de qualsevol desplegament

1. Revisar i aprovar el host sandbox, el directori arrel i els permisos; verificar que cap camí coincideix amb T01/P01/QA-Suite.
2. Crear **amb autorització** un repositori Forgejo independent i substituir l'URL fictícia.
3. Preparar la branca `qa`, publicar el codi i verificar el SHA exacte.
4. Crear els directoris autoritzats i registrar el fitxer de configuració amb `PCC_DEPLOYER_CONFIG_FILE`, només al sandbox aprovat.
5. Configurar els secrets i flags d'opt-in de QA; executar una prova explícita, mai automàtica.

El fitxer d'exemple no s'activa per si mateix. No hi ha promoció automàtica ni connexions amb el QA-Suite existent.
