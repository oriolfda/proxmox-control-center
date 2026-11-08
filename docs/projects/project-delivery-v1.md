# Projectes v1 — Contracte funcional i límits

## Objectiu
Gestionar el cicle de lliurament de projectes des del repositori final autoritzat fins als entorns de proves i producció. PCC no gestiona com es desenvolupa el codi ni els repositoris previs.

## Responsabilitats
- PCC: descobriment, catàleg, configuració del mòdul, visualització d'estats, sol·licituds explícites d'operacions i aprovacions.
- Repositori final (Forgejo a URIester): font autoritzada de commits per al desplegament. Un únic repositori final és suficient; GitHub no és requisit.
- Orquestrador (O01 a URIester): autorització, verificacions existents, registre de validacions i promoció.
- Motors d'entorn (T01 i P01 a URIester): preparació, desplegament, consulta d'estat i recuperació, amb els contractes existents.
- Agents de desenvolupament (ChatGPT, Claude, OpenClaw, persones): externs al contracte de Projectes.

## Configuració
Projectes disposa de configuració pròpia. El setup genèric de PCC pot oferir iniciar-ne la configuració opcional, però no ha d'imposar repositoris, hosts ni orquestradors.
- Repositoris finals: un o diversos proveïdors Git, permisos mínims de lectura per descobrir.
- Orquestrador: endpoint/contracte i capacitats; no introduir accés SSH directe de PCC als motors.
- Entorns: noms i destinacions configurables, no codificar T01/P01.
- Polítiques per projecte: desplegament QA manual/automàtic i promoció manual/automàtica/desactivada. Per defecte, manual.
- Descobriment: fonts i abast configurables.

## Descobriment i alta
Dos punts d'entrada cap al mateix assistent: repositori final descobert o aplicació/stack existent seleccionat.
Un repositori accessible és candidat, no un projecte gestionat automàticament. Branques main/qa són convencions, no requisits universals. Relacionar repositoris amb manifests existents a través de l'orquestrador/motor, sense duplicar-los a PCC.
Classificació: descobert, configurable, preparat, gestionat. No executar canvis per efecte del descobriment.
Alta manual: vincular o crear repositori opcionalment, definir branques i entorns, generar/revisar manifest, persistència, secrets, ports i permisos, mostrar pla i exigir confirmació abans d'actuar.

## Primera versió incremental
1. Consultes de només lectura: projectes registrats, repositori final, SHA QA, SHA desplegat a proves, SHA validat i estat de producció, distingint desconegut de no configurat.
2. UI Projectes: catàleg, detall i configuració pròpia, estats d'origen identificats, errors visibles.
3. Accions manuals amb autorització: preparar/desplegar proves, marcar validació funcional per aprovació humana, comprovar i executar promoció a producció. Reutilitzar exclusivament els contractes existents.
4. Posteriorment: alta guiada, descobriment ampliat, automatització event-driven i adaptadors com n8n.

## Invariants de seguretat
- No modificar CT110, CT911 ni P01 sense aprovació específica.
- No duplicar les verificacions de O01 ni canviar els contractes provats de QA-Suite/BOTC.
- No mostrar ni registrar secrets. Credencials amb mínim privilegi.
- Desplegar a proves no equival a validar; validar requereix aprovació funcional explícita.
- Una promoció exigeix confirmació explícita i verificacions de l'orquestrador.
- No fer polling/cron per sincronitzar Git: esdeveniments i webhooks.
- No aplicar canvis automàtics a projectes descoberts.
- No assumir que P01 és el destí productiu de PCC: CT110 és la instal·lació actual de producció i qualsevol migració requereix una decisió separada.
