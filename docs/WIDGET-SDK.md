# PCC Widget SDK — preview 1

A widget is a JSON document with schema_version: 1, id, title, provider, selection, html, css and js. Import it from Overview > Personalitzar > Importar / crear widget. Save the Overview to persist it. Export using the widget editor.

HTML, CSS and JavaScript execute in an iframe without same-origin access. No external network or server actions are provided. Use native DOM or Web Components. The runtime injects pcc.data() (Promise of rows with id, label, value), pcc.settings() and pcc.provider. Data is a snapshot from the existing provider, refreshed when Overview renders. Providers currently implemented: apps.status, containers.pressure, disks.temperature, disks.health. Values are display strings, not yet a typed inventory API. Other providers are pending. The example exported from the UI demonstrates a standalone widget.

This preview uses a single portable JSON file; ZIP packaging and typed multi-capability data are future increments.
