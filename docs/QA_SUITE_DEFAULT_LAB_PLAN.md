# qa-suite-default-lab — proposta executable sense infraestructura real

Aquest directori és una **plantilla**, no un projecte registrat ni desplegat. No inclou dades de QA-Suite ni en copia cap volum.

## Identitats proposades
- Repositori independent pendent d'aprovació: \`Uriester/qa-suite-default-lab\` a Forgejo
- Identificador intern: \`test-qa-suite-default-lab\`
- Target intern: \`test-qa\`
- Branca: \`qa\`
- Sandbox: directori descartable dedicat, sense cap muntatge del QA-Suite existent

## Primera prova
1. Crear un repositori nou amb una app mínima de demostració, no una còpia de la base de dades real.
2. Publicar un commit \`qa\`, descobrir-ne el SHA i registrar el binding al Default Deployer.
3. Fer el desplegament opt-in i comprovar-ne l'estat des de Dev-Projects.
4. Canviar el text de la demo, publicar un segon commit i repetir el desplegament.
5. Validar manualment. Cap promoció automàtica.

Per migrar a una còpia real de QA-Suite, primer auditar els seus serveis, imatges, dependències, secrets, volums i ports. No crear recursos a Forgejo ni als CT en aquesta fase.
