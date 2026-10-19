> 历史记录：2026-10-19 用户已取消微信机器人/回复/Codex 入口，本项目仅保留群消息摘要。下文规划和接入建议已失效，不作为当前操作指引。当前状态见 README 与 docs/summary-only.md。

# 个人微信群 @ 机器人接入核查（2026-10-19）

核查时区：Asia/Shanghai。范围：Windows 本地程序使用现有个人微信小号，接收群事件、准确识别原生 @自己、向同群发送普通文字回复，并保存可核验的账号/群标识。本文仅阅读公开第一方文档、公开源码和 npm registry；没有安装/运行客户端、扫码、读取私人消息或凭据、购买服务或发送消息。私人群名和账号信息未写入本文。

## 结论与接入优先级

**目前没有查证到“无需 Token、可保证该小号登录、提供原生准确 @ 和稳定跨登录 ID”的即用方案。** Wechaty 仍适合作为应用适配层；SDK 有相应方法，但协议和供应商的可用性必须分开验证。

| 顺位 | 方案 | 公开证据与边界 | 当前决策 |
| --- | --- | --- | --- |
| 1 | Wechaty + PadLocal | 已发布的适配器直接使用协议原始 `atList`，能够区分 @成员；群文字收发、群/联系人 ID 均有公开实现。需要供应商 Token。 | 最符合“精确 @”的首个候选；先取得供应商当前可用性、试用、价格和账号准入答复。没有 Token 时不能声称接通。 |
| 2 | Wechaty + `wechaty-puppet-service` | 是通用 gRPC 客户端；能力由后端供应商决定。Paimon 文档保留个人微信 iPad 协议和 7 天试用说明。 | 可预留第二适配器；必须由供应商提供有效 Token、端点、TLS 配置及原生 @ 证据，不能把“装好客户端”当成“服务仍在运营”。 |
| 3 | 免费 `wechaty-puppet-wechat4u` | npm 包仍公开可获取，支持群事件/普通文字发送；**其 `mentionIdList` 是按消息文本和成员昵称推断**。 | 不满足严格原生 @ 自动回复要求。可以进行另行授权的兼容性/字段探测；未取得原生证据之前自动回复保持关闭。不能以昵称相同或 `mentionSelf()` 为由放行。 |
| 排除 | Tencent `openclaw-weixin` / CowAgent `weixin` | 当前腾讯插件明确 `chatTypes: ["direct"]`；CowAgent 明确 `is_group=False`、`is_at=False`。 | 当前公开实现适合微信机器人私聊，不是该个人账号的群 @ 接入。 |

PadLocal 原生 @ 依据：[已发布 1.20.1 对应源码的 room parser](https://github.com/wechaty/puppet-padlocal/blob/fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4/src/padlocal/schema-mapper/message/message-parser-room.ts)。Web 推断依据：[已发布 1.14.14 对应 room parser](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/wechat4u/schema-mapper/message/message-parser-room.ts)、[其 parseMentionIdList 实现](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/wechat4u/utils/parse-mention-id-list.ts)。通用服务及供应商定位：[Wechaty Service 文档](https://wechaty.js.org/docs/puppet-providers/service/)、[Paimon 文档](https://wechaty.js.org/docs/puppet-services/paimon/)。腾讯和 CowAgent 依据见下文。

## 当前可复核的版本与 Node 兼容性

以下为核查当天直接读取 npm registry 的结果，不是从仓库主分支版本推断。`latest` 和 `next` 的顺序有历史遗留，不能一律执行 `@latest` 后假定依赖正确。

| 包 | npm dist-tag / 建议研究 pin | 发布日期 UTC | engines / 关键约束 |
| --- | --- | --- | --- |
| `wechaty` | `latest=1.20.2` | 2022-05-15 | Node `>=16`，npm `>=7`；依赖 `wechaty-puppet ^1.20.1`、`memory-card ^1.1.2`、`wechaty-puppet-service ^1.19.8`。 |
| `wechaty-puppet` | 明确 pin `1.20.2` | 本文未查询该包发布日期 | Node `>=16`，npm `>=7`；与下列适配器 peer 范围匹配。 |
| `wechaty-puppet-wechat4u` | `latest=1.14.14` | 2024-01-30 | Node `>=16`，npm `>=7`；peer `wechaty-puppet ^1.20.2`、`@swc/core ^1.3.100`；依赖 `wechat4u ^0.7.14`。 |
| `wechat4u` | `latest=0.7.14` | 2023-12-04 | 包元数据未声明 Node engines。 |
| `wechaty-puppet-padlocal` | `latest=1.20.1` | 2022-06-09 | Node `>=16`，npm `>=7`；peer `wechaty-puppet ^1.19.6`；依赖 `padlocal-client-ts ^0.5.3`。 |
| `wechaty-puppet-service` | `latest=1.18.2`，`next=1.19.9`；若配 Wechaty 1.20.2 则应评估明确 pin `1.19.9` | latest: 2022-03-13；next: 2023-01-09 | `1.19.9` 的 peer 为 `wechaty-puppet ^1.19.1`，满足 Wechaty 的 `^1.19.8` 依赖范围；`latest 1.18.2` 不满足该范围。仍须供应商确认协议兼容性。 |
| `memory-card` | `latest=1.0.3`，`next=1.1.2`；显式注入时 pin `1.1.2` | latest: 2021-11-10；1.1.2 日期本文未查询 | Node `>=16`，npm `>=7`；应与 Wechaty 使用相同兼容版本。 |
| `wechaty-puppet-wechat` | `latest=1.18.4` | 2022-07-14 | Node `>=16`，npm `>=7`；依赖 Puppeteer `^13.5.1`、request `^2.88.2`，不是优先的最小 Web 试接。 |

数据源：[wechaty registry](https://registry.npmjs.org/wechaty)、[Puppet 1.20.2](https://registry.npmjs.org/wechaty-puppet/1.20.2)、[Wechat4u puppet registry](https://registry.npmjs.org/wechaty-puppet-wechat4u)、[wechat4u registry](https://registry.npmjs.org/wechat4u)、[PadLocal registry](https://registry.npmjs.org/wechaty-puppet-padlocal)、[Service registry](https://registry.npmjs.org/wechaty-puppet-service)、[Service 1.19.9](https://registry.npmjs.org/wechaty-puppet-service/1.19.9)、[MemoryCard registry](https://registry.npmjs.org/memory-card)、[MemoryCard 1.1.2](https://registry.npmjs.org/memory-card/1.1.2)、[Puppeteer puppet registry](https://registry.npmjs.org/wechaty-puppet-wechat)。

Node 24 在上述 `>=16` 声明范围内，**这只说明版本约束允许，不证明这一批旧包已在 Windows / Node 24 实测可用**。公开包存在也不能证明本机安装、模块加载、原生依赖和微信登录成功。本文未安装或执行任何包，不能报告安装测试通过。应在项目外的任务工作目录完成锁文件安装和模块加载验证；若失败记录具体错误，再决定兼容 Node 版本。不要直接从 Wechaty main 安装：核查时其 package.json 自报 `2.0.0-alpha.1`，不是 npm `latest 1.20.2`。[Wechaty main package.json](https://github.com/wechaty/wechaty/blob/5a0520ac7d0567777d6931eee53f81bbfcae1453/package.json)

## 免费 Web 路径：可下载，不等于符合本任务

最短的候选依赖组合是 `wechaty@1.20.2`、`wechaty-puppet@1.20.2`、`wechaty-puppet-wechat4u@1.14.14`、`memory-card@1.1.2`，并显式选择 `puppet: 'wechaty-puppet-wechat4u'`。Wechaty 官方提供 Windows 使用入口，Wechat4u 直接调用 Web API，免去 Puppeteer puppet 的旧浏览器链。[官方 WeChat4U 文档](https://wechaty.js.org/docs/puppet-providers/wechat4u/)、[Wechat4u package.json](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/package.json)

账号准入仍是未知：该小号今天能否登录、是否允许 UOS/Web 协议、是否发生掉线或账号限制，都不能由 npm 安装成功推定。维护者 README 记载 2022 年加入 UOS 登录、2023 年曾收集到封禁提醒且未有解决方案；这些是历史记录，不能把旧文中的“解决 Web 限制”升级为 2026 年对所有账号的保证。[Wechat4u 官方仓库 README](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/README.md)

关键缺口是 @：已发布 room parser 把 `parseMentionIdList(puppet, roomId, text)` 返回值写进 `mentionIdList`。该函数按空白与 `@` 拆词，再调用 `puppet.roomMemberSearch(roomId, name)`。因此手打 `@昵称`、同名成员等场景可以影响结果；`mentionIdList` 虽然结构化，却不是原始协议证据。[room parser](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/wechat4u/schema-mapper/message/message-parser-room.ts)、[nickname parser](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/wechat4u/utils/parse-mention-id-list.ts)

### 原始 MsgSource 能否补救

Wechat4u puppet 会把收到的原始消息对象放入内存 LRU，随后发出 message 事件；公开 override `messageRawPayload(id)` 返回该缓存对象，过期/找不到则抛错。因此适配器可在事件处理中即时读取 `await bot.puppet.messageRawPayload(message.id)`。`messageRawPayloadParser()` 会走上面那个昵称解析，读取原始对象必须在此之前保留证据来源。[Wechat4u puppet 实现](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)

**本次未在该适配器 Web schema、room parser 或 nodeWechat 原始 Message 实现中找到 `MsgSource.<atuserlist>` 必然由 Web/UOS 服务端提供的约定，亦未找到针对当前版本的第一方保证。** 这不是证明服务器绝不会传，而是公开证据不足，不能承诺它存在。[Web schema](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/web-schemas.ts)、[底层 Message 实现](https://github.com/nodeWechat/wechat4u/blob/c775020944a1bf5e4a2d94f9f6517a2fd9e0005b/src/interface/message.js)

如果后续受控实测确实收到原始 `MsgSource` / `msgsource` 中的 `<atuserlist>`，可提出一个**有条件的**严格适配器：仅解析明确的原始协议字段，取得列出的账号 ID，并核验其命名空间与 `currentUserId` 一致；对真正 @自己、@别人、手打同名、重名成员、@所有人、重连分别验证。缺字段、XML 无效、ID 无法映射、只有昵称推断、缓存缺失时均返回 `mentionEvidence='unknown'` 或 `'inferred'` 并禁止自动回复。不能直接用未经证实的 `raw.IsAt` 或“文本含 @我昵称”放行。当前证据不支持将此条件方案标为已完成接入。

## PadLocal：已证实的原生 @ 接缝

已发布 `wechaty-puppet-padlocal@1.20.1` 的 npm `gitHead` 为 `fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4`。该版本 room parser 直接使用 `PadLocal.Message.AsObject.atList` 作为 `mentionIdList`，并从 `fromusername` / `tousername`、群正文前缀提取 room/talker。**若 raw.atList 只有 `announcement@all`，SDK 会展开为全部群成员**；所以“只在单独 @我时回”的入口应读取原始 `atList`，排除该值，而不是仅依赖 `mentionSelf()`。[registry pin](https://registry.npmjs.org/wechaty-puppet-padlocal/1.20.1)、[原生 atList 映射](https://github.com/wechaty/puppet-padlocal/blob/fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4/src/padlocal/schema-mapper/message/message-parser-room.ts)

`messageRawPayload(id)` 返回 `_cacheMgr.getMessage(id)` 的 `PadLocal.Message.AsObject`，未命中时抛错。可用 `Array.isArray(raw.atList)`、成员等于 `bot.puppet.currentUserId`、且不含 `announcement@all` 建立严格 @ 自己的闸门；同时要求普通文字、不是自己发出、目标群 ID 已允许，再用 `await room.say(replyText)` 发送普通群回复。本文只描述接缝，没有运行此逻辑。[PadLocal raw API 和文字发送实现](https://github.com/wechaty/puppet-padlocal/blob/fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4/src/puppet-padlocal.ts)

这证明适配器代码具备接缝，不证明远端服务、账号登录或新的 Token 今天一定可用；必须由供应商和受控验收补齐。

## Wechaty 公共事件、方法与标识

应使用已发布 `wechaty@1.20.2` 对应代码，而不要照搬官网旧版 `new Wechaty()` / `message.from()` 例子。

| 用途 | 1.20.2 接口 |
| --- | --- |
| 创建/启动/停止 | `WechatyBuilder.build(options)`、`await bot.start()`、`await bot.stop()` |
| 登录生命周期 | `bot.on('scan', (qrcode, status, data?) => ...)`、`login(user)`、`ready()`、`logout(user, reason?)`、`error(error)` |
| 群消息入口 | `bot.on('message', message => ...)`；`message.room()` 返回群或 `undefined` |
| 内容与发送者 | `message.id`、`message.text()`、`message.type()`、`message.talker().id`、`message.self()` |
| 自己的账号 | `login` 回调 `user.id`；协议闸门可与 `bot.puppet.currentUserId` 对照 |
| 群标识/普通回复 | `room.id`；`await room.say(text)`。`message.say(text)` 也会按当前 conversation 路由。 |
| SDK @ 辅助方法 | `await message.mentionList()`、`await message.mentionSelf()`、`await message.mentionText()`；证据强度由 puppet 决定。 |
| 较底层原始证据 | `await bot.puppet.messageRawPayload(message.id)`；这是 provider-specific 对象，应封装在适配器内部。 |

来源：[builder](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/wechaty-builder.ts)、[事件类型](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/schemas/wechaty-events.ts)、[Message](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/message.ts)、[Room](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/room.ts)。

`mentionSelf()` 实质上只比较 `mentionList()` 中的 contact ID 与 `currentUserId`；`mentionList()` 优先用 payload 的 `mentionIdList`，缺失时又会自己做文本推断。因此名称叫 `mentionSelf` 不等于拥有原生 @ 证明。[Message 实现](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/message.ts)

持久化应使用 `(adapterKind, accountId, roomId)` 组合，不用群名/昵称做主键。PadLocal 示例 ID 是 `wxid_…` 与 `…@chatroom`；Web 实现接受 `@@…` 和 `…@chatroom`。**公开 SDK 没有给这些不同协议的 ID 提供统一的跨重新登录稳定性保证**。首次准入、重新扫码、换协议时需对照 ID 并重新确认群绑定，不能把同名群自动继承为允许群。[PadLocal API 示例](https://github.com/wechaty/puppet-padlocal/wiki/API-%E4%BD%BF%E7%94%A8%E6%96%87%E6%A1%A3-%28TypeScript-JavaScript%29)、[Web ID 识别](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/wechat4u/utils/is-type.ts)

## MemoryCard：可注入不落盘实现，必须预先 load

`WechatyOptions.memory?: MemoryCard` 可直接传给 builder。`memory-card@1.1.2` 支持 `storageOptions: { type: 'nop' }`；其 load 返回空对象，save/destroy 不写存储。推荐显式 nop，不依赖默认命名行为：

```js
import { WechatyBuilder } from 'wechaty'
import { MemoryCard } from 'memory-card'

const memory = new MemoryCard({ storageOptions: { type: 'nop' } })
await memory.load()
const bot = WechatyBuilder.build({
  name: 'local-group-at-bot',
  memory,
  puppet: 'wechaty-puppet-wechat4u', // 这里只是展示注入；精确 @ 闸门仍须单独满足
})
```

**要先 `await memory.load()`**：1.20.2 的 `WechatySkeleton.init()` 只在未注入 memory 时创建并加载；注入后会跳过该分支。puppet mixin 再将该内存卡 multiplex 后交给 puppet。默认命名 MemoryCard 会使用文件后端，单独指定 `name` 不能防止 JSON 会话缓存。[Options](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/schemas/wechaty-options.ts)、[Skeleton 初始化](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/wechaty/wechaty-skeleton.ts)、[puppet memory 注入](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/wechaty-mixins/puppet-mixin.ts)、[MemoryCard 1.1.2](https://github.com/huan/memory-card/blob/2bc083088f19c103503f82d358499042aaa0e0f7/src/memory-card.ts)、[storage factory](https://github.com/huan/memory-card/blob/2bc083088f19c103503f82d358499042aaa0e0f7/src/storage/get-storage.ts)、[nop 后端](https://github.com/huan/memory-card/blob/2bc083088f19c103503f82d358499042aaa0e0f7/src/storage/nop.ts)。

边界：这防止 **MemoryCard 会话 JSON** 落盘，不是对任意 puppet 的全部缓存/日志/浏览器目录作无磁盘写入保证。PadLocal 还依赖 flash-store 等组件，需另审实际运行目录。使用 nop 后进程重启需要重新扫码，亦无法依赖旧会话维持 ID 映射；运行目录、npm 缓存和日志应放任务工作目录，避免在仓库中创建登录缓存或输出原始消息/凭据。

## 官方 ilink / OpenClaw / CowAgent 的群能力边界

腾讯仓库核查快照 `874637a0dbc24050f72d1385add4fc6170a2d726`，package 版本 `2.4.10`，Node `>=22.13.0`，OpenClaw peer `>=2026.5.12`。`src/channel.ts` 明确只列 `capabilities.chatTypes: ["direct"]`；二维码返回的是 `bot_token`、`ilink_bot_id`、`ilink_user_id`，并非公开承诺接管个人微信账号已有群聊。[腾讯 package.json](https://github.com/Tencent/openclaw-weixin/blob/874637a0dbc24050f72d1385add4fc6170a2d726/package.json)、[腾讯 channel.ts](https://github.com/Tencent/openclaw-weixin/blob/874637a0dbc24050f72d1385add4fc6170a2d726/src/channel.ts)、[官方协议](https://github.com/Tencent/openclaw-weixin/blob/874637a0dbc24050f72d1385add4fc6170a2d726/docs/protocol.md)

协议公开 `POST /ilink/bot/getupdates` 长轮询与 `POST /ilink/bot/sendmessage`，回复通常带入站 `context_token`；模型虽包含 `group_id`，文档明确说明类型字段不保证插件能力。故不能因看到 group_id 就自行承诺群接入。[官方协议](https://github.com/Tencent/openclaw-weixin/blob/874637a0dbc24050f72d1385add4fc6170a2d726/docs/protocol.md)

CowAgent 当前 `channel/weixin/weixin_message.py` 直接设置 `self.is_group = False`（注释明确只支持 direct chat）、`self.is_at = False`。其 channel 用 ilink getUpdates/sendMessage；换成 CowAgent 外壳不会补出个人群 @ 能力。[CowAgent message](https://github.com/zhayujie/CowAgent/blob/master/channel/weixin/weixin_message.py)、[CowAgent channel](https://github.com/zhayujie/CowAgent/blob/master/channel/weixin/weixin_channel.py)

## 试用、费用与仍需外部输入

可核验的是“公开文档仍写着什么”，不是今天可交付的商业承诺：

- PadLocal 文档与适配器 README 都保留 7 天免费试用入口 `pad-local.com`；本次网页工具对 http/https/www 均无法取得站点，另一次只读 HTTP 请求提前结束。**无法据此判断永久停服，也无法核实今天可以注册、发新 Token 或续费。**[PadLocal 服务页](https://wechaty.js.org/docs/puppet-services/padlocal/)、[适配器 README](https://github.com/wechaty/puppet-padlocal/blob/fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4/README.md)
- Paimon 官方 Wechaty 页仍保留 7 天试用和提供方联系入口，但例子是 Wechaty `^0.68`，ToS/Privacy/SLA 仍标待补；本次未核实新 Token 的实际开通或远端健康。[Paimon 文档](https://wechaty.js.org/docs/puppet-services/paimon/)
- Wechaty Token 总页将 PadLocal/Paimon 列为个人 WeChat Pad Beta，将 WorkPro 列为 WeCom，将 Donut/WXWork 列为 Deprecated。**WorkPro 是企业微信，不直接满足本任务的个人小号条件；Donut/WXWork 不应作为当前候选。**[Token/生命周期表](https://wechaty.js.org/docs/puppet-services/tokens/)
- **本次没有在可访问的第一方材料中核验到 PadLocal/Paimon 当前公开价格表。** 不引用旧文章月费/年费，不报推测价格，不把“7 天试用”说成永久免费，也不代购。

首个真实接入目前需要供应商/用户提供：有效试用或服务 Token、当前端点与 TLS 要求、支持的 Wechaty/Puppet 版本、该小号登录准入、原始 @ 数据格式、群/账号 ID 的重连/重新扫码稳定性、当前价格/续费周期/退款或试用限制。先把报价和实际条件做成可审阅结果，再进行任何付费确认。

最终验收至少覆盖：真实 @自己会回、@别人不回、手打同名不回、@所有人按策略不回、自己的消息不回、非允许群不回、断线重连不重复回复、重新扫码后群 ID 绑定正确。供应商未确认或严格 @ 证据缺失时，真实自动回复保持不可用；不能把登录探测或模拟事件标成端到端已完成。
