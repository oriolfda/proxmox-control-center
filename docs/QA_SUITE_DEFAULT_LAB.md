# qa-suite-default-lab — disseny del laboratori

## Objectiu
Projecte real de laboratori per validar Git/qa → Default Deployer → QA → validació manual dins Dev-Projects, sense fer servir O01 per desplegar-lo.

## Separació obligatòria
- Repositori Forgejo propi: proposta \`Uriester/qa-suite-default-lab\`; **no creat**.
- Còpia de codi de QA-Suite amb dades de demostració, sense dades de producció, secrets, volums ni xarxes compartits.
- Nom Compose, base de dades, volums i ports exclusius; cap connexió al QA-Suite actual.
- Destinació descartable dedicada, fora dels desplegaments T01/P01 actuals.
- Cap alta automàtica al backend ni execució Docker amb aquesta proposta.
- El backend actual només permet desplegaments de prova amb identificadors \`test-*\` i sandbox configurat; el nom visual pot ser \`qa-suite-default-lab\`, amb binding intern \`test-qa-suite-default-lab/test-qa\`.

## Fases proposades
1. Revisar origen, dependències, dades i Compose de QA-Suite abans de copiar res.
2. Aprovar repositori, sandbox, noms de xarxa/volums i ports exclusius.
3. Crear el repositori de laboratori, carregar dades fictícies i publicar branca qa.
4. Registrar el binding Default al PCC i verificar inventari, SHA i botons a Dev-Projects.
5. Fer el primer desplegament QA amb Docker opt-in i validar manualment.

No crear ni modificar recursos reals fins a l'aprovació explícita de la fase 2.
