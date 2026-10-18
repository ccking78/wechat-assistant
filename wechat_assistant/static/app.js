"use strict";
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="app-token"]').content;
let state, sourceId = null, sourceOrigin = null, traceReviewed = false, trialTicket = null, busy = false;
const titles = {desk:["消息工作台","先看重点，再慢慢回复。"],wechat:["微信接入","先确认能否可靠读取。"],bot:["群机器人","被 @ 时，再接上话。"],voice:["我的口吻","把说话习惯，留给自己。"],settings:["模型与用量","选一个合适的模型。"]};
const categories = {important:"重要事项",reply:"待回复",todo:"待办",deadline:"明确截止时间"};
function node(tag, text, cls) { const el = document.createElement(tag); if(text !== undefined) el.textContent=text; if(cls) el.className=cls; return el; }
function notice(text, error=false) { $("notice").textContent=text; $("notice").className=error?"error":""; $("notice").hidden=false; }
async function api(path, options={}) {
  const response = await fetch(path, {...options, headers:{"X-App-Token":token,"Content-Type":"application/json",...options.headers}});
  let body; try { body=await response.json(); } catch { throw Error("服务返回异常，请刷新页面或重新启动。"); }
  if(!response.ok) throw Error(body.error || "请求未完成，请检查输入。");
  return body;
}
function post(path, body) { return api(path,{method:"POST",body:JSON.stringify(body)}); }
function view(name) {
  $("notice").hidden=true;
  for(const id of Object.keys(titles)) $(id+"-view").hidden=id!==name;
  document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===name));
  $("page-kicker").textContent=titles[name][0]; $("page-title").textContent=titles[name][1];
}
function setBusy(value, label="处理中…") {
  busy=value;
  for(const id of ["summarize","draft","propose-voice","source-text","source-title","intent","relationship","provider","example","voice-samples"]) $(id).disabled=value;
  $("summarize").textContent=value?label:"生成摘要";
  $("draft").textContent=value?label:"生成回复草稿";
  if(!value && sourceOrigin?.kind==="tracememo" && !traceReviewed) {$("summarize").disabled=true;$("draft").disabled=true;}
}
function clearResults() {
  sourceId=null;sourceOrigin=null;traceReviewed=false;$("source-title").readOnly=false;$("source-text").readOnly=false;$("review-trace-preview").hidden=true;
  $("source-hint").textContent="粘贴文字即可开始。原文只用于你主动发起的处理。";$("source-input-label").textContent="粘贴聊天内容";
  $("summary").replaceChildren(); $("summary").hidden=true; $("summary-empty").hidden=false;
  $("draft-text").value=""; $("questions").replaceChildren(); $("save-draft").disabled=true;
  $("draft-state").textContent="本批只起草，不发送微信。";
  if(!busy){$("summarize").disabled=false;$("draft").disabled=false;}
}
function setSourceOrigin(data) {
  sourceOrigin=data.origin || null;traceReviewed=false;
  const trace=sourceOrigin?.kind==="tracememo";
  $("source-title").readOnly=trace;$("source-text").readOnly=trace;$("review-trace-preview").hidden=!trace;
  $("source-input-label").textContent=trace?"读取的聊天文字（只读）":"粘贴聊天内容";
  $("source-hint").textContent=trace?"先核对群名、发送人和文字。原文中的换行显示为 ⏎；确认后才提交给所选模型。":"粘贴文字即可开始。原文只用于你主动发起的处理。";
  $("source-scope").textContent=(trace?"小号群聊文字预览 · 最近 1 小时，最多 20 条 · ":"手动提供的文字 · ")+"到期 "+new Date(data.expires*1000).toLocaleDateString("zh-CN");
  if(trace){$("summarize").disabled=true;$("draft").disabled=true;}
}
function resetTrialSelection() {trialTicket=null;$("trial-confirm").checked=false;$("read-trial-group").disabled=true;}
function updateTrialButton() {$("read-trial-group").disabled=!trialTicket || !$("trial-confirm").checked || busy;}
function updateCount() { $("line-count").textContent=($("source-text").value?$("source-text").value.split("\n").length:0)+" 行"; }
function sourceChanged() { clearResults(); updateCount(); $("source-scope").textContent="尚未读取微信；仅处理粘贴的文字。"; }
function renderSummary(payload) {
  $("summary-empty").hidden=true; $("summary").hidden=false; $("summary").replaceChildren();
  if(!payload.items.length) $("summary").append(node("p","本次提供的文字中，没有可明确提取的事项。","muted"));
  for(const item of payload.items) {
    const article=node("article",undefined,"summary-item");
    article.append(node("span",categories[item.category],"category"),node("p",item.text));
    for(const ref of item.sources) {
      const button=node("button",`第 ${ref.line} 行：「${ref.quote}」`,"citation");
      button.addEventListener("click",()=>{
        const lines=$("source-text").value.split("\n");
        const start=lines.slice(0,ref.line-1).reduce((n,l)=>n+l.length+1,0);
        $("source-text").focus(); $("source-text").setSelectionRange(start,start+lines[ref.line-1].length);
      }); article.append(button);
    } $("summary").append(article);
  }
  $("summary").append(node("p",payload.scope,"scope"));
}
function renderDraft(payload) {
  $("draft-text").value=payload.message; $("questions").replaceChildren();
  for(const question of payload.questions || []) $("questions").append(node("li",question));
  $("save-draft").disabled=false; $("draft-state").textContent="草稿已生成，尚未发送。";
}
async function refresh(updateVoice=false) {
  state=await api("/api/state");
  const selected=$("provider").value; $("provider").replaceChildren();
  for(const p of state.providers) { const o=node("option",p.name+(p.configured?"":" · 未配置"));o.value=p.id;$("provider").append(o); }
  if(selected) $("provider").value=selected;
  else if(state.providers.some(p=>p.configured)) $("provider").value=state.providers.find(p=>p.configured).id;
  $("cow-state").textContent=state.cow_ready?"已安装 · 固定流程调用，未启用自动记忆":"未安装，请运行安装脚本";
  $("voice-badge").textContent=state.voice.rules?`我的口吻 · 规则 v${state.voice.id}`:"中性口吻 · 规则待设置";
  $("voice-version").textContent=state.voice.id?`当前版本 v${state.voice.id} · 仅保存经你确认的规则`:"还没有已确认规则";
  if(updateVoice) $("voice-rules").value=state.voice.rules;
  renderHistory(); renderSettings(); renderWeChat(); renderTraceMemo();
}
function renderTraceMemo() {
  const trace=state.tracememo;
  const labels={not_checked:"尚未检查迹忆",database_not_ready:"等待迹忆完成数据库连接",token_required:"数据库已就绪，等待 Token",token_invalid:"Token 未通过验证",connected:"迹忆连接已验证",unavailable:"迹忆服务未连接",version_mismatch:"Reader 版本需要核对",check_failed:"迹忆检查未完成"};
  $("tracememo-status").textContent=labels[trace.status] || "迹忆检查未完成";
  $("tracememo-message").textContent=trace.message;
  $("tracememo-details").textContent=(trace.version?`TraceMemo ${trace.version} · `:"")+(trace.reader_version?`Reader ${trace.reader_version} · `:"")+(trace.checked_at?new Date(trace.checked_at*1000).toLocaleString("zh-CN"):"检查仅访问本机服务状态，不读取聊天");
  $("tracememo-token").placeholder=trace.token_configured?"Token 已保存，不回显":"尚未保存 Token";
}
function renderWeChat() {
  const wx=state.wechat;
  const labels={not_checked:"尚未检查",not_running:"没有可检查的微信窗口",locked:"桌面不可访问",ambiguous:"主窗口无法唯一确认",login_required:"等待你登录微信",uia_unavailable:"当前微信无法通过控件读取",controls_detected:"发现控件，尚未验证读取",dependency_missing:"检查依赖未安装",check_failed:"检查未完成",timeout:"检查超时",unsupported_os:"需要 Windows"};
  $("wechat-status").textContent=labels[wx.status] || "检查未完成";
  $("wechat-message").textContent=wx.message;
  $("wechat-check-details").textContent=(wx.version?`微信 ${wx.version} · `:"")+(wx.checked_at?`检查于 ${new Date(wx.checked_at*1000).toLocaleString("zh-CN")} · `:"")+"仅检查兼容性；读取保持暂停";
  $("wechat-system-state").textContent=$("wechat-status").textContent+"；读取已暂停";
  $("wechat-bindings").replaceChildren();
  if(!wx.bindings.length) $("wechat-bindings").append(node("p","还没有登记测试会话。","muted"));
  for(const binding of wx.bindings) {
    const row=node("div",undefined,"binding-item");
    const info=node("div");info.append(node("span",binding.name),node("small",`${binding.kind==="contact"?"联系人":"群聊"} · 待核验`,"muted"));
    const remove=node("button","移出名单","quiet");remove.setAttribute("aria-label","移出测试名单："+binding.name);
    remove.addEventListener("click",async()=>{remove.disabled=true;try{await api("/api/wechat/bindings/"+binding.id,{method:"DELETE"});await refresh();notice("已移出测试名单；微信聊天未作任何更改。");}catch(e){notice(e.message,true);}finally{remove.disabled=false;}});
    row.append(info,remove);$("wechat-bindings").append(row);
  }
}
function renderHistory() {
  $("history").replaceChildren();
  if(!state.history.length) $("history").append(node("p","处理后的记录会显示在这里。","muted"));
  for(const entry of state.history) {
    const row=node("div",undefined,"history-item");
    const open=node("button",entry.title,"history-open"); open.title=entry.title;
    open.addEventListener("click",()=>loadHistory(entry.id));
    const remove=node("button","×","history-delete"); remove.setAttribute("aria-label","删除记录："+entry.title);
    remove.addEventListener("click",async()=>{
      if(busy)return;
      if(!confirm("删除这条原文及其摘要、草稿？"))return;
      try {await api("/api/sources/"+entry.id,{method:"DELETE"});if(sourceId===entry.id){$("source-text").value="";sourceChanged();}await refresh();notice("记录已删除，用量统计仍保留。");}catch(e){notice(e.message,true);}
    });row.append(open,remove);$("history").append(row);
  }
}
async function loadHistory(id, fromPreview=false) {
  if(busy && !fromPreview)return;
  try {
    const data=await api("/api/sources/"+id); clearResults(); view("desk");
    $("source-title").value=data.title;$("source-text").value=data.body;updateCount();sourceId=id;
    setSourceOrigin(data);
    for(const result of data.results) {
      if(result.kind==="summary")renderSummary(result.payload);
      if(["draft","edited_draft"].includes(result.kind))renderDraft(result.payload);
    }
    notice("已打开保存记录，可继续处理或修改草稿。");
  }catch(e){notice(e.message,true);}
}
function renderSettings() {
  // Preserve an in-progress key entry when background state updates.
  if(!$("provider-settings").children.length) {
    for(const p of state.providers) {
      const section=node("section",undefined,"provider-block");section.append(node("h3",p.name));
      section.append(node("p",`${p.model} · 输入 ¥${p.input_price}/百万 Token，输出 ¥${p.output_price}/百万 Token`,"provider-meta"));
      const note=node("p",p.price_note+" ","provider-meta");const link=node("a","核对官方价格");link.href=p.price_url;link.target="_blank";link.rel="noreferrer";note.append(link);section.append(note);
      const label=node("label","API Key");label.htmlFor="key-"+p.id;section.append(label);
      const row=node("div",undefined,"key-row");const input=node("input");input.id="key-"+p.id;input.type="password";input.autocomplete="off";input.maxLength=1000;input.placeholder="尚未保存密钥";
      const save=node("button","保存密钥","secondary");save.addEventListener("click",async()=>{
        if(!input.value.trim()){notice("请输入新密钥；如需删除，点击清除密钥。",true);return;}
        save.disabled=true;
        try{await post(`/api/providers/${p.id}/key`,{key:input.value});input.value="";await refresh();notice("密钥已保存到 Windows 凭据管理器。");}catch(e){notice(e.message,true);}finally{save.disabled=false;}
      });
      const clear=node("button","清除密钥","quiet");clear.addEventListener("click",async()=>{
        try{await post(`/api/providers/${p.id}/key`,{key:""});input.value="";await refresh();notice("该服务商密钥已清除。");}catch(e){notice(e.message,true);}
      });row.append(input,save,clear);section.append(row);$("provider-settings").append(section);
    }
  }
  for(const p of state.providers)$("key-"+p.id).placeholder=p.configured?"已保存，留空保持不变":"尚未保存密钥";
  const u=state.usage;$("usage-total").textContent="¥"+u.total.toFixed(4);$("budget").value=u.limit;
  $("usage-details").textContent=`${u.month} · 合计预算 ¥${u.limit.toFixed(2)}，${u.warning?"已达到预算提醒线。":"低于 80% 提醒线。"}`;
  $("budget-progress").style.width=Math.min(100,u.total/u.limit*100)+"%";
}
async function generate(kind) {
  if(busy)return;
  const samples=kind==="voice";
  const text=samples?$("voice-samples").value:$("source-text").value;
  if(!text.trim()){notice(samples?"请先粘贴本人回复样本。":"请先粘贴聊天文字。",true);return;}
  if(kind==="draft"&&!$("intent").value.trim()){notice("请先说明这次想表达什么。",true);$("intent").focus();return;}
  if(!samples && sourceOrigin?.kind==="tracememo" && !traceReviewed){notice("请先核对原文，并点击原文下方的确认按钮。",true);return;}
  const provider=$("provider").value;
  if(!state.providers.find(p=>p.id===provider)?.configured){view("settings");notice("请先保存所选服务商的 API Key，再生成内容。",true);return;}
  setBusy(true);notice("正在处理，本次内容将提交给你选择的模型服务商。");
  try {
    const result=await post("/api/generate",{kind,provider,text,title:samples?"本人口吻样本":$("source-title").value,intent:$("intent").value,relationship:$("relationship").value,...(!samples && sourceId?{source_id:sourceId,reviewed:traceReviewed}:{})});
    if(samples){$("voice-rules").value=result.payload.proposed_rules;$("proposal-note").hidden=false;notice("规则提案已生成，请审核后保存。");}
    else{sourceId=result.source_id;$("source-scope").textContent=(sourceOrigin?.kind==="tracememo"?"小号群聊文字预览":"手动提供的文字")+" · 到期 "+new Date(result.expires*1000).toLocaleDateString("zh-CN");if(kind==="summary")renderSummary(result.payload);else renderDraft(result.payload);notice(kind==="summary"?"摘要已生成，点击引用可核对原文。":"草稿已生成，可修改后复制。");}
    await refresh();
  }catch(e){notice(e.message,true);await refresh().catch(()=>{});}finally{setBusy(false);}
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));
$("open-settings").addEventListener("click",()=>view("settings"));
$("return-to-desk").addEventListener("click",()=>view("desk"));
$("review-trace-preview").addEventListener("click",()=>{
  traceReviewed=true;$("review-trace-preview").hidden=true;setBusy(false);
  notice("原文已确认。点击生成摘要或草稿时，才会提交给你选择的模型。");
});
$("trial-group-name").addEventListener("input",()=>{resetTrialSelection();$("trial-group-status").textContent="群名已变更，请重新核验。";});
$("trial-confirm").addEventListener("change",updateTrialButton);
$("lookup-trial-group").addEventListener("click",async()=>{
  const button=$("lookup-trial-group");if(busy)return;button.disabled=true;resetTrialSelection();$("trial-group-name").disabled=true;$("trial-confirm").disabled=true;
  $("trial-group-status").textContent="正在核验…";
  try{const result=await post("/api/tracememo/group",{name:$("trial-group-name").value});trialTicket=result.ticket;$("trial-group-status").textContent=`已唯一匹配「${result.name}」。5 分钟内有效；读取前请确认仍连接小号。`;updateTrialButton();}
  catch(e){$("trial-group-status").textContent="核验未完成；没有读取聊天。";notice(e.message,true);}finally{button.disabled=false;$("trial-group-name").disabled=false;$("trial-confirm").disabled=false;}
});
$("read-trial-group").addEventListener("click",async()=>{
  if(busy || !trialTicket || !$("trial-confirm").checked)return;
  const ticket=trialTicket;resetTrialSelection();setBusy(true,"读取原文…");$("lookup-trial-group").disabled=true;
  try{const result=await post("/api/tracememo/preview",{ticket,trial_confirmed:true});
    $("trial-group-status").textContent=`本次读取 ${result.count} 条；再次读取需重新核验群名。`;
    if(result.source){await loadHistory(result.source.id,true);notice(`已读取 ${result.count} 条文字（新识别 ${result.new_count} 条、曾读取 ${result.known_count} 条）。请核对原文，尚未调用模型。`);}
    else notice("最近 1 小时没有返回文字消息；未自动扩大时间范围或调用模型。");
    await refresh();
  }catch(e){notice(e.message,true);}finally{setBusy(false);$("lookup-trial-group").disabled=false;updateTrialButton();}
});
$("check-tracememo").addEventListener("click",async()=>{
  const button=$("check-tracememo");button.disabled=true;button.textContent="正在检查…";
  try{await post("/api/tracememo/check",{});await refresh();notice("迹忆状态已同步；没有读取聊天或调用模型。");}catch(e){notice(e.message,true);}finally{button.disabled=false;button.textContent="检查迹忆连接";}
});
$("save-tracememo-token").addEventListener("click",async()=>{
  const button=$("save-tracememo-token");button.disabled=true;
  try{if(!$("tracememo-token").value.trim())throw Error("请先粘贴迹忆 API Token。");await post("/api/tracememo/token",{key:$("tracememo-token").value});resetTrialSelection();$("tracememo-token").value="";await refresh();notice("Token 已保存，请点击检查迹忆连接。");}catch(e){notice(e.message,true);}finally{button.disabled=false;}
});
$("clear-tracememo-token").addEventListener("click",async()=>{
  const button=$("clear-tracememo-token");button.disabled=true;
  try{await post("/api/tracememo/token",{key:""});resetTrialSelection();$("tracememo-token").value="";await refresh();notice("工作台保存的迹忆 Token 已清除。");}catch(e){notice(e.message,true);}finally{button.disabled=false;}
});
$("check-wechat").addEventListener("click",async()=>{
  const button=$("check-wechat");button.disabled=true;button.textContent="正在检查…";
  try{await post("/api/wechat/check",{});await refresh();notice("兼容性检查完成；没有读取微信消息。");}catch(e){notice(e.message,true);}finally{button.disabled=false;button.textContent="检查兼容性";}
});
$("add-binding").addEventListener("click",async()=>{
  const button=$("add-binding");button.disabled=true;
  try{await post("/api/wechat/bindings",{name:$("binding-name").value,kind:$("binding-kind").value});$("binding-name").value="";await refresh();notice("已登记测试会话，实际会话尚未核验；读取仍暂停。");}catch(e){notice(e.message,true);}finally{button.disabled=false;}
});
$("source-text").addEventListener("input",sourceChanged);$("source-title").addEventListener("input",sourceChanged);
$("summarize").addEventListener("click",()=>generate("summary"));$("draft").addEventListener("click",()=>generate("draft"));$("propose-voice").addEventListener("click",()=>generate("voice"));
$("example").addEventListener("click",()=>{
  $("source-title").value="方案讨论 · 示例";
  $("source-text").value="小林 10:20：周五下午三点前，麻烦给我一版活动方案。\n小周 10:22：预算还没确定，先别向客户承诺报价。\n小林 10:24：你方便先确认一下需求吗？\n我 10:25：收到，我先核对需求，有不清楚的再问。";
  sourceChanged();notice("已载入虚构示例文字，尚未调用模型。");
});
$("save-voice").addEventListener("click",async()=>{try{await post("/api/voice",{rules:$("voice-rules").value});$("proposal-note").hidden=true;await refresh(true);notice("口吻规则已确认并保存。");}catch(e){notice(e.message,true);}});
$("save-budget").addEventListener("click",async()=>{try{await post("/api/budget",{amount:Number($("budget").value)});await refresh();notice("预算已更新。");}catch(e){notice(e.message,true);}});
$("draft-text").addEventListener("input",()=>{$("save-draft").disabled=!sourceId;$("draft-state").textContent="有未保存的修改。";});
$("save-draft").addEventListener("click",async()=>{if(!sourceId)return;try{await post("/api/drafts",{source_id:sourceId,text:$("draft-text").value});$("draft-state").textContent="修改已保存，尚未发送。";notice("草稿修改已保存。");}catch(e){notice(e.message,true);}});
$("copy-draft").addEventListener("click",async()=>{if(!$("draft-text").value){notice("请先生成或填写回复草稿。",true);return;}try{await navigator.clipboard.writeText($("draft-text").value);notice("草稿已复制，你可以自行粘贴到微信。");}catch{$("draft-text").focus();$("draft-text").select();notice("浏览器不允许自动复制，已选中文字，请按 Ctrl+C。");}});
$("cleanup").addEventListener("click",async()=>{try{const r=await post("/api/cleanup",{});await refresh();notice(`检查完成，已清理 ${r.deleted} 条到期原文及其派生结果。`);}catch(e){notice(e.message,true);}});
refresh(true).catch(e=>notice(e.message,true));
