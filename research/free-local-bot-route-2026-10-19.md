> 历史记录：2026-10-19 用户已取消微信机器人/回复/Codex 入口，本项目仅保留群消息摘要。下文规划和接入建议已失效，不作为当前操作指引。当前状态见 README 与 docs/summary-only.md。

# 免费本机群机器人最短路线（2026-10-19）

核查日期：2026-10-19，Asia/Shanghai。最新需求为：**指定测试群中对方发来的普通文字均可触发，不要求 @；排除自己、系统、非文字和其他会话。** 因而此前原生 @ 识别缺口不再构成本次接入门槛。

本轮仅阅读公开第一方源码和包元数据，没有安装、扫码、运行 hook、读取私人聊天/原生密钥、补丁、降级或发送消息；本文件不含私人群名、账号、会话 ID 或主机地址。

## 结论

**优先直接试接免费 `wechaty-puppet-wechat4u`，以同一适配器完成接收和群文字回复。** 公开代码具备两项能力，不需要购买 Puppet Token，也不依赖 Windows 微信 UIA 树。当前真实阻塞是 Node 24 / Windows 的旧包运行兼容性，以及现有小号能否通过 Web/UOS 登录；必须受控实测，不能由静态代码保证。

这条路径不需要 TraceMemo Agent Hub、私聊知识库、个人发送 hook，也不需要为收发再拼接 TraceMemo 数据库轮询。当前桌面微信 4.1.15.13 不是该 Web 协议组件声明的二进制适配目标；桌面能登录不代表 Web/UOS 准入成功，桌面 UIA 空树也不等于 Web 协议必然失败。[官方 WeChat4U Provider 文档](https://wechaty.js.org/docs/puppet-providers/wechat4u/)、[4u 包及依赖](https://registry.npmjs.org/wechaty-puppet-wechat4u/1.14.14)、[provider 收发实现](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)

## 精确版本和不落盘会话

本轮沿用已核验 npm 发布版本，固定依赖并保存锁文件：

| 包 | 固定版本 | 重要约束 |
| --- | --- | --- |
| wechaty | 1.20.2 | Node >=16、npm >=7。不要使用 main 的 2.0.0-alpha.1。 |
| wechaty-puppet | 1.20.2 | 满足 4u peer `^1.20.2`。 |
| wechaty-puppet-wechat4u | 1.14.14 | 2024-01-30 发布；Node >=16；peer 另含 `@swc/core ^1.3.100`。 |
| memory-card | 1.1.2 | 匹配 Wechaty `^1.1.2`；此包 npm latest=1.0.3，不能误装 latest。 |

来源：[Wechaty 1.20.2](https://registry.npmjs.org/wechaty/1.20.2)、[Puppet 1.20.2](https://registry.npmjs.org/wechaty-puppet/1.20.2)、[4u 1.14.14](https://registry.npmjs.org/wechaty-puppet-wechat4u/1.14.14)、[MemoryCard 1.1.2](https://registry.npmjs.org/memory-card/1.1.2)。

Node 24 满足 engines 下限，但公开证据没有保证这些旧依赖已在 Windows / Node 24 全链路验证。根代理将独立安装和测试；本文未进行安装测试。

最小初始化接缝：

```js
import { WechatyBuilder } from 'wechaty'
import { MemoryCard } from 'memory-card'

const memory = new MemoryCard({ storageOptions: { type: 'nop' } })
await memory.load()
const bot = WechatyBuilder.build({
  name: 'local-group-bot',
  memory,
  puppet: 'wechaty-puppet-wechat4u',
})
```

必须预先 `await memory.load()`：传入 memory 后，Wechaty 初始化不会进入默认 MemoryCard 的创建/加载分支。nop 后端 load 返回空对象、save 不写存储；provider 登录后保存的 botData 只进入此内存卡。进程重启需重新扫码。不应在仓库创建默认 `.memory-card.json`。[Wechaty Options](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/schemas/wechaty-options.ts)、[初始化](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/wechaty/wechaty-skeleton.ts)、[MemoryCard nop](https://github.com/huan/memory-card/blob/2bc083088f19c103503f82d358499042aaa0e0f7/src/storage/nop.ts)

这是会话卡不持久化的保证，不是所有依赖/日志绝不写磁盘的保证。运行目录、npm 缓存和依赖应放任务工作目录；IPC/stdio 只输出允许的状态和选定群消息，不输出原始会话凭据或头像数据。

## 扫描、登录和当前账号：准确 API

`bot.on('scan', (qrcode, status, data?) => ...)` 接收的是 Puppet 的 ScanStatus，不是底层微信 HTTP 返回的 200/201/408。

| 枚举 | 数值 |
| --- | --- |
| Unknown | 0 |
| Cancel | 1 |
| Waiting | 2 |
| Scanned | 3 |
| Confirmed | 4 |
| Timeout | 5 |

精确枚举来自 [Puppet 1.20.2 event.ts](https://github.com/wechaty/puppet/blob/ef0809dfcfdbafa4c32ab6e0f183657cd2b1baff/src/schemas/event.ts)，通过 [types re-export](https://github.com/wechaty/puppet/blob/ef0809dfcfdbafa4c32ab6e0f183657cd2b1baff/src/mods/types.ts) 的 `types.ScanStatus` 使用。不要照搬旧 JSDoc 中的 200/201/408 作为 SDK 状态。

4u provider 收到 uuid 时生成二维码并 emit Waiting，收到 user-avatar 时 emit Scanned；登录成功另发 login。**不可要求必须先收到 Confirmed=4 才承认登录**，该实现不保证发这个扫描状态。login 后会启动异步 waitStable，再单独发 ready；login 早于 ready 属正常路径。[provider 登录事件实现](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)

账号判断如下：

- `bot.isLoggedIn` 是 **boolean getter 属性**，不是 `bot.isLoggedIn()`。
- `bot.currentUser.id` 是当前 ContactSelf ID；底层由 `bot.puppet.currentUserId` 加载。
- `bot.on('login', user => ...)` 的 `user.id` 应与上述身份一致；4u 以登录返回的 `wechat4u.user.UserName` 设置登录身份。登录前读取 currentUser 可能失败，应在登录生命周期内使用。
- logout/error/子进程退出时撤销当前发送资格；重新扫码后不能默认继承旧的群/账号绑定。

来源：[Wechaty login mixin](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/wechaty-mixins/login-mixin.ts)、[事件类型](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/schemas/wechaty-events.ts)、[4u provider](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)。

## 唯一群绑定和时间接口

使用 `await bot.Room.findAll({ topic: exactTopic })` 获取候选，再逐一 `await room.topic()` 核对精确名称，**只在恰好一个候选时绑定该 room.id**。若 0 个，等待 ready 或该群新消息令联系人缓存更新，再重试；若多个，不取第一个。`Room.find()` 文档/实现明确可能在多结果中返回首个，不适合自动确认唯一测试群。[Room API 实现](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/room.ts)

限制：`findAll(topic)` 不是数据库端的“只接触此群”过滤。Puppet 的 roomSearch 会先获取 roomList 并读取群 payload，再执行过滤；4u 的 roomList 来自已加载 contacts。此步骤需要群目录元数据，但不要求读取各群聊天历史。传输层也可能收到其他会话事件，应在子进程立即按已绑定 room.id 丢弃，避免日志、持久化或送到模型。[Puppet roomSearch](https://github.com/wechaty/puppet/blob/ef0809dfcfdbafa4c32ab6e0f183657cd2b1baff/src/mixins/room-mixin.ts)、[4u roomList](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)

消息入口与字段：`bot.on('message', async message => ...)`、`message.id`、`message.room()`、`message.talker().id`、`message.self()`、`message.type()`、`message.text()`。

`message.date(): Date` 是准确时间 API，`message.date().getTime()` 返回毫秒；`message.age()` 返回向下取整的秒数。内部 timestampToDate 对小于 `1e11` 的值按 Unix 秒乘 1000。不要直接把 payload timestamp 无条件当毫秒，也不要用 `age()` 去代替去重 ID。[Message 时间方法](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/message.ts)、[timestampToDate](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/pure-functions/timestamp-to-date.ts)

## 发送接缝和最小闸门

单一事件适配器可以做到：

1. 登录 + ready，核对当前账号，唯一绑定测试群。
2. 只接受 `message.room()?.id === boundRoomId`、`!message.self()`、`message.type() === types.Message.Text` 的消息；空白、系统、附件、其他群和私聊丢弃。
3. 使用账号/当前会话/群/消息 ID 组合去重，过滤启动前旧消息；排队生成普通文字答案。该规则不检查 `mentionSelf()`，不要求口令。
4. 发送前再次核对登录状态、账号和群绑定；调用 `await room.say(replyText)`，不加出站 @ 参数。
5. 接口抛错即停止/标失败；日志区分 SDK 调用成功与实际回读确认。

`room.say(text)` 会调用 `puppet.messageSendText(room.id, text, [])`。4u 的 `messageSendText(conversationId, text): Promise<void>` 仅等待 `wechat4u.sendMsg(text, conversationId)`，没有返回发出消息 ID。**不能凭 Promise resolve 虚构 messageId，也不能把调用成功描述成已通过数据库/服务器回读确认。**[Room.say](https://github.com/wechaty/wechaty/blob/fd31dffaf2af0cce2d3ad7e57ae47a50e1b41aa1/src/user-modules/room.ts)、[4u 发送实现](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/src/puppet-wechat4u.ts)

接入通过的最低实测结果：已授权小号扫码登录成功、能唯一绑定目标群、收到目标群新普通文字且过滤自己/非文字/其他群、只向该群发一条普通回复、退出后停止回复；本轮没有执行这些实测。

## 失败时的收敛出口

维护者 README 留有 UOS 支持和历史账号限制报告；它不能保证任意小号今天可登录。若真实登录返回账号不支持、风控或协议错误，应记录具体错误并停止，不降级客户端、不修改补丁、不反复扫码绕过限制。[4u 第一方 README](https://github.com/wechaty/puppet-wechat4u/blob/99c787c9c40a5701c9e7608be19278ce5effecc4/README.md)

若免费 4u 登录失败，当前免费路线还未接通。保留已完成的核心/UI及人工确认发送出口；届时再评估 TraceMemo 个人发送组件是否具备当前版本适配，而不把 Agent Hub 私聊发送冒充个人群发送。本轮按最新指令已停止 TraceMemo/native @/wechat_chatter 扩展调查，**没有在缺证据时承诺现有 TraceMemo HTTP 能直接群发文字**。
