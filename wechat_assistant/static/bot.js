"use strict";
let botPreviewBusy = false;
const botReasons = {not_mentioned:"没有 @ 机器人",mention_unverified:"不能证明是真正的 @",other_group:"不在测试群范围",direct_message:"属于私聊",self_message:"属于机器人自己的消息",mention_all:"属于 @所有人"};
async function refreshBot() {
  const config = await api("/api/bot");
  $("bot-group").value = config.group_name;
  $("bot-provider").value = config.provider;
  $("bot-channel").textContent = "尚未连接，自动回复不可用";
}
$("bot-save").addEventListener("click", async () => {
  $("bot-save").disabled = true;
  try {
    await post("/api/bot/config", {group_name:$("bot-group").value, provider:$("bot-provider").value});
    $("bot-preview-result").hidden = true;
    notice("机器人设置已保存；自动回复保持暂停，群身份尚待接入后核验。");
  } catch(e) {notice(e.message, true);} finally {$("bot-save").disabled = false;}
});
$("bot-stop").addEventListener("click", async () => {
  try {await post("/api/bot/stop", {});notice("自动回复已暂停；已提交的消息无法撤回。");} catch(e) {notice(e.message, true);}
});
$("bot-preview").addEventListener("click", async () => {
  if(botPreviewBusy) return;
  botPreviewBusy = true;
  $("bot-preview").disabled = true;
  $("bot-save").disabled = true;
  $("bot-provider").disabled = true;
  $("bot-preview-result").hidden = false;
  $("bot-preview-result").textContent = "正在检查规则…";
  try {
    // A preview always uses saved settings; avoid silently testing another model.
    const config = await api("/api/bot");
    if(config.provider !== $("bot-provider").value || config.group_name !== $("bot-group").value.trim()) throw Error("设置尚未保存，请先保存机器人设置。");
    const result = await post("/api/bot/preview", {text:$("bot-question").value, scenario:$("bot-scenario").value});
    $("bot-preview-result").replaceChildren(node("strong",result.status === "preview" ? "回复预览 · 没有发送" : "已拦截 · 未调用模型"),node("p",result.message || botReasons[result.reason] || "不符合回复范围"));
    await refresh();
  } catch(e) {$("bot-preview-result").textContent = e.message;}
  finally {botPreviewBusy = false;$("bot-preview").disabled = false;$("bot-save").disabled = false;$("bot-provider").disabled = false;}
});
refreshBot().catch(e => notice(e.message, true));
