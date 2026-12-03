# PCC Widget SDK — preview 1

A widget is a JSON document with schema_version: 1, id, title, provider, selection, html, css and js. Import it from Overview > Personalitzar > Importar / crear widget. Save the Overview to persist it. Export using the widget editor.

HTML, CSS and JavaScript execute in an iframe without same-origin access. No external network or server actions are provided. Use native DOM or Web Components. The runtime injects pcc.data() (Promise of rows with id, label, value), pcc.settings() and pcc.provider. Data is a snapshot from the existing provider, refreshed when Overview renders. Providers currently implemented: apps.status, containers.pressure, disks.temperature, disks.health. Values are display strings, not yet a typed inventory API. Other providers are pending. The example exported from the UI demonstrates a standalone widget.

This preview uses a single portable JSON file; ZIP packaging and typed multi-capability data are future increments.

Official Apps and disk temperature widgets ship HTML/CSS/JS. Rows add structured fields: Apps ct/name/status; disks name/source/temperature/usage_percent/pool/health. Missing usage is null. pcc.navigate(id) opens a matching installed app from an Apps widget. Select up to three apps using the official widget editor.

The Overview design sidebar now includes Explorar dades / SDK. It lists registered providers, official definitions and actual snapshots from saved widget instances. Exportar kit SDK per a IA downloads a JSON development kit with instructions, example and snapshots. Snapshots can contain local inventory names; review before sharing externally. The kit is documentation, not itself an importable widget. Providers without a saved instance have no sample.

Live refresh: pcc.subscribe(callback) receives changed row snapshots without recreating the iframe. Call pcc.data() once for initial rendering, then subscribe. Older custom widgets that only read once must opt in to live updates. Official Apps and temperature widgets subscribe automatically.

Import a widget directly from a local JSON file using the editor file picker. Apps and container pressure samples are available in the explorer even without a saved widget. Container rows expose cpu_percent, memory_percent, disk_percent, name and status. Use pcc.subscribe for live refresh.

Module providers: backups.coverage (VM coverage and latest backup timestamp), projects.pending (available actions and QA/deployed commits), network.interfaces (interface state), proxy.domains (enabled configuration, domains and certificate ID). Proxy enabled does not imply reachable or valid TLS. Project available actions do not imply mandatory work. The explorer can fetch samples on demand. Module reads are cached for 60 seconds.
