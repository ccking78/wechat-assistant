> 历史记录：2026-10-19 用户已取消微信机器人/回复/Codex 入口，本项目仅保留群消息摘要。下文规划和接入建议已失效，不作为当前操作指引。当前状态见 README 与 docs/summary-only.md。

# Tencent 微信通道：单人微信 → 本地 Codex 候选核查

核查日期：2026-10-19。仅阅读公开一手文档和源码；没有登录、安装、调用微信业务接口、发消息或联系他人。本文不包含私人账号或环境信息。

## 结论

`Tencent/openclaw-weixin` 可以保留为后续评估的官方组织仓库候选；当前证据支持 **OpenClaw 的微信私聊通道**，不能据此宣布已经支持本地 Codex、个人微信群，或已满足严格的“只有本人可触发任何行为”。仓库归属也不等于具体账号已获平台准入、恢复资格或零风控风险。[仓库与 README](https://github.com/Tencent/openclaw-weixin)；[通道能力](https://github.com/Tencent/openclaw-weixin/blob/main/src/channel.ts#L216)；[入站授权](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/authorization.ts#L16)

旧第三方 Web/UOS 路线继续停用。本次没有进行测试登录；可先做不接触真实微信的本地合成消息与 Codex 适配工作。这是本地工作边界，非腾讯文档给出的账号安全保证。

## 当前身份、版本与准入

- 公开仓库位于 GitHub 的 `Tencent` 组织，首页展示 `main`；当前读取的 `main/package.json` 声明包名 `@tencent-weixin/openclaw-weixin`、作者 Tencent、版本 **2.4.10**、MIT。变更日志将 2.4.10 日期列为 **2026-10-10**。这是源码包版本，未验证 npm 当前发布版本或发行标签。[仓库首页](https://github.com/Tencent/openclaw-weixin)；[package.json](https://github.com/Tencent/openclaw-weixin/blob/main/package.json#L1)；[CHANGELOG](https://github.com/Tencent/openclaw-weixin/blob/main/CHANGELOG.md#L8)
- **当前 main 完整 SHA 未核实。** 本次可读取的提交列表缓存早于上述版本，不能把旧提交或先前的 `874637a0dbc24050f72d1385add4fc6170a2d726` 当作当前 head。下列 `main` 引用会随仓库变化，实施前应固定并复核版本。[提交历史](https://github.com/Tencent/openclaw-weixin/commits/main/)
- README 要求 Node.js ≥22.13.0、已安装 OpenClaw；推荐 OpenClaw ≥2026.5.12（运行时守卫与 peer dependency 下限有所不同）。登录须手机微信扫码并确认授权，源码还处理手机验证码状态。[README requirements/login](https://github.com/Tencent/openclaw-weixin#requirements)；[扫码实现](https://github.com/Tencent/openclaw-weixin/blob/main/src/auth/login-qr.ts#L328)
- 所读官方 README、协议及登录实现**没有给出足以确认本账号资格的公开准入表**：灰度/邀请、地区、微信客户端版本、账号类型、既往受限账号是否可用等均未知。扫码流程存在不代表一定可以开通。[README](https://github.com/Tencent/openclaw-weixin#quick-start)；[协议的证据边界](https://github.com/Tencent/openclaw-weixin/blob/main/docs/protocol.md#L5)

## 消息与网络范围

| 项目 | 已有证据与限制 |
| --- | --- |
| 私聊 / 群聊 | `chatTypes: ["direct"]`；授权策略为 `groupPolicy: "disabled"`。没有个人微信群支持的证据。[channel.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/channel.ts#L216)；[authorization.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/authorization.ts#L25) |
| 入站文字、图片、文件 | 正文解析及媒体下载有实现；入站每条消息选择首个可下载媒体，顺序为图片、视频、文件、语音。不能据此承诺任意多附件都完整进入模型。[process-message.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L112)；[inbound.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/inbound.ts#L196) |
| 出站文字、图片、文件 | 有文字发送和媒体发送；媒体按 MIME 路由为图片、视频或普通附件，通道声明文字分块上限 4000。回复传递会话 context token；缺少 token 时客户端仍尝试发送，**不证明服务端会接受**。服务端体积、频率、主动发送窗口/额度等完整限制未核实。[channel.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/channel.ts#L255)；[send-media.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/send-media.ts#L10)；[协议 sendMessage](https://github.com/Tencent/openclaw-weixin/blob/main/docs/protocol.md#L218) |
| 网络 | 客户端向服务端发起 HTTPS 长轮询收消息，并上传/下载 CDN 媒体；轮询默认 35 秒，持久化游标，可按服务器响应调整超时。就已读接收路径而言，没有要求公网入站回调地址的证据；需要运行中的本地 Gateway 和可达的服务端/CDN。跨地区可达性与代理要求未知。[monitor.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/monitor/monitor.ts#L10)；[协议 transport](https://github.com/Tencent/openclaw-weixin/blob/main/docs/protocol.md#L16) |

## “只有本人”与本地数据边界

1. 普通 AI 入站路径优先使用该账号的 pairing `allowFrom` 文件；列表非空时使用该列表，否则回退到登录时保存的扫码用户 `userId`。这意味着列表可以覆盖扫码用户，也可能允许多人，需显式核对。[process-message.ts L171–181](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L171)；[pairing.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/auth/pairing.ts#L38)
2. **空列表并非拒绝所有人。** `authorization.ts` 对无保存 owner 的旧账号明确返回 `senderAllowed: true`，仅不授予需计算的控制命令权限。严格单人方案应在所有入口前拒绝缺失 owner/空名单，并仅匹配一个预先确认的稳定身份；这属于需增加或验证的保护，尚未实施。[authorization.ts L16–19](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/authorization.ts#L16)
3. **观察到授权前路径：** `processOneMessage` 先调用插件自有斜杠处理，再下载媒体，之后才执行上面的 owner 检查；`/echo` 会回复，`/toggle-debug` 会切换该账号调试状态并回复，所读处理函数内没有 owner 检查。这是代码顺序证据；服务端是否会把非 owner 的事件交付到这里，公开资料未证明。因此目前不能认定这些路径可被任意人触达，也不能将插件原样认证为严格单人隔离。[process-message.ts L82–101](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L82)；[媒体下载 L112–155](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L112)；[owner 检查 L171–184](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L171)；[slash-commands.ts L77–86](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/slash-commands.ts#L77)
4. bot token 与扫码用户信息保存为本地 JSON；文件权限收紧为 best effort。context token 按账号和用户持久化；README 还说明默认启用本地引用缓存。单人/多账号会话隔离需显式评估，README 推荐 `per-account-channel-peer`。本地凭据、日志、附件和缓存需要与 Codex 工作目录权限一起管理，不能把 token 当成普通配置公开。[accounts.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/auth/accounts.ts#L170)；[inbound.ts](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/inbound.ts#L11)；[README session/cache](https://github.com/Tencent/openclaw-weixin#multiple-accounts)

## 费用与 Codex 接入的未知项

- **MIT 只说明源码许可。** 所读资料没有提供可据以承诺的微信通道资费、免费额度、SLA、完整服务器限制或账号风控豁免；“免费且不封号”均无证据。模型/Codex 使用额度与本地常驻运行成本应另算。[package license](https://github.com/Tencent/openclaw-weixin/blob/main/package.json#L4)；[协议明确 client ≠ 完整 server contract](https://github.com/Tencent/openclaw-weixin/blob/main/docs/protocol.md#L7)
- 该仓库接入的是 **OpenClaw Gateway / Plugin SDK**，入站分派至 OpenClaw 的路由、会话和回复管线。它不是即插即用的 Codex 桌面或 CLI 插件。微信 → 本地 Codex 尚需独立的受限适配层：固定唯一 owner、在任何命令/媒体处理之前授权、隔离会话和工作目录、保留审批语义、限制返回文件范围；这些是后续设计条件，未验证也未实现。[README](https://github.com/Tencent/openclaw-weixin#openclaw-weixin-channel)；[OpenClaw 入站分派](https://github.com/Tencent/openclaw-weixin/blob/main/src/messaging/process-message.ts#L485)
