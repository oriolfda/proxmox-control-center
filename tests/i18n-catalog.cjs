const assert=require("node:assert/strict");require("../static/js/i18n.js");const i=globalThis.PCCI18n;assert.deepEqual(Object.keys(i.catalogs),["ca","en","es","gl","eu"]);for(const lang of Object.keys(i.catalogs)){assert.deepEqual(Object.keys(i.catalogs[lang]).sort(),Object.keys(i.catalogs.ca).sort());for(const value of Object.values(i.catalogs[lang]))assert.ok(value.trim());}assert.equal(i.t("Xarxa"),"Xarxa");
const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
for(const match of html.matchAll(/data-i18n(?:-title|-initial)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}

const projectTemplate=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8").split("let currentPage=")[0];
for(const match of projectTemplate.matchAll(/data-i18n(?:-title)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}

const source=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8");
new (require("node:vm").Script)(source);
for(const match of source.matchAll(/(?:PCCI18n(?:\?\.)?\.?t\(|data-i18n(?:-title|-initial)?=)"([^"\n]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}
assert.ok(!source.includes("id=\"sshTitle\" data-i18n="),"SSH dynamic title must not be overwritten by observer");
assert.ok(!source.includes("data-install-console-state data-i18n="),"Console state must not be overwritten by observer");
assert.ok(source.includes("storageEsc(window.PCCI18n.t(\"Consultant backups…\"))"),"Backup loading must use in-scope escape helper");

const qaSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/default-qa.js"),"utf8");
new (require("node:vm").Script)(qaSource);
for(const match of qaSource.matchAll(/PCCI18n\.t\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);

assert.ok(qaSource.includes('prod?.row.dataset.routeState==="Desplegat a producció"'),"Preserve internal production state comparison");
assert.ok(qaSource.includes('result.steps.join(",")!==Object.keys(phases).join(",")'),"Preserve simulation phase validation");

assert.ok(qaSource.includes('x.dataset.actionKind==="deploy"'));
assert.ok(!qaSource.includes('/^Desplegar/.test(x.textContent)'));
assert.ok(qaSource.includes('row.dataset.routeState=row.cells[4].textContent'));

const updateSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/pcc-update.js"),"utf8");
new (require("node:vm").Script)(updateSource);
for(const match of updateSource.matchAll(/\bt\("([^"\n]+)"/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);
assert.ok(updateSource.includes("status.current===target"));
assert.ok(updateSource.includes('fetch("/api/pcc-update/execute",{method:"POST"})'));

const projectsSource=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/projects.js"),"utf8");
new (require("node:vm").Script)(projectsSource);
for(const match of projectsSource.matchAll(/\bt\("([^"\n]+)"\)/g))for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);
assert.ok(projectsSource.includes('actions.includes("deploy")?["deploy"]:[]'));
assert.ok(projectsSource.includes('operation.status==="succeeded"'));
assert.ok(projectsSource.includes('JSON.stringify(action==="approve"?{expected_sha:expectedSha}:{})'));
