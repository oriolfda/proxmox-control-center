/* Generic, read-only Projects inventory view. No deployment controls. */
(function () {
  "use strict";
  const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
  const shortSha = value => value ? escapeHtml(String(value).slice(0, 10)) : "—";
  const panel = inner => '<section style="border:1px solid var(--border,#374151);border-radius:12px;padding:20px">' + inner + '</section>';

  async function renderProjects() {
    const title = document.getElementById("title");
    const subtitle = document.getElementById("subtitle");
    const summary = document.getElementById("summary");
    const content = document.getElementById("content");
    title.textContent = "Projectes";
    subtitle.textContent = "Inventari de lliuraments · només lectura";
    summary.textContent = "Sense operacions de desplegament";
    content.innerHTML = panel('<h2>Projectes</h2><p>Carregant inventari…</p>');
    let response, data;
    try {
      response = await fetch("/api/projects", {headers: {"Accept": "application/json"}, cache: "no-store"});
      data = await response.json();
    } catch (_) {
      data = {ok: false, error: "No s’ha pogut contactar amb el backend."};
    }
    if (window.currentPage !== "projects") return;
    if (!response?.ok || !data?.ok) {
      let source = null;
      try {
        const status = await fetch("/api/projects/source", {cache: "no-store"});
        if (status.ok) source = (await status.json()).source;
      } catch (_) {}
      if (window.currentPage !== "projects") return;
      const detail = source?.configured
        ? "La font està configurada però l’inventari no està disponible. Comproveu la connexió segura i l’estat de l’orquestrador."
        : "La font de projectes encara no està configurada. Cal definir l’endpoint HTTPS i una credencial al proveïdor Projectes.";
      content.innerHTML = panel('<h2>Inventari no disponible</h2><p>' + escapeHtml(detail) + '</p>');
      return;
    }
    const projects = Array.isArray(data.projects) ? data.projects : [];
    const pending = projects.filter(p => !p.validated_commit || p.validated_commit !== p.deployed_commit);
    const header = panel(
      '<h2 style="margin-top:0">Centre de projectes</h2>' +
      '<p>Entorn: <strong>' + escapeHtml(data.environment || "No indicat") + '</strong> · ' +
      projects.length + ' projectes · ' + pending.length + ' pendents de validació</p>' +
      (data.stale ? '<p role="status">⚠ Les dades són antigues. Última captura: ' + escapeHtml(data.generated_at) + '</p>' : '') +
      '<p style="opacity:.7">Dades facilitades per l’orquestrador configurat. Cap acció de desplegament habilitada.</p>'
    );
    const rows = projects.map(p => {
      const validated = !!p.validated_commit && p.validated_commit === p.deployed_commit;
      const status = validated ? "Validat" : p.validated_commit ? "Validació d’un altre commit" : "Pendent";
      return '<tr>' +
        '<td style="padding:12px">' + escapeHtml(p.id) + '</td>' +
        '<td style="padding:12px">' + escapeHtml(p.manifest || "—") + '</td>' +
        '<td style="padding:12px;font-family:monospace" title="' + escapeHtml(p.prepared_commit || "") + '">' + shortSha(p.prepared_commit) + '</td>' +
        '<td style="padding:12px;font-family:monospace" title="' + escapeHtml(p.deployed_commit || "") + '">' + shortSha(p.deployed_commit) + '</td>' +
        '<td style="padding:12px">' + escapeHtml(status) + '</td></tr>';
    }).join("");
    const table = panel('<h3>Catàleg de projectes</h3>' +
      (projects.length ? '<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;text-align:left">' +
      '<thead><tr><th>Projecte</th><th>Manifest</th><th>Preparat</th><th>Desplegat</th><th>Validació</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' : '<p>No hi ha projectes registrats.</p>'));
    content.innerHTML = '<div style="display:grid;gap:16px;max-width:1180px;margin:0 auto">' + header + table + '</div>';
  }

  window.renderProjectsTemplate = renderProjects;
})();
