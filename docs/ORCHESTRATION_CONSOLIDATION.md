# Consolidació d'orquestració dins de PCC

**Decisió d'arquitectura:** `oriolfda/proxmox-control-center` és l'únic repositori de producte. `pcc-orchestrator` és un prototip d'origen, no un segon producte ni un segon pipeline.

## Estat comprovat

- PCC ja inclou `app/projects_api.py`, `app/project_provider.py`, `app/project_sources.py`, `static/js/projects.js`, `app/orchestrator_inventory.py` i `GET /api/orchestrators`.
- O01 és el servei existent que atén Projectes; **no** cal reinstal·lar-lo.
- El prototip extern conté `orchestrator_contract.py`, `discovery_http.py`, `project_registry.py`, `pcc_secure_discovery.py`, `pcc_response_schema.py`, `pcc_orchestrator_registry.py` i tests.
- El prototip importa mòduls entre si amb noms de nivell superior i pressuposa una API `native-v1`; no es pot copiar a PCC sense adaptar imports, contractes i proves.
- El proveïdor existent de Projectes és `existing-projects`, **no** `native-v1` fins a validar compatibilitat.

## Destinació prevista dins del mateix repositori

- `app/orchestration/contracts.py`: esquemes i validadors del protocol, sense dependències d'infraestructura.
- `app/orchestration/registry.py`: registre d'orquestradors i enllaços de projectes, amb dades persistents sota `/app/data`.
- `app/orchestration/discovery.py`: client HTTPS segur, només lectura, integrat amb el magatzem de credencials existent.
- `app/orchestration/adapters/`: adaptador del proveïdor O01 existent i, posteriorment, adaptadors compatibles amb `native-v1`.
- `app/orchestration/runtime/`: codi de servei que s'executa a O01, **només** després d'inventariar i contrastar el runtime existent.
- `tests/`: proves natives de PCC, incloent compatibilitat de Projectes i contractes.
- `docs/`: protocol, seguretat, migració i procediment de recuperació.

## Ordre segur de migració

1. Inventariar codi i proves del prototip; marcar els fitxers que només són disseny i els que realment s'executen.
2. Portar primer validadors i contractes **purs** amb imports adaptats i proves, sense tocar rutes de producció.
3. Reutilitzar `app/credential_store.py`; no crear una segona base de secrets.
4. Afegir descoberta HTTPS com a capacitat opt-in de només lectura, sense substituir `app/project_provider.py`.
5. Comparar protocol i resposta real d'O01 abans de qualsevol canvi de runtime.
6. Només després de validar T01 i amb aprovació humana, planificar activació o migració d'O01.

## Invariants

- Un sol pipeline de producte: GitHub `qa` → Forgejo `qa` (event-driven) → T01 → aprovació humana → P01.
- No crear `pcc-orchestrator` a Forgejo ni un pipeline paral·lel.
- No tocar CT110, O01, T01 ni P01 des d'aquesta migració de codi.
- No fer `force push`, merges a `main`, desplegaments o aprovacions automàtiques.
- No modificar BOTC, Emma Wedding ni QA-Suite.
- El repositori separat no s'elimina fins que el codi útil, les proves i l'historial rellevant estiguin inventariats i consolidats.
