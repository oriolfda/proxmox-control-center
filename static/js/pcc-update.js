(()=>{
  const t=(key,values={})=>window.PCCI18n.t(key).replace(/\{(\w+)\}/g,(match,name)=>Object.hasOwn(values,name)?String(values[name]):match);
  let updateStatus=null;
  const originalRenderSettings=window.renderSettings;
  if(typeof originalRenderSettings!=="function")return;

  async function loadUpdateStatus(check=true){
    const response=await fetch(`/api/pcc-update/status?check=${check?"true":"false"}`,{cache:"no-store"});
    updateStatus=await response.json();
    return updateStatus;
  }
  function updatePanelHtml(status){
    const cfg=status?.config||{}; const latest=status?.latest?.version||"—"; const current=status?.current||"—";
    const state=status?.check_error?t("No s'ha pogut comprovar: {error}",{error:status.check_error}):(status?.update_available?t("Nova versió disponible: {version}",{version:latest}):t("PCC està actualitzat ({version})",{version:current}));
    return `<h2>${esc(t("Actualització de PCC"))}</h2>
      <p class="overview-muted">${esc(t("PCC comprova releases publicades. La instal·lació és manual i conserva configuració i dades."))}</p>
      <div class="settings-list">
        <div class="settings-row"><div><strong>${esc(t("Versió instal·lada"))}</strong><span>${esc(current)}</span></div><div>${status?.update_available?`<span class="badge warning">${esc(t("Actualitzar"))}</span>`:`<span class="badge">${esc(t("Actualitzat"))}</span>`}</div></div>
        <div class="settings-row"><div><strong>${esc(t("Release disponible"))}</strong><span>${esc(latest)}</span></div><button class="mini-btn" id="pccUpdateCheck">${esc(t("Comprovar"))}</button></div>
        <div class="settings-row"><div><strong>${esc(t("Repositori"))}</strong><span>${esc(cfg.repository||"")}</span></div></div>
      </div>
      <div class="setup-card" style="margin-top:16px">
        <div class="detail-label">${esc(t("FONT D'ACTUALITZACIONS"))}</div>
        <label>${esc(t("Repositori"))}<input id="pccUpdateRepo" value="${esc(cfg.repository||"")}" autocomplete="off"></label>
        <label class="setup-check"><input id="pccUpdatePrivate" type="checkbox" ${cfg.private?"checked":""}> ${esc(t("Repositori privat"))}</label>
        <label>${esc(t("Token"))} ${cfg.token_configured?`<span class="overview-muted">${esc(t("(configurat; deixa buit per conservar-lo)"))}</span>`:''}<input id="pccUpdateToken" type="password" placeholder="${cfg.token_configured?'••••••••':esc(t("Token Forgejo"))}" autocomplete="new-password"></label>
        <label class="setup-check"><input id="pccUpdateAuto" type="checkbox" ${cfg.auto_check!==false?"checked":""}> ${esc(t("Comprovar actualitzacions automàticament"))}</label>
        <div class="modal-actions"><button class="mini-btn" id="pccUpdateSave">${esc(t("Desar"))}</button>${status?.update_available?`<button class="action-btn" id="pccUpdatePlan">${esc(t("Actualitzar"))}</button>`:''}</div>
        <div id="pccUpdateMessage" class="overview-muted" style="margin-top:10px">${esc(state)}</div>
      </div>`;
  }
  async function renderUpdatePanel(){
    const panel=document.querySelector(".settings-panel"); if(!panel)return;
    panel.innerHTML=`<p class="overview-muted">${esc(t("Comprovant actualitzacions…"))}</p>`;
    try{panel.innerHTML=updatePanelHtml(await loadUpdateStatus(true));}catch(error){panel.innerHTML=`<p class="overview-muted">${esc(t(error.message||String(error)))}</p>`;return;}
    document.getElementById("pccUpdateCheck")?.addEventListener("click",renderUpdatePanel);
    document.getElementById("pccUpdateSave")?.addEventListener("click",async()=>{
      const body={repository:document.getElementById("pccUpdateRepo").value.trim(),private:document.getElementById("pccUpdatePrivate").checked,auto_check:document.getElementById("pccUpdateAuto").checked};
      const token=document.getElementById("pccUpdateToken").value.trim(); if(token)body.token=token;
      const response=await fetch("/api/pcc-update/config",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}); const result=await response.json();
      if(!result.ok){document.getElementById("pccUpdateMessage").textContent=t(result.error||"No s'ha pogut desar.");return;} await renderUpdatePanel();
    });
    document.getElementById("pccUpdatePlan")?.addEventListener("click",async()=>{
      const response=await fetch("/api/pcc-update/plan",{method:"POST"}); const result=await response.json(); if(!result.ok){document.getElementById("pccUpdateMessage").textContent=t(result.error||"No s'ha pogut comprovar: {error}",{error:"—"});return;}
      const plan=result.plan; const text=`${plan.current} → ${plan.target}\n\n${plan.steps.map((x,i)=>`${i+1}. ${t(x)}`).join("\n")}\n\n${t("No es tocaran: {items}.",{items:plan.preserves.map(x=>t(x)).join(", ")})}`;
      showConfirmModal(t("Actualitzar Proxmox Control Center"),text,async()=>{ await executePccUpdate(plan.target); });
    });
  }
  async function executePccUpdate(target){
    const message=document.getElementById("pccUpdateMessage"); if(message)message.textContent=t("Actualitzant a {version}… PCC es reiniciarà.",{version:target});
    try{ await fetch("/api/pcc-update/execute",{method:"POST"}); }catch(_error){}
    const deadline=Date.now()+180000;
    while(Date.now()<deadline){ await new Promise(resolve=>setTimeout(resolve,3000)); try{const status=await loadUpdateStatus(false);if(status.current===target){await renderUpdatePanel();return;}}catch(_error){} }
    if(message)message.textContent=t("L'actualització continua o necessita revisió. Torna a comprovar l'estat.");
  }
  window.renderSettings=async function(){
    await originalRenderSettings();
    const tabs=document.querySelector(".settings-tabs"); if(!tabs)return;
    const button=document.createElement("button"); button.type="button"; button.dataset.pccUpdateTab="true"; button.textContent=t("Actualització"); tabs.appendChild(button);
    button.onclick=()=>{document.querySelectorAll(".settings-tabs button").forEach(item=>item.classList.remove("active"));button.classList.add("active");renderUpdatePanel();};
  };
})();
