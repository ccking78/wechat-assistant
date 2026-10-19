"use strict";
let botPreviewBusy = false;
let botChannelBusy = false, botSession = "";
const botReasons = {not_mentioned:"没有 @ 机器人",mention_unverified:"不能证明是真正的 @",other_group:"不在测试群范围",direct_message:"属于私聊",self_message:"属于机器人自己的消息",mention_all:"属于 @所有人"};
async function refreshBot() {
  const config = await api("/api/bot");
  $("bot-group").value = config.group_name;
  $("bot-provider").value = config.provider;
  $("bot-trigger").value = config.trigger;
  renderBotChannel(config.channel);
}
function renderBotChannel(channel) {
  botSession = channel.session;
  const labels = {disconnected:"尚未连接，自动回复不可用",starting:"正在启动免费渠道…",scan:"请使用机器人小号扫码",online:channel.enabled?"测试群回复已启用":"已登录，回复暂停中",error:"渠道连接失败，请断开后重试"};
  $("bot-channel").textContent = labels[channel.phase] || "渠道状态未知";
  $("bot-channel-detail").textContent = channel.phase === "scan" && channel.scan_status === 3 ? "已扫码，请在小号手机端确认。" : channel.phase === "online" ? (channel.ready ? "核对下面账号为小号，再核验测试群；启用后才处理新消息。" : "正在同步群信息，请稍候。") : "免费渠道需要账号支持 Web/UOS 登录。接入不收费，模型按现有月预算计费。";
  if(channel.phase === "scan" && [1,5].includes(channel.scan_status)) $("bot-channel-detail").textContent = "二维码已取消或过期，请断开渠道后重新连接。";
  if(!channel.installed) $("bot-channel-detail").textContent = "免费渠道尚未安装，请先运行 scripts/install-free-bot.ps1。";
  $("bot-account").textContent = channel.account_name ? `当前账号：${channel.account_name}（${channel.account_id}）` : "";
  $("bot-qr").hidden = !channel.qr_image;
  if(channel.qr_image) $("bot-qr").src = channel.qr_image; else $("bot-qr").removeAttribute("src");
  $("bot-confirm").disabled = botChannelBusy || !channel.ready;
  $("bot-enable").disabled = botChannelBusy || !channel.confirmed || channel.enabled;
  $("bot-enable").textContent = channel.enabled ? "测试群回复已启用" : channel.confirmed ? "启用测试群回复" : "等待微信渠道接入";
  $("bot-connect").disabled = botChannelBusy || !channel.installed || !["disconnected","error"].includes(channel.phase);
}
async function channelAction(path, body={}) {
  if(botChannelBusy) return;
  botChannelBusy = true;
  for(const id of ["bot-connect","bot-confirm","bot-enable","bot-save"]) $(id).disabled = true;
  try {
    await post(path, body);
    notice(path.endsWith("enable") ? "测试群回复已启用；只有本次启用后的新消息会被处理。" : path.endsWith("confirm") ? "已核验唯一测试群，回复保持暂停。" : "渠道操作已完成。");
  } catch(e) {notice(e.message, true);}
  finally {botChannelBusy = false;$("bot-save").disabled = false;await refreshBot();}
}
$("bot-connect").addEventListener("click",()=>channelAction("/api/bot/channel/connect"));
$("bot-disconnect").addEventListener("click",()=>channelAction("/api/bot/channel/disconnect"));
$("bot-confirm").addEventListener("click",()=>channelAction("/api/bot/channel/confirm",{session:botSession}));
$("bot-enable").addEventListener("click",()=>channelAction("/api/bot/channel/enable",{session:botSession}));
$("bot-save").addEventListener("click", async () => {
  $("bot-save").disabled = true;
  try {
    await post("/api/bot/config", {group_name:$("bot-group").value, provider:$("bot-provider").value,trigger:$("bot-trigger").value});
    $("bot-preview-result").hidden = true;
    notice("机器人设置已保存；自动回复保持暂停，群身份尚待接入后核验。");
    await refreshBot();
  } catch(e) {notice(e.message, true);} finally {$("bot-save").disabled = false;}
});
$("bot-stop").addEventListener("click", async () => {
  try {await post("/api/bot/stop", {});notice("自动回复已暂停；已提交的消息无法撤回。");await refreshBot();} catch(e) {notice(e.message, true);}
});
$("bot-preview").addEventListener("click", async () => {
  if(botPreviewBusy) return;
  botPreviewBusy = true;
  $("bot-preview").disabled = true;
  $("bot-save").disabled = true;
  $("bot-provider").disabled = true;
  $("bot-trigger").disabled = true;
  $("bot-preview-result").hidden = false;
  $("bot-preview-result").textContent = "正在检查规则…";
  try {
    // A preview always uses saved settings; avoid silently testing another model.
    const config = await api("/api/bot");
    if(config.provider !== $("bot-provider").value || config.group_name !== $("bot-group").value.trim() || config.trigger !== $("bot-trigger").value) throw Error("设置尚未保存，请先保存机器人设置。");
    const result = await post("/api/bot/preview", {text:$("bot-question").value, scenario:$("bot-scenario").value});
    $("bot-preview-result").replaceChildren(node("strong",result.status === "preview" ? "回复预览 · 没有发送" : "已拦截 · 未调用模型"),node("p",result.message || botReasons[result.reason] || "不符合回复范围"));
    await refresh();
  } catch(e) {$("bot-preview-result").textContent = e.message;}
  finally {botPreviewBusy = false;$("bot-preview").disabled = false;$("bot-save").disabled = false;$("bot-provider").disabled = false;$("bot-trigger").disabled=false;}
});
refreshBot().catch(e => notice(e.message, true));
setInterval(async()=>{
  if($("bot-view").hidden || botChannelBusy || botPreviewBusy) return;
  try {const config=await api("/api/bot");renderBotChannel(config.channel);} catch { /* explicit actions surface errors */ }
},2500);
