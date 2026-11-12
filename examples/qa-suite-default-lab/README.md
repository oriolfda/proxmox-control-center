# QA Suite Default Lab

Aplicació web mínima i independent, sense secrets, bases de dades, volums ni connexions a QA-Suite. Només codi font: **no es desplega ni es registra automàticament**.

Per a una prova futura, crear un repositori propi a Forgejo (després d'aprovació), assignar un sandbox descartable exclusiu i registrar el binding `test-qa-suite-default-lab` / `test-qa` al Default Deployer. No compartir xarxes, ports ni dades amb cap servei existent. La imatge Nginx és una dependència de laboratori i la seva execució ha de ser explícita.
