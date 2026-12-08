"""Declarative, non-executable Overview widget definitions."""
import json
import re

SCHEMA_VERSION = 1
PROVIDERS = {
    "overview.attention": ("overview", "Requereix la teva atenció"),
    "apps.status": ("apps", "Estat d'aplicacions"),
    "containers.pressure": ("containers", "Pressió de recursos"),
    "disks.temperature": ("disks", "Temperatura dels discos"),
    "disks.health": ("disks", "Salut dels discos"),
    "backups.coverage": ("backups", "Cobertura de backups"),
    "projects.pending": ("projects", "Accions pendents"),
    "network.interfaces": ("network", "Interfícies de xarxa"),
    "proxy.domains": ("proxy", "Dominis i proxy"),
}
PROVIDERS.update({"overview.infrastructure":["overview","Salut de la infraestructura"],"overview.resources":["overview","Recursos del servidor"],"overview.capacity":["disks","Capacitat d’emmagatzematge"],"overview.ssl":["proxy","Certificats SSL"],"overview.zfs":["disks","Salut ZFS"],"overview.io":["disks","Rendiment d’emmagatzematge"],"overview.traffic":["network","Trànsit de xarxa"],"overview.internet":["network","Estat d’Internet"],"overview.deployments":["projects","Estat dels desplegaments"]})
FIELDS = {"schema_version", "id", "title", "provider", "selection",
          "only_problems", "warning", "critical", "refresh_seconds", "html", "css", "js", "ssl_filters", "ssl_days"}
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}\Z")


def validate_widget(value):
    if not isinstance(value, dict) or set(value) - FIELDS:
        raise ValueError("Invalid widget fields")
    if type(value.get("schema_version")) is not int or value["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported widget schema")
    for key in ("id", "provider", "title"):
        if not isinstance(value.get(key), str):
            raise ValueError("Missing widget " + key)
    if not ID.fullmatch(value["id"]) or value["provider"] not in PROVIDERS:
        raise ValueError("Unknown widget identity or provider")
    if not value["title"].strip() or len(value["title"]) > 120:
        raise ValueError("Invalid title")
    selection = value.get("selection", [])
    if not isinstance(selection, list) or len(selection) > 200 or any(
        not isinstance(item, str) or not item or len(item) > 256 for item in selection
    ):
        raise ValueError("Invalid selection")
    refresh = value.get("refresh_seconds", 60)
    minimum = 1 if value["provider"] in {"overview.resources", "overview.traffic", "network.interfaces"} else 5 if value["provider"] in {"overview.traffic", "overview.io", "overview.resources", "network.interfaces", "overview.internet"} else 30
    if type(refresh) is not int or not minimum <= refresh <= 3600:
        raise ValueError(f"Interval de refresc: enter entre {minimum} i 3600 segons")
    only = value.get("only_problems", False)
    if type(only) is not bool:
        raise ValueError("Invalid problem filter")
    result = dict(schema_version=SCHEMA_VERSION, id=value["id"],
                  title=value["title"].strip(), provider=value["provider"],
                  selection=list(dict.fromkeys(selection)),
                  refresh_seconds=refresh, only_problems=only)
    if value["provider"] == "overview.ssl":
        allowed = {"expired", "expiring", "missing", "unknown", "valid"}
        filters = value.get("ssl_filters", sorted(allowed))
        days = value.get("ssl_days", 30)
        if not isinstance(filters, list) or any(not isinstance(f, str) or f not in allowed for f in filters):
            raise ValueError("Invalid SSL filters")
        if type(days) is not int or not 1 <= days <= 3650:
            raise ValueError("Invalid SSL expiry threshold")
        result.update(ssl_filters=list(dict.fromkeys(filters)), ssl_days=days)
    for key in ("warning", "critical"):
        if key in value:
            number = value[key]
            if type(number) not in (int, float) or not 0 <= number <= 100:
                raise ValueError("Invalid threshold")
            result[key] = number
    if result.get("warning", 0) > result.get("critical", 100):
        raise ValueError("Thresholds out of order")
    for key in ("html", "css", "js"):
        if key in value:
            if not isinstance(value[key], str) or len(value[key].encode("utf-8")) > 20000:
                raise ValueError("Invalid widget source: " + key)
            result[key] = value[key]
    return result


def import_widget(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 65536:
        raise ValueError("Invalid widget document size")
    return validate_widget(json.loads(raw))


def export_widget(value):
    return json.dumps(validate_widget(value), ensure_ascii=False, indent=2, allow_nan=False)


OFFICIAL_WIDGETS = json.loads("{\"apps.status\":{\"html\":\"<main></main>\",\"css\":\"main{display:grid;gap:5px;padding:2px}article{background:#1b2b40;border-radius:8px;padding:9px}small{display:block;color:#aabbd0}.good{color:#65d6a0}.warn{color:#f4c56a}.bad{color:#f87171}button{background:#243348;color:inherit;border:0;border-radius:6px;padding:5px;cursor:pointer}\",\"js\":\"function renderRows(rows){const root=document.querySelector('main');root.replaceChildren();const selected=pcc.settings().selection||[];if(!selected.length){root.textContent='Selecciona fins a 3 aplicacions a Configurar.';return;}for(const id of selected.slice(0,3)){const r=rows.find(x=>x.id===id||x.label===id)||{label:id,value:'Desconegut'};const el=document.createElement('button');const name=document.createElement('strong');name.textContent=r.label;const status=document.createElement('small');status.textContent='● '+r.value;status.className=r.value==='En execució'?'good':r.value==='Aturada'||r.value==='No saludable'?'bad':'warn';el.append(name,status);el.onclick=()=>pcc.navigate(r.id||id);root.append(el)}}pcc.data().then(renderRows);pcc.subscribe(renderRows);\"},\"disks.temperature\":{\"html\":\"<main></main>\",\"css\":\"main{display:grid;gap:8px;padding:4px}article{background:#1b2b40;border-radius:8px;padding:9px}small{display:block;color:#aabbd0}.good{color:#65d6a0}.warn{color:#f4c56a}.bad{color:#f87171}button{background:#243348;color:inherit;border:0;border-radius:6px;padding:8px;cursor:pointer}main{grid-template-columns:repeat(auto-fit,minmax(115px,1fr))}strong{font-size:11px;overflow-wrap:anywhere}.disk{margin:8px auto;width:65px;height:80px;border:2px solid #63758a;border-radius:7px;background:radial-gradient(circle at 50% 35%,#52667e 0 8%,#26364a 9% 29%,#8192a5 30% 32%,#142031 33%);display:flex;align-items:end;justify-content:center;padding-bottom:5px;box-sizing:border-box}progress{width:100%;height:6px;accent-color:#60a5fa}.disk.nvme{width:80px;height:40px;margin:28px auto 28px;background:linear-gradient(90deg,#263d46 10%,#142031 10% 18%,#38525b 18% 38%,#142031 38% 44%,#38525b 44% 64%,#142031 64% 90%,#a28b55 90%);border-radius:4px}main{grid-template-columns:repeat(auto-fit,minmax(min(100%,100px),1fr))}article{min-width:0;padding:7px}\",\"js\":\"function renderRows(rows){const root=document.querySelector('main');root.replaceChildren();for(const r of rows){const el=document.createElement('article');const name=document.createElement('strong');name.textContent=r.label;const disk=document.createElement('div');disk.className='disk'+(/nvme/i.test(r.name||'')?' nvme':'');const temp=document.createElement('b');temp.textContent=r.temperature==null?'— °C':r.temperature+' °C';temp.className=r.temperature==null?'warn':r.temperature>=(pcc.settings().critical??55)?'bad':r.temperature>=(pcc.settings().warning??45)?'warn':'good';disk.append(temp);const usage=document.createElement('small');if(r.kind==='pool'){const meta=document.createElement('small');meta.textContent=r.raid+' · '+r.member_count+' discos · '+r.health;meta.className=r.status==='Crític'?'bad':r.status==='Avís'||r.status==='Desconegut'?'warn':'good';el.append(name,meta);temp.title='Temperatura màxima dels membres';}usage.textContent=r.usage_percent==null?(r.pool?'Ús compartit · '+r.pool:'Ocupació no disponible'):r.usage_percent+'% ocupat'+(r.kind==='pool'?' · RAW':'');if(r.kind!=='pool')el.append(name);el.append(disk,usage);if(r.usage_percent!=null){const bar=document.createElement('progress');bar.max=100;bar.value=r.usage_percent;el.append(bar)}root.append(el)}}pcc.data().then(renderRows);pcc.subscribe(renderRows);\"}}")


for _provider in ["overview.infrastructure","overview.resources","overview.capacity","overview.ssl","overview.zfs","overview.io","overview.traffic","overview.internet","overview.deployments"]:
    OFFICIAL_WIDGETS[_provider] = {"html":"<main></main>","css":"main{display:grid;gap:6px;padding:4px}article{min-width:0}header{display:flex;justify-content:space-between;gap:8px;font-size:12px}strong{overflow-wrap:anywhere}progress{width:100%;height:5px;accent-color:#60a5fa}.good{color:#65d6a0}.warn{color:#f4c56a}.bad{color:#f87171}","js":"function render(rows){const root=document.querySelector('main');root.replaceChildren();for(const r of rows){const a=document.createElement('article'),h=document.createElement('header'),n=document.createElement('strong'),v=document.createElement('span');n.textContent=r.label;v.textContent=r.value;v.className=r.status==='OK'?'good':r.status==='Crític'?'bad':'warn';h.append(n,v);a.append(h);if(typeof r.percent==='number'){const p=document.createElement('progress');p.max=100;p.value=r.percent;a.append(p)}root.append(a)}}pcc.data().then(render);pcc.subscribe(render);"}

for _provider in ["overview.infrastructure", "overview.resources", "overview.capacity", "overview.zfs", "overview.io", "overview.traffic"]:
    OFFICIAL_WIDGETS[_provider] = {"html":"<main></main>","css":"main{display:grid;gap:6px;padding:4px}article{min-width:0}header{display:flex;justify-content:space-between;gap:8px;font-size:12px}strong{overflow-wrap:anywhere}progress{width:100%;height:5px;accent-color:#60a5fa}.good{color:#65d6a0}.warn{color:#f4c56a}.bad{color:#f87171}.unknown{color:#94a3b8}.big{font-size:25px;font-weight:700;line-height:1.1}.muted{color:#aabbd0;font-size:11px}.track{display:flex;gap:3px;height:5px}.track i{flex:1;border-radius:3px;background:currentColor}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.pair b{display:block;font-size:20px}.detail{display:flex;justify-content:space-between;gap:6px;font-size:11px}.detail span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}","js":"function render(rows){const root=document.querySelector('main');root.replaceChildren();const provider=pcc.provider;const el=(tag,value,cls,parent=root)=>{const e=document.createElement(tag);e.textContent=value;if(cls)e.className=cls;parent.append(e);return e};const tone=r=>r.status==='OK'?'good':r.status==='Crític'?'bad':r.status==='Avís'?'warn':'unknown';const valid=rows.filter(r=>!['unknown','pending','empty'].includes(r.id));if(!valid.length){el('span',rows[0]?.value||'Sense dades','muted');return}const sorted=[...valid].sort((a,b)=>({bad:0,warn:1,unknown:2,good:3}[tone(a)]-({bad:0,warn:1,unknown:2,good:3}[tone(b)])));const detail=r=>{const d=el('div','','detail');const n=el('span',r.label,'',d);n.title=r.label;el('span',r.value,tone(r),d)};if(['overview.infrastructure','overview.zfs'].includes(provider)){const ok=valid.filter(r=>r.status==='OK').length;el('div',ok+'/'+valid.length,ok===valid.length?'big good':'big warn');el('span',provider==='overview.zfs'?'Pools ONLINE':'Serveis disponibles','muted');const track=el('div','','track');sorted.forEach(r=>el('i','',tone(r),track));(provider==='overview.zfs'?sorted:sorted.filter(r=>r.status!=='OK')).forEach(detail);return}if(['overview.io','overview.traffic'].includes(provider)){const pair=el('div','','pair');const totals=[0,0];let count=0;for(const r of valid){if(Array.isArray(r.rates)&&r.rates.length===2){r.rates.forEach((v,i)=>totals[i]+=v);count++}}if(count){totals.forEach((v,i)=>{const d=el('div','','',pair);el('span',provider==='overview.io'?['Lectura','Escriptura'][i]:['↓ Recepció','↑ Enviament'][i],'muted',d);el('b',(provider==='overview.io'?v/1048576:v*8/1000000).toFixed(2),'',d);el('span',provider==='overview.io'?'MiB/s':'Mb/s','muted',d)});el('span','Suma dels elements seleccionats','muted');const points=new Map();for(const r of valid){for(const p of r.history||[]){const a=points.get(p.t)||[0,0];p.values.forEach((v,i)=>a[i]+=v);points.set(p.t,a)}}const series=[...points.entries()].sort((a,b)=>a[0]-b[0]);if(series.length>1){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 220 50');svg.style.width='100%';const max=Math.max(1,...series.flatMap(p=>p[1])),span=series.at(-1)[0]-series[0][0]||1;for(let i=0;i<2;i++){const line=document.createElementNS(ns,'polyline');line.setAttribute('points',series.map(p=>((p[0]-series[0][0])/span*220)+','+(48-p[1][i]/max*46)).join(' '));line.setAttribute('fill','none');line.setAttribute('stroke',['#71a6dc','#55c9a1'][i]);line.setAttribute('stroke-width','1.5');svg.append(line)}root.append(svg);el('small','Historial disponible · fins a 30 min','muted')}}sorted.forEach(detail);return}for(const r of sorted){const a=el('article','');const h=el('header','','',a);const n=el('strong',r.label,'',h);n.title=r.label;el('span',r.value,tone(r),h);if(typeof r.percent==='number'){const p=el('progress','','',a);p.max=100;p.value=r.percent}}}pcc.data().then(render);pcc.subscribe(render);"}

OFFICIAL_WIDGETS["overview.internet"] = {"html":"<main></main>","css":"main{display:grid;gap:8px;padding:4px}article{min-width:0;border-bottom:1px solid #334155;padding-bottom:6px}article:last-child{border:0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:5px;margin:4px 0}.pair b{display:block;font-size:20px;line-height:1.1}.muted{color:#aabbd0;font-size:10px}small{display:block}","js":"function render(rows){const root=document.querySelector('main');root.replaceChildren();const el=(tag,value,cls,parent=root)=>{const e=document.createElement(tag);e.textContent=value;if(cls)e.className=cls;parent.append(e);return e};for(const r of rows){const a=el('article','');el('strong',r.label,'',a);if(r.status!=='OK'){el('div',r.value,'muted',a);continue}const pair=el('div','','pair',a);for(const [label,key] of [['↓ Descàrrega','download_mbps'],['↑ Pujada','upload_mbps']]){const d=el('div','','',pair);el('small',label,'muted',d);el('b',Number(r[key]).toFixed(0),'',d);el('small','Mbps','muted',d)}el('div','Latència '+Number(r.ping_ms).toFixed(1)+' ms','',a);if(r.finished_at){const date=new Date(Number(r.finished_at)*1000);if(!isNaN(date.getTime()))el('small',date.toLocaleString('ca-ES'),'muted',a)}}}pcc.data().then(render);pcc.subscribe(render);"}

OFFICIAL_WIDGETS['overview.deployments'] = {"html":"<main></main>","css":"main{padding:4px}table{width:100%;border-collapse:collapse;font-size:11px;table-layout:fixed}td,th{text-align:left;padding:5px 3px;border-bottom:1px solid #334155;overflow-wrap:anywhere}th{color:#aabbd0}.good{color:#65d6a0}.warn{color:#f4c56a}.bad{color:#f87171}","js":"function render(rows){const root=document.querySelector('main');root.replaceChildren();const add=(tag,t,parent=root)=>{const e=document.createElement(tag);e.textContent=t;parent.append(e);return e};const table=add('table','');const h=add('tr','',table);for(const t of ['Projecte','QA','PROD'])add('th',t,h);for(const r of rows){const tr=add('tr','',table);add('td',r.label,tr);for(const v of [r.qa,r.prod]){const td=add('td',v||'No verificat',tr);td.className=/^(Validat|Al dia)$/.test(v)?'good':/Error|Recuperació/.test(v)?'bad':'warn'}}}pcc.data().then(render);pcc.subscribe(render);"}

OFFICIAL_WIDGETS["overview.resources"]["js"] = "const history=new Map();function render(rows){const root=document.querySelector('main');root.replaceChildren();const settings=pcc.settings();const el=(tag,t,parent=root)=>{const e=document.createElement(tag);e.textContent=t;parent.append(e);return e};const tone=r=>r.status==='OK'?'good':r.status==='Crític'?'bad':'warn';for(const r of rows){const a=el('article','');const h=el('header','',a);el('strong',r.label,h);const v=el('span',r.value,h);v.className=tone(r);if(typeof r.percent!=='number')continue;const p=el('progress','',a);p.max=100;p.value=r.percent;let points=history.get(r.id)||[];const now=Date.now();if(!points.length||now-points.at(-1)[0]>=900)points.push([now,r.percent]);points=points.filter(x=>now-x[0]<=900000).slice(-180);history.set(r.id,points);if(points.length>1&&settings.display_mode!=='summary'){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),line=document.createElementNS(ns,'polyline');svg.setAttribute('viewBox','0 0 180 32');svg.style.width='100%';line.setAttribute('points',points.map((x,i)=>i*180/(points.length-1)+','+(31-x[1]*.3)).join(' '));line.setAttribute('fill','none');line.setAttribute('stroke',r.id==='cpu'?'#71a6dc':'#55c9a1');line.setAttribute('stroke-width','1.5');svg.append(line);a.append(svg)}}}pcc.data().then(render);pcc.subscribe(render);"
OFFICIAL_WIDGETS["overview.deployments"]["js"] = "function render(rows){const root=document.querySelector('main');root.replaceChildren();const add=(tag,t,parent=root)=>{const e=document.createElement(tag);e.textContent=t;parent.append(e);return e};const table=add('table','');const h=add('tr','',table);for(const t of ['Projecte','QA','PROD'])add('th',t,h);for(const r of rows){const tr=add('tr','',table);const name=add('td',r.label,tr);name.title=r.label;for(const v of [r.qa,r.prod]){const ok=/^(Validat|Al dia)$/.test(v),bad=/Error|Recuperació/.test(v);const td=add('td',ok?'✓':bad?'×':v?'◷':'?',tr);td.title=v||'No verificat';td.setAttribute('aria-label',td.title);td.className=ok?'good':bad?'bad':'warn'}}}pcc.data().then(render);pcc.subscribe(render);"
OFFICIAL_WIDGETS["overview.deployments"]["css"] += "td:first-child{width:60%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}td:not(:first-child),th:not(:first-child){text-align:center}td:not(:first-child){font-size:16px}"
OFFICIAL_WIDGETS["overview.infrastructure"]["js"] = OFFICIAL_WIDGETS["overview.infrastructure"]["js"].replace("Serveis disponibles", "Fonts de monitorització disponibles")

OFFICIAL_WIDGETS["overview.resources"]["js"] = "const history=new Map();function render(rows){const root=document.querySelector('main');root.replaceChildren();for(const r of rows){const a=document.createElement('article');root.append(a);const h=document.createElement('header');a.append(h);const n=document.createElement('strong');n.textContent=r.label;h.append(n);const v=document.createElement('b');v.textContent=r.value;v.className=r.status==='Crític'?'bad':r.status==='Avís'?'warn':'good';h.append(v);if(typeof r.percent!=='number')continue;const now=Date.now(),points=(history.get(r.id)||[]).filter(p=>now-p[0]<900000);if(!points.length||now-points.at(-1)[0]>=900)points.push([now,r.percent]);history.set(r.id,points);const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 180 24');svg.setAttribute('preserveAspectRatio','none');svg.setAttribute('role','img');svg.setAttribute('aria-label',r.label+' · historial de mostres');const color=r.id==='cpu'?'#71a6dc':'#55c9a1';const coords=points.map((p,i)=>((points.length===1?180:i*180/(points.length-1)))+','+(23-Math.max(0,Math.min(100,p[1]))*.22));if(points.length>1){const area=document.createElementNS(ns,'polygon');area.setAttribute('points','0,24 '+coords.join(' ')+' 180,24');area.setAttribute('fill',color);area.setAttribute('opacity','.16');svg.append(area);const line=document.createElementNS(ns,'polyline');line.setAttribute('points',coords.join(' '));line.setAttribute('fill','none');line.setAttribute('stroke',color);line.setAttribute('stroke-width','1.5');svg.append(line)}else{const dot=document.createElementNS(ns,'circle');dot.setAttribute('cx','178');dot.setAttribute('cy',23-r.percent*.22);dot.setAttribute('r','2');dot.setAttribute('fill',color);svg.append(dot)}a.append(svg);const bar=document.createElement('progress');bar.max=100;bar.value=r.percent;a.append(bar)}}pcc.data().then(render);pcc.subscribe(render);"
OFFICIAL_WIDGETS["overview.resources"]["css"] += "main{gap:4px;padding:2px}header b{font-size:15px}article svg{display:block;width:100%;height:18px;background:#0e1928;border-radius:3px}progress{display:block;height:3px;margin-top:2px}"
OFFICIAL_WIDGETS["overview.capacity"]["css"] += "progress{appearance:none;border:0;border-radius:4px;background:#26384d;height:7px}progress::-webkit-progress-bar{background:#26384d;border-radius:4px}progress::-webkit-progress-value{background:linear-gradient(90deg,#4d86c1,#65d6a0);border-radius:4px}header span{font-weight:600}"

# Compact charts scale to the available widget height.
OFFICIAL_WIDGETS["overview.resources"]["js"] = "const history=new Map();function render(rows){const root=document.querySelector('main');root.replaceChildren();const ns='http://www.w3.org/2000/svg';const el=(tag,txt,parent)=>{const e=document.createElement(tag);e.textContent=txt;parent.append(e);return e};for(const r of rows){const a=el('article','',root),h=el('header','',a);el('strong',r.label,h);const v=el('b',r.value,h);v.className=r.status==='Crític'?'bad':r.status==='Avís'?'warn':'good';if(typeof r.percent!=='number')continue;const now=Date.now(),points=(history.get(r.id)||[]).filter(p=>now-p[0]<900000);if(!points.length||now-points.at(-1)[0]>=900)points.push([now,r.percent]);history.set(r.id,points);const svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 180 38');svg.setAttribute('preserveAspectRatio','none');svg.setAttribute('aria-label',r.label+' historial real');const color=r.id==='cpu'?'#71a6dc':'#55c9a1';const shape=(tag,attrs)=>{const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);svg.append(e)};for(const y of [1,19,37])shape('line',{x1:0,x2:180,y1:y,y2:y,stroke:'#40536a','stroke-opacity':'.45'});const coords=points.map((p,i)=>[points.length===1?177:i*177/(points.length-1),37-Math.max(0,Math.min(100,p[1]))*.36]);if(coords.length>1){shape('polygon',{points:'0,38 '+coords.map(p=>p.join(',')).join(' ')+' 177,38',fill:color,opacity:'.22'});shape('polyline',{points:coords.map(p=>p.join(',')).join(' '),fill:'none',stroke:color,'stroke-width':2,'vector-effect':'non-scaling-stroke'})}const last=coords.at(-1);shape('circle',{cx:last[0],cy:last[1],r:2.5,fill:color});a.append(svg)}}pcc.data().then(render);pcc.subscribe(render);"
OFFICIAL_WIDGETS["overview.resources"]["css"] += "html,body{height:100%}main{height:100%;display:grid;grid-auto-rows:minmax(0,1fr);gap:5px;padding:2px}article{display:flex;flex-direction:column;min-height:0}header{flex:none;align-items:center}header b{font-size:16px}article svg{flex:1;min-height:12px;height:100%;max-height:65px;background:#0e1928;border-radius:4px}"

for _rate_provider in ("overview.io", "overview.traffic"):
    OFFICIAL_WIDGETS[_rate_provider]["js"] = "function render(rows){const root=document.querySelector('main');root.replaceChildren();const io=pcc.provider==='overview.io',unit=io?'MiB/s':'Mb/s',scale=io?1/1048576:8/1000000,colors=['#71a6dc','#55c9a1'];const el=(tag,t,parent=root)=>{const e=document.createElement(tag);e.textContent=t;parent.append(e);return e};const valid=rows.filter(r=>Array.isArray(r.rates)&&r.rates.length===2);if(!valid.length){el('span','Sense dades');return}const totals=[0,0],history=new Map();for(const r of valid){r.rates.forEach((v,i)=>totals[i]+=v);for(const p of r.history||[]){const a=history.get(p.t)||[0,0];p.values.forEach((v,i)=>a[i]+=v);history.set(p.t,a)}}const series=[...history.entries()].sort((a,b)=>a[0]-b[0]);const max=Math.max(1,...series.flatMap(p=>p[1]),...totals);const pair=el('section','');pair.className='pair';for(let i=0;i<2;i++){const a=el('article','',pair);a.style.color=colors[i];el('small',(io?['Lectura','Escriptura']:['↓ Recepció','↑ Enviament'])[i],a);el('b',(totals[i]*scale).toFixed(2),a);el('small',unit,a)}const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 220 65');svg.setAttribute('preserveAspectRatio','none');const shape=(tag,attrs)=>{const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);svg.append(e)};for(const y of [2,32,62])shape('line',{x1:0,x2:220,y1:y,y2:y,stroke:'#40536a','stroke-opacity':'.5'});for(let i=0;i<2;i++){const coords=series.map(p=>[(p[0]-series[0][0])/(series.at(-1)[0]-series[0][0]||1)*216,62-p[1][i]/max*60]);if(coords.length>1){shape('polygon',{points:'0,65 '+coords.map(p=>p.join(',')).join(' ')+' 216,65',fill:colors[i],opacity:'.13'});shape('polyline',{points:coords.map(p=>p.join(',')).join(' '),fill:'none',stroke:colors[i],'stroke-width':2,'vector-effect':'non-scaling-stroke'})}shape('circle',{cx:216,cy:62-totals[i]/max*60,r:2.5,fill:colors[i]})}root.append(svg);for(const r of valid){const d=el('div','');d.className='detail';el('span',r.label,d);el('span',r.rates.map(v=>(v*scale).toFixed(2)).join(' / '),d)}}pcc.data().then(render);pcc.subscribe(render);"
    OFFICIAL_WIDGETS[_rate_provider]["css"] += "main{gap:5px}.pair b{font-size:20px;display:block}.pair small{display:block;font-size:10px}main>svg{width:100%;height:clamp(24px,22vh,90px);background:#0e1928;border-radius:4px}.detail{font-size:10px}"


# Localize at presentation boundaries only. Raw provider values remain unchanged
# for filtering, health classification, navigation and persisted selections.
_WIDGET_VISIBLE_LITERALS = (
    "Selecciona fins a 3 aplicacions a Configurar.", "Temperatura màxima dels membres",
    "Ocupació no disponible", "Sense dades", "Pools ONLINE",
    "Fonts de monitorització disponibles", "Serveis disponibles",
    "Lectura", "Escriptura", "↓ Recepció", "↑ Enviament",
    "Suma dels elements seleccionats", "Historial disponible · fins a 30 min",
    "↓ Descàrrega", "↑ Pujada", "Projecte",
)

def localize_widget_script(script):
    """Adapt official scripts (including legacy persisted versions) for the SDK."""
    for label in _WIDGET_VISIBLE_LITERALS:
        script = script.replace(repr(label), "pcc.t(" + repr(label) + ")")
    replacements = (
        ("'Latència '+Number(r.ping_ms).toFixed(1)+' ms'",
         "pcc.t('Latència {value} ms',{value:Number(r.ping_ms).toFixed(1)})"),
        ("date.toLocaleString('ca-ES')", "date.toLocaleString(pcc.locale)"),
        ("status.textContent='● '+r.value", "status.textContent='● '+pcc.t(r.value)"),
        ("td.title=v||'No verificat'", "td.title=pcc.t(v||'No verificat')"),
        ("add('td',v||'No verificat',tr)", "add('td',pcc.t(v||'No verificat'),tr)"),
        ("v.textContent=r.value", "v.textContent=pcc.display(r.value)"),
        ("el('span',r.value,", "el('span',pcc.display(r.value),"),
        ("el('div',r.value,", "el('div',pcc.display(r.value),"),
        ("el('b',r.value,", "el('b',pcc.display(r.value),"),
        ("rows[0]?.value||pcc.t('Sense dades')", "pcc.t(rows[0]?.value||'Sense dades')"),
        ("r.label+' historial real'", "r.label+' '+pcc.t('historial real')"),
        ("r.member_count+' discos · '+r.health", "pcc.t('{count} discos',{count:r.member_count})+' · '+r.health"),
        ("'Ús compartit · '+r.pool", "pcc.t('Ús compartit')+' · '+r.pool"),
        ("r.usage_percent+'% ocupat'", "pcc.t('{percent}% ocupat',{percent:r.usage_percent})"),
    )
    for original, localized in replacements:
        script = script.replace(original, localized)
    return script




def widget_catalog():
    result = []
    for key, (_, label) in PROVIDERS.items():
        definition = validate_widget(dict(schema_version=SCHEMA_VERSION, id=key,
                                          provider=key, title=label, **OFFICIAL_WIDGETS.get(key, {})))
        if "js" in definition:
            definition["js"] = localize_widget_script(definition["js"])
        result.append(definition)
    return result


def app_runtime_status(item):
    components = item.get("components") or []
    if not components:
        return "Desconegut"
    states = [str(c.get("state") or "").lower() for c in components]
    if any(c.get("health") == "unhealthy" for c in components):
        return "No saludable"
    if all(s == "running" for s in states):
        return "En execució"
    if any(s == "running" for s in states):
        return "Parcial"
    if all(s in {"exited", "stopped", "dead", "created"} for s in states):
        return "Aturada"
    return "Desconegut"


def parse_truenas_memory(raw):
    mem = {}
    arc = None
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in {"MemTotal:", "MemFree:", "MemAvailable:", "SwapTotal:", "SwapFree:"}:
            mem[parts[0][:-1]] = int(parts[1]) * 1024
        if len(parts) == 3 and parts[0] == "size":
            arc = int(parts[2])
    total, free, available = (mem[k] for k in ("MemTotal", "MemFree", "MemAvailable"))
    if not total or arc is None or not 0 <= free <= total or not 0 <= available <= total or not 0 <= arc <= total - free:
        raise ValueError("Invalid memory metrics")
    return {"total": total, "free": free, "available": available, "arc": arc,
            "services_estimate": total - free - arc,
            "swap_used": max(0, mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)),
            "pressure_percent": 100 * (total - available) / total}

def runtime_widget_rows(widget, inventory, feature):
    provider = widget["provider"]
    if provider not in {"apps.status", "containers.pressure"}:
        return [{"id": "pending", "label": "Proveïdor", "value": "Pendent d’integració"}]
    if not feature.get("available") or feature.get("enabled") is False:
        return [{"id": "unknown", "label": "Dades", "value": "No disponibles"}]
    selection = set(widget.get("selection", []))
    rows = []
    if provider == "apps.status":
        for item in inventory.get("apps") or []:
            name = str(item.get("name") or "")
            key = f'{item.get("ct")}/{name}'
            if selection and not selection.intersection({key, name}):
                continue
            status = app_runtime_status(item)
            if widget.get("only_problems") and status == "En execució":
                continue
            rows.append({"id": key, "label": name, "value": status, "ct": item.get("ct"), "name": name, "status": status})
    else:
        for item in inventory.get("resources") or []:
            key = str(item.get("vmid") or "")
            name = str(item.get("name") or key)
            if selection and not selection.intersection({key, name}):
                continue
            if item.get("status") != "running":
                continue
            values = []
            if item.get("cpu") is not None:
                values.append(("CPU", float(item["cpu"]) * 100))
            for label, used, total in (("RAM", "mem", "maxmem"), ("Disc", "disk", "maxdisk")):
                if item.get(total) and item.get(used) is not None:
                    values.append((label, 100 * item[used] / item[total]))
            memory = inventory.get("truenas_memory") if name.lower() == "truenas" and item.get("type") == "qemu" else None
            if memory:
                values = [(label, 100 * memory["services_estimate"] / memory["total"] if label == "RAM" else v) for label, v in values]
            if item.get("type") == "qemu" and item.get("disk") == 0:
                values = [(label, v) for label, v in values if label != "Disc"]
            peak = max((v for _, v in values), default=None)
            if memory and memory["free"] / memory["total"] < 0.02 and memory["available"] / memory["total"] < 0.05:
                peak = max(peak or 0, 80)
            if memory and memory["swap_used"] > 0 and memory["available"] / memory["total"] < 0.05:
                peak = max(peak or 0, 95)
            warning = widget.get("warning", 80)
            critical = widget.get("critical", 95)
            status = "Desconegut" if peak is None else "Crític" if peak >= critical else "Avís" if peak >= warning else "OK"
            if widget.get("only_problems") and status == "OK":
                continue
            detail = " · ".join(f"{label} {v:.0f}%" for label, v in values)
            summary = " · ".join(f"{label} {v:.0f}%" for label, v in values if v >= warning)
            if memory:
                detail += " · ARC %.1f GiB · Lliure %.1f GiB · Serveis aprox. %.1f GiB" % tuple(memory[k] / 1024**3 for k in ("arc", "free", "services_estimate"))
            rows.append({"summary": summary or status, "guest_memory": memory, "id": key, "label": f"{key} · {name}", "value": f"{status} · {detail}" if detail else status, "name": name, "status": status, "cpu_percent": dict(values).get("CPU"), "memory_percent": dict(values).get("RAM"), "disk_percent": dict(values).get("Disc")})
    return rows or [{"id": "empty", "label": "Selecció", "value": "Sense coincidències"}]


def disk_widget_rows(widget, storage):
    temperature = widget["provider"] == "disks.temperature"
    selection = set(widget.get("selection", []))
    rows = []
    seen = set()
    disks = []
    for pool in storage.get("truenas_pools", []):
        members = pool.get("members", [])
        if not temperature or not pool.get("name"):
            disks.extend(("TrueNAS", d) for d in members)
            continue
        keys = {str(d.get("serial") or f"TrueNAS/{d.get('name') or d.get('devpath') or d.get('model') or '?'}") for d in members}
        seen.update(keys)
        name = pool["name"]
        key = "TrueNAS/pool/" + name
        aliases = keys | {key, name} | {str(d.get("name")) for d in members}
        if selection and not selection.intersection(aliases):
            continue
        temps = []
        for d in members:
            try:
                temp = float(d.get("temperature"))
                if -20 <= temp <= 150:
                    temps.append(temp)
            except (TypeError, ValueError):
                pass
        temp = max(temps) if temps else None
        health = str(pool.get("health") or "UNKNOWN").upper()
        status = "Crític" if health in {"FAULTED", "OFFLINE", "UNAVAIL", "FAILED"} or (temp is not None and temp >= widget.get("critical", 55)) else "Avís" if health == "DEGRADED" or (temp is not None and temp >= widget.get("warning", 45)) or any(d.get("health") and str(d["health"]).upper() not in {"ONLINE", "PASSED", "OK"} or any(d.get(k) for k in ("read_errors", "write_errors", "checksum_errors")) for d in members) else "Desconegut" if temp is None or health not in {"ONLINE", "PASSED", "OK"} else "OK"
        if widget.get("only_problems") and status == "OK":
            continue
        rows.append(dict(id=key, label=name, name=name, source="TrueNAS", pool=name,
                         kind="pool", member_count=len(members), raid=pool.get("raid") or "ZFS",
                         temperature=temp, temperature_average=round(sum(temps)/len(temps), 1) if temps else None,
                         usage_percent=pool.get("usage"), usage_bytes=pool.get("alloc"), usage_total=pool.get("size"),
                         health=health, status=status, value=status + (f" · {temp:g} °C" if temp is not None else "")))
    disks += [("Proxmox", d) for d in storage.get("disks", [])]
    for source, disk in disks:
        name = str(disk.get("name") or disk.get("devpath") or disk.get("model") or "?")
        legacy_key = str(disk.get("serial") or f"{source}/{name}")
        node = disk.get("node") if source == "Proxmox" else None
        key = f"Proxmox/{node}/{disk.get('devpath') or name}" if node else legacy_key
        if key in seen:
            continue
        seen.add(key)
        if selection and not selection.intersection({key, legacy_key, name, f"{source}/{name}"}):
            continue
        if temperature:
            try:
                temp = float(disk.get("temperature"))
                if not -20 <= temp <= 150:
                    raise ValueError()
                status = "Crític" if temp >= widget.get("critical", 55) else "Avís" if temp >= widget.get("warning", 45) else "OK"
                value = f"{status} · {temp:g} °C"
            except (TypeError, ValueError):
                status = value = "Desconegut"
        else:
            health = str(disk.get("health") or "").upper()
            errors = sum(int(disk.get(k) or 0) for k in ("read_errors", "write_errors", "checksum_errors"))
            status = "Crític" if health in {"FAILED", "FAULTED", "OFFLINE", "UNAVAIL"} else "Avís" if errors else "OK" if health in {"PASSED", "ONLINE", "OK"} else "Desconegut" if health in {"", "UNKNOWN", "N/A"} else "Avís"
            value = f"{status} · {health or 'Sense dades'}" + (f" · {errors} errors" if errors else "")
        if widget.get("only_problems") and status == "OK":
            continue
        rows.append({"id": key, "label": f"{source} · {node} · {name}" if node else f"{source} · {name}", "value": value,
                     "name": name, "node": node, "source": source, "temperature": temp if temperature and status != "Desconegut" else None,
                     "usage_percent": disk.get("usage_pct"), "pool": next((p.get("name") for p in storage.get("truenas_pools", []) if disk in p.get("members", [])), None),
                     "health": disk.get("health")})
    failed_nodes = [node for node, errors in storage.get("node_errors", {}).items() if errors.get("disk_error")]
    for node in failed_nodes:
        rows.append({"id": f"Proxmox/{node}/error", "label": f"Proxmox · {node}", "value": "Desconegut · Font no disponible"})
    for source, field in (("Proxmox", "disk_error"), ("TrueNAS", "truenas_error")):
        if storage.get(field) and not (source == "Proxmox" and failed_nodes):
            rows.append({"id": source + "-error", "label": source, "value": "Desconegut · Font no disponible"})
    return rows or [{"id": "empty", "label": "Discos", "value": "Sense coincidències"}]


def module_widget_rows(widget, data):
    provider = widget["provider"]
    if data.get("ok") is False or data.get("available") is False:
        return [{"id": "unknown", "label": "Dades", "value": "No disponibles", "status": "Desconegut"}]
    rows = []
    def add(key, label, status, **fields):
        rows.append(dict(id=str(key), label=str(label), value=status, status=status, **fields))
    if provider == "backups.coverage":
        from app.backups import scheduled_rows
        from datetime import datetime
        rows = scheduled_rows(data, datetime.now().astimezone())
    elif provider == "projects.pending":
        for item in data.get("projects", []):
            # Unified project actions are resolved by the same client model as Projects.
            pass
    elif provider == "network.interfaces":
        for item in data.get("interfaces", []):
            name = item.get("name") or "?"
            state = item.get("operstate") or item.get("state") or item.get("status") or "Desconegut"
            add(name, name, str(state))
    elif provider == "proxy.domains":
        for item in data.get("hosts", []):
            domains = item.get("domains") or []
            if not item.get("enabled"):
                continue
            for domain in domains:
                check = data.get("checks", {}).get(domain)
                if not check:
                    add(domain, domain, "Desconegut")
                elif check.get("health") == "Crític" or (not check.get("health") and (not check.get("reachable") or (check.get("status") or 0) >= 500 or check.get("status") == 404)):
                    add(domain, domain, "Crític", summary="HTTP "+str(check.get("status") or "sense resposta"))

    elif provider.startswith("overview."):
        def metric(key, label, value, percent=None, status="OK"):
            rows.append(dict(id=str(key), label=str(label), value=str(value),
                             status=status, percent=percent))
        def rate(value):
            return f"{value / 1024**2:.2f} MiB/s"
        if provider == "overview.infrastructure":
            for key, item in data.get("features", {}).items():
                if item.get("enabled") is False:
                    continue
                status = "OK" if item.get("available") else "Desconegut"
                metric(key, key, status, status=status)
        elif provider == "overview.resources":
            for key, label, fraction in (
                ("cpu", "CPU", data.get("cpu")),
                ("memory", "RAM", data.get("memory", {}).get("used", 0) / data["memory"]["total"] if data.get("memory", {}).get("total") else None),
            ):
                if fraction is not None:
                    p = round(100 * fraction, 1)
                    metric(key, label, f"{p:g}%", p, "Crític" if p >= widget.get("critical", 95) else "Avís" if p >= widget.get("warning", 80) else "OK")
        elif provider in {"overview.capacity", "overview.zfs"}:
            for source, pools in (("Proxmox", data.get("pools", [])), ("TrueNAS", data.get("truenas_pools", []))):
                for pool in pools:
                    name = pool.get("name", "?")
                    node = pool.get("node") if source == "Proxmox" else None
                    key = f"{source}/{node}/{name}" if node else f"{source}/{name}"
                    label = f"{node} · {name}" if node else name
                    health = str(pool.get("health") or "UNKNOWN").upper()
                    status = "OK" if health == "ONLINE" else "Avís" if health == "DEGRADED" else "Desconegut" if health == "UNKNOWN" else "Crític"
                    p = pool.get("usage")
                    if provider == "overview.capacity":
                        if p is None:
                            continue
                        status = "Crític" if p >= widget.get("critical", 95) else "Avís" if p >= widget.get("warning", 80) else status
                        metric(key, label, f"{p:g}%", p, status)
                    else:
                        metric(key, label, health, status=status)
                    rows[-1]["selection_aliases"] = [source+"/"+name, name]
            for node, errors in data.get("node_errors", {}).items():
                if errors.get("pool_error"):
                    metric(f"Proxmox/{node}/error", node, "No disponibles", status="Desconegut")
        elif provider == "overview.ssl":
            for item in data.get("hosts", []):
                if item.get("enabled"):
                    for domain in item.get("domains", []):
                        configured = bool(item.get("certificate_id"))
                        from datetime import datetime, timezone
                        expires = item.get("certificate_expires_on")
                        days = None
                        if configured and expires:
                            try:
                                date = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
                                if date.tzinfo is None:
                                    date = date.replace(tzinfo=timezone.utc)
                                days = (date - datetime.now(timezone.utc)).total_seconds() / 86400
                            except (ValueError, TypeError):
                                pass
                        if days is None:
                            metric(domain, domain, "Caducitat no verificada" if configured else "Sense certificat", status="Desconegut" if configured else "Avís")
                        else:
                            metric(domain, domain, "Caducat" if days <= 0 else f"{__import__('math').ceil(days)} dies", status="Crític" if days <= 0 else "Avís" if days < widget.get("ssl_days", 30) else "OK")
                            rows[-1]["expires_at"] = expires
                        rows[-1]["ssl_days_remaining"] = days
                        rows[-1]["ssl_category"] = ("unknown" if configured else "missing") if days is None else "expired" if days <= 0 else "expiring" if days < widget.get("ssl_days", 30) else "valid"
            rows.sort(key=lambda r: ({"expired":0,"missing":1,"unknown":2,"expiring":3,"valid":4}[r["ssl_category"]], r["ssl_days_remaining"] if r["ssl_days_remaining"] is not None else 0, r["label"]))
        elif provider in {"overview.io", "overview.traffic"}:
            for item in data.get("rates", []):
                metric(item["id"], item["label"], " · ".join(rate(v) for v in item["values"]))
                rows[-1]["rates"] = item["values"]
                rows[-1]["history"] = item.get("history", [])
        elif provider == "overview.internet":
            for name, item in data.get("tests", {}).items():
                if isinstance(item, dict):
                    complete = all(isinstance(item.get(k), (int, float)) for k in ("download_mbps", "upload_mbps", "ping_ms"))
                    metric(name, name, "Últim test" if complete else "Sense resultat complet", status="OK" if complete else "Desconegut")
                    rows[-1].update({k: item.get(k) for k in ("download_mbps", "upload_mbps", "ping_ms", "jitter_ms", "finished_at", "isp")})
        elif provider == "overview.deployments":
            for item in data.get("projects", []):
                name = item.get("name") or item.get("id")
                if name:
                    metric(name, name, str(item.get("state") or item.get("status") or "Desconegut"), status="Desconegut")
        if not rows:
            metric("unknown", "Dades", "No disponibles", status="Desconegut")
    selection = set(widget.get("selection", []))
    if selection:
        rows = [r for r in rows if r["id"] in selection or r["label"] in selection or selection.intersection(r.get("selection_aliases", []))]
    if widget.get("only_problems"):
        normal = {"OK", "Programat", "Exclòs", "Sense accions disponibles", "UP", "up", "Habilitat"}
        rows = [r for r in rows if r["status"] not in normal]
    if provider == "overview.ssl":
        filters = widget.get("ssl_filters", ["expired", "expiring", "missing", "unknown", "valid"])
        rows = [r for r in rows if r.get("id") == "unknown" or r.get("ssl_category") in filters]
    return rows


def attention_rows(sources):
    rows = []
    for provider, items in sources.items():
        for item in items:
            status = item.get("status")
            if item.get("id") in {"pending", "empty"}:
                continue
            if item.get("id") == "unknown":
                severity = "Desconegut"
            elif status in {"Crític", "Aturada", "No saludable"}:
                severity = "Crític"
            elif status in {"Avís", "Parcial", "Desconegut"}:
                severity = "Avís"
            elif provider == "projects.pending" and item.get("actions"):
                severity = "Avís"
            else:
                continue
            rows.append(dict(id=provider+"/"+str(item["id"]), label=item["label"],
                             status=severity, source=provider, summary=item.get("summary") or item["value"],
                             value=severity+" · "+item["value"]))
    return sorted(rows, key=lambda row: ({"Crític":0,"Avís":1,"Desconegut":2}[row["status"]], row["source"], row["label"]))
