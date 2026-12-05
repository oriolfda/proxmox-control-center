const assert=require("node:assert/strict");require("../static/js/i18n.js");const i=globalThis.PCCI18n;assert.deepEqual(Object.keys(i.catalogs),["ca","en","es","gl","eu"]);for(const lang of Object.keys(i.catalogs)){assert.deepEqual(Object.keys(i.catalogs[lang]).sort(),Object.keys(i.catalogs.ca).sort());for(const value of Object.values(i.catalogs[lang]))assert.ok(value.trim());}assert.equal(i.t("Xarxa"),"Xarxa");
const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
for(const match of html.matchAll(/data-i18n(?:-title|-initial)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}

const projectTemplate=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/js/control-center.js"),"utf8").split("let currentPage=")[0];
for(const match of projectTemplate.matchAll(/data-i18n(?:-title)?="([^"]+)"/g)){for(const catalog of Object.values(i.catalogs))assert.ok(Object.hasOwn(catalog,match[1]),match[1]);}
