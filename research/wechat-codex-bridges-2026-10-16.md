# 微信 ↔ Codex 桥接补充调研

核查日期：2026-10-16（Asia/Shanghai）。只读查看发布者仓库、README、源文件和 GitHub 最新提交元数据；未安装、执行脚本、接入微信或发送消息。下列独立桥接仓库均为第三方小型项目，不能称为高认可度成熟方案。星数为核查时快照。另补充 OpenClaw 官方维护的集成路径。

## 对当前需求的判断

桥接程序负责“微信发任务/附件 → 本机 Codex → 返回结果/附件”；Skill 负责总结、语气和文件处理流程。二者需要组合。这批桥接使用微信 ClawBot/iLink 私聊入口，不是接管现有好友/群聊的 Wechaty 适配器。用户选定 Wechaty 后，应由 Wechaty 提供明确授权的消息来源，再接 Codex 工作服务；不能把以下项目的机器人私聊能力外推为读取全部现有私聊和群聊。

**未找到可据当前证据承诺“直接连上这条 Windows Codex 桌面聊天并双向延续”的成熟成品。** 桥接自己创建/保存 Codex thread，与当前桌面聊天连续性是两个不同问题。

## 更值得先核查的官方维护集成路径

[OpenClaw Codex harness](https://docs.openclaw.ai/plugins/codex-harness)文档说明：官方 `@openclaw/codex` 插件通过 Codex App Server 执行，Codex 负责原生 thread 恢复、工具与压缩，OpenClaw 负责渠道、审批和媒体交付。与腾讯 `openclaw-weixin` 组合，是比低采用度独立桥接更有依据的文档化候选；它仍是 ClawBot 私聊控制入口，不能代替 Wechaty 的现有群聊来源。要求 managed App Server ≥0.160.0（插件内含 0.162.0），显式 custom/remote 服务 ≥0.149.0，以及可用 Codex 身份认证。

[原生状态文档](https://docs.openclaw.ai/plugins/codex-harness/native-features)说明 `homeScope: "user"` 可共享本机 Codex 线程库，提供查看/搜索/分叉等操作；普通 stdio 共存时建议分叉后继续，禁止两个独立 App Server 同时写同一 thread。共享 daemon 的 Unix socket 直连流程明确面向 macOS/Linux，不能由此保证 Windows 当前聊天原地接续。

[Windows 文档](https://docs.openclaw.ai/platforms/windows)已支持原生 PowerShell CLI/Gateway，推荐 Windows Hub（本地设置使用 WSL Gateway），不能沿用“Windows 仅能 WSL”的旧说法。上述组合未在用户机器实测；Windows 的原生状态路径、文件双向交付及桌面聊天连续性仍须验证。

## 条件排序：最多三个原型候选

### 1. Windows 上优先评估：icebird1998/wechat-codex-bridge

[仓库及 README](https://github.com/icebird1998/wechat-codex-bridge)：7 stars、3 forks、6 commits；[最新提交](https://github.com/icebird1998/wechat-codex-bridge/commit/95625b1536cc8f78a4361349ec217478419e37ae)为 2026-09-15（README 更新）。作者明确面向 Windows 10/11，结构为修改过的 chatgpt-on-wechat + Node CodexBridge 两个服务，使用 Codex SDK，支持会话和微信异步审批。

源文件核查：

- [server.js](https://github.com/icebird1998/wechat-codex-bridge/blob/main/codexbridge/server.js)实际导入 `@openai/codex-sdk`，`getOrCreateThread` 有 `resumeThread` / `startThread`，`.codex_threads.json` 保存映射。属于桥接自己管理的持久 thread，未看到导入当前 Codex 桌面聊天的使用流程。
- [weixin_channel.py](https://github.com/icebird1998/wechat-codex-bridge/blob/main/chatgpt-on-wechat/channel/weixin/weixin_channel.py)有入站文件缓存、`ReplyType.FILE`、CDN 上传和 `_send_file`，为双向传输提供实际代码依据。尚未端到端验证任意 Codex 产物是否自动进入该回传路径；通道有函数不等于所有附件工作流已验证。

判断：Windows 相关性最明确、更新较近，适合作为待验证原型；依赖重、采用量低。README 配置示例用 read-only，但 `server.js` 未配置时的沙箱回退为 danger-full-access，试运行前应显式核对配置。这是源码与配置示例的实际差异。

### 2. App Server 架构参考：super-lz/codex-wechat-connector

[仓库及 README](https://github.com/super-lz/codex-wechat-connector)：2 stars、0 forks，版本 0.1.0；[最新提交](https://github.com/super-lz/codex-wechat-connector/commit/87823e0b1db1f8b04da4cd0253162f62ff8ea820)为 2026-03-23。作者明确双向图片/文件、配对/白名单、按用户隔离工作目录，Node ≥22；未宣称 Windows 已测试，随附 Bash/launchd 相关入口。

源文件核查：

- [app-server-client.ts](https://github.com/super-lz/codex-wechat-connector/blob/main/src/codex/app-server-client.ts)实际启动 `codex app-server --listen stdio://`，使用 `thread/start`、`turn/start`、`turn/steer`，不靠浏览器自动化。
- [inbound-media.ts](https://github.com/super-lz/codex-wechat-connector/blob/main/src/wechat/inbound-media.ts)实现文件下载、解密、保存；[outbound-actions.ts](https://github.com/super-lz/codex-wechat-connector/blob/main/src/bridge/outbound-actions.ts)执行文件/图片发送，双向文件有实现依据。
- [session-manager.ts](https://github.com/super-lz/codex-wechat-connector/blob/main/src/gateway/session-manager.ts)保存用户/thread 映射，但客户端没有 `thread/resume`；[message-router.ts](https://github.com/super-lz/codex-wechat-connector/blob/main/src/gateway/message-router.ts)遇到 `thread not found` 时新建 thread。故不能承诺重启后完整续聊，更不能承诺与当前桌面聊天自动同步。

判断：接口和传输模块清晰，可参考并改造为 Wechaty → Codex App Server 服务；源码较旧，Windows 启动、当前协议兼容和重启恢复需要补验。不是可直接保证可用的安装推荐。

### 3. 需要“终端与微信共同操作”的实验候选：ran-dommm/wechat-codex

[仓库及 README](https://github.com/ran-dommm/wechat-codex)：9 stars、1 fork、默认 beta 分支；[最新提交](https://github.com/ran-dommm/wechat-codex/commit/d0a15d9469bb9836a80eeb2550624578fb88b2fb)为 2026-04-22。作者声明终端和微信同会话、多媒体入站、本地文件回传及消息队列；音视频外部转写依赖标注未测试。

[native-bridge.ts](https://github.com/ran-dommm/wechat-codex/blob/beta/src/codex/native-bridge.ts)用 `node-pty` 启动 Codex TUI，并观察 `.codex/sessions`；[bridge.ts](https://github.com/ran-dommm/wechat-codex/blob/beta/src/codex/bridge.ts)另有 `codex exec resume` 路径。这不是 ACP 或 App Server。README 的“同会话”指该桥接启动的终端会话，不能据此认定当前桌面 App 聊天可继续。Windows 未见明确验证说明。

判断：适合研究双入口终端体验，TUI/日志解析与版本耦合，应排在稳定协议方案之后；双向文件为 README 声明并有附件约定，尚未实机测试。

## 不列为当前主选

- [samzhou1972/clawbridge-wechat](https://github.com/samzhou1972/clawbridge-wechat)已跳转为 [steerwx](https://github.com/samzhou1972/steerwx)：5 stars、1 fork，v0.2.0 Alpha；[2026-09-27 最新提交](https://github.com/samzhou1972/steerwx/commit/dec13a103fb73f7bef85f868d6666f5b0da3527f)更新改名后的链接。Windows 流程明确已验证，但 `/codex` 定位为只读分析；`/chat` 依赖登录后的 Chrome/ChatGPT Web，`/work` 观察本地 Work 状态。不能把它描述成 Codex App Server 通用写作/执行或双向附件桥接。
- [gangtiser/wechat-acp-codex](https://github.com/gangtiser/wechat-acp-codex)：搜索缓存可见 ACP 私聊桥接、Agent presets 和组合文本/图片/文件 prompt，但本次直接访问及 GitHub API `get_repo` 均返回 404。不能凭缓存确认当前可取得、维护状态或 Windows/双向文件能力；不排名。

## 可组合的 Skill 线索（同轮主调研补充）

| 需求 | 线索 | 使用判断 |
| --- | --- | --- |
| 读取后总结群聊/私聊 | [baoyu-wechat-summary](https://www.skills.sh/jimliu/baoyu-skills/baoyu-wechat-summary)，市场约 9.6K installs | [发布者 README](https://github.com/JimLiu/baoyu-skills/blob/main/README.zh.md)要求 macOS + 微信 4.x + wx-cli。可借鉴摘要流程，不能直接当作这台 Windows 的现成接入技能。 |
| Windows 现有聊天读取 | [dingdinghzq/wechat-skill](https://github.com/dingdinghzq/wechat-skill) | 发布者称内含 pyweixin，可转储最近聊天、摘要和下载媒体，不必另装 MCP。采用证据很弱，应作为待审原型；与已选 Wechaty 重叠时优先统一消息入口。 |
| 按本人语气回复 | [paldom/personal-tone](https://github.com/paldom/personal-tone)提供 voice profile/write/check 流程；[voice-write](https://www.skills.sh/paldom/personal-tone/voice-write)市场采用证据极少 | 适合作为流程参考。建议根据用户同意提供的本人回复样本，定制一个“按我的口吻回复”Skill；此名称是拟定的本地技能，不是已获广泛认可的市场产品。 |
| 附件内容处理 | 已有 documents、pdf、spreadsheets、presentations 等能力 | 它们处理附件内容；微信上传下载与 Codex 通信必须由桥接/适配器完成。安装文件处理 Skill 本身不会接通微信。 |

建议实施顺序：确认 Wechaty 的当前可用 Puppet 和消息/文件能力 → 单一适配层连接 Codex 工作服务 → 定制摘要与本人语气 Skill → 验证用户/群聊范围、文件双向传输、重启续聊、当前桌面聊天是否可接续。先做可核查原型，不把第三方 README 的声明当作已通过本机验证。
