# TraceMemo 2.5.1 发布包聚焦静态审查（2026-10-17）

## 范围与结论

本次只读取已安装的 `F:/ChatGPT/work/wechat-assistant/apps/TraceMemo/resources/app.asar`，不执行包内代码、不连接微信进程、不读取任何实际聊天、不改变设置。任务给定的官方安装包 SHA-256 为 `8bf173341ea7bb1fcbdbfa67eb8f84500d61fa4a17dc720725db1fc94393735d`；实际 ASAR SHA-256 为 `33f35c4eaaa65aa2936a1b86846190224c6ac8ec4a27e88d62f1b3e61e3eb9cd`。本文行号指 ASAR 成员中的 UTF-8 文本行号，不是 GitHub 标签源码行号。

**不能按原方案直接连接数据库，并声称“只有点击时才读取白名单会话”。** 发布包连接后会自动监听数据库变更；收到任意会话变更后，会回读该会话的小时间窗口消息。连接时还预热最近会话 1 条消息。没有在本次检查的设置、主进程 IPC 和 HTTP 路由中找到可保留数据库查询、同时关闭这个消息监听器的官方开关。

这是静态代码推断；没有实际触发连接或观察运行中的回读。没有证据证明连接时全量读取全部历史，也不能将小窗口回读描述为全量历史采集。应用的缓存保留机制与本项目的原始消息 30 天过期要求不同，不能把本项目的清理保证套用于 TraceMemo 自身。

## REA 证据与覆盖限制

- 初始清单/manifest 分析父证据：`ev_59084334fb9305bdcff2e665a3521c485358bcfcb7e6a3478d9a76387baa51bf`，摘要视图：`ev_c582826a5c91cf720f615c0b1cab43ea8947ffd46cf56375cb558f46a1d6a376`。
- 主进程与 preload 分析父证据：`ev_db3a8e0aebf73a1e65c6044951c38b30144eaf0352dbbc245b0155ef60808ab8`，摘要视图：`ev_c2b775be89434d737255bcc480d6ac5344c88880bd095e804493dcc83414983f`。
- 精确选择 `out/main/index.js`、`out/preload/index.js`，读取 1,463,000 字节、解析 2 个 JavaScript 文件，parse failures 为 0。图受每文件 12,000 / 总计 15,000 semantic node 上限影响，覆盖为 partial；另有 3,815 个清单文件未纳入这次语义分析。不能将图中未出现的调用视为不存在。
- 对下面明确列出的相关主进程代码以及 `out/main/chunks/group-report-service-DZw619Fy.js`、`out/main/chunks/query-agent-service-CZgKm6Yw.js`，通过 ASAR 头部目录和偏移以纯文本逐段复核，未运行 JavaScript。第三方原生 DLL 实现不在本次审查范围。

## 自动读取与白名单

| 事实 | 发布包位置 | 影响 |
|---|---|---|
| `db:init` 创建 `MessageListenerService(wcdb4Client)` | `out/main/index.js:34280` | 构造没有传入会话白名单 |
| 连接后无条件调用 `wcdb4Client.startMonitor(...)`；事件送入 `messageListener.handleNativeChange(event)` | 同上 34346–34358 | 与工作台是否点击读取无关 |
| 连接后取 `sessions[0]` 并 `getMessagesAsync(...,{limit:1})` 预热 | 同上 34359–34361 | 可能触及未授权的最近会话 |
| v2 变更事件把 `sessionId` 放入待回读集合；legacy v1 取最近活跃会话 | 同上 20645–20689 | 没有看到白名单检查，关闭自动化规则不能阻止回读 |
| 回读范围为当前时间前 30 秒、后 2 秒，每会话上限 50 条；事件合并 120 ms | 同上 20559–20564、20705–20725 | 有界回读，不是全历史扫描，但仍是后台读取 |
| 去重 Map 保留键为会话 ID＋本地消息 ID，TTL 5 分钟，上限 5,000 条 | 同上 20563–20564、20766 起 | 去重 TTL 不是消息正文的 30 天删除策略 |
| 底层客户端确实有 `stopMonitor()`，但主进程未暴露独立关闭消息监控的 IPC/HTTP；`db:disconnect` 默认关闭数据库 | chunk `group-report-service-DZw619Fy.js:665–714`；主进程 35554–35560 | 可停止连接，不能据此声称官方 GUI 已有按需只读模式 |
| `group-exit-monitor:setEnabled` 仅关闭退群监控；默认设置无消息监听关闭项 | 主进程 698–723、34773–34774 | 不可混同为关闭数据库消息监听 |

本次有界负向检查：主进程全文中的 `stopMonitor`、monitor/enable 组合、默认设置、已注册 IPC 与路由。不能据此证明其他未审查组件绝无替代接入方式。

## 缓存、保留与原生边界

- `db:getContacts` 无筛选时将通讯录写入 bootstrap 缓存（主进程 34652–34657）。底层 `listContactsAsync(filter)` 先加载会话和联系人身份，再在内存过滤（chunk `group-report-service-DZw619Fy.js:4857–4866`）。因此联系人查询的返回过滤不等于底层只读取两个联系人。
- `db:getMessages` 和 `db:getMessagesAround` 会保存明文消息缓存（主进程 34677–34685、34720–34733）。缓存目录是 `userData/cache/bootstrap/<平台-账号目录摘要>/messages/*.json`，每时间桶保留最近 120 条（18596–18606、19009–19028）。全盘上限 768 个消息桶和 768 个群快照，内存各 32 个（18574–18580），淘汰按文件修改时间排序后超数量删除（18750–18763），读取缓存不检查 30 天 TTL（18679–18705）。单纯设置本项目 30 天清理不会清掉这份缓存。
- `/query/messages` 直接调用 `listMessagesAsync`，本段没有调用上述 `saveCachedMessages`；不能因此断言整个应用不存在其他明文派生存储、GUI 读取、Knowledge 索引或原生缓存。全文审查范围外的调用仍未知。
- `recallProtectionEnabled` 默认 false，加载设置还强制将旧有 recallProtection 配置改回 false（主进程 698–708、760–762）。连接流程仍调用 `reconcileMsgInsertRulesOnStart` 和 `cleanupLegacyRecallResidueOnStart`（34303–34304）；其名称不足以证明纯读取或无原生写入，若准备连接，应另行审查这两条调用及原生库。

## Windows 密钥获取

- `KeyService` 用 Koffi 加载外部 `key/win32/<架构>/wx_key.dll`（主进程 3338–3348、3394–3411）；包装层注册 `InitializeHook(targetPid)`、`PollKeyData`、`GetStatusMessage`、`CleanupHook`、`GetLastErrorMsg`。
- `autoGetDbKey` 找到微信 PID 后调用 `InitializeHook(pid)`，循环轮询密钥，finally 调用 `CleanupHook`（3799–3839）。**它确实使用 Hook，不能描述为仅靠窗口读取或纯数据库文件读取。** JS 包装无法证明 Hook 具体注入或内存修改范围，DLL 本体未审查。
- 成功密钥返回给调用方；包装层日志打印 keyLength / 成功状态，没有在所查成功分支直接打印密钥（34237、3559–3564、3838–3839）。但来自 DLL 的状态文本被直接加入 `logs` 并转发回调（3566–3577），原生实现是否在状态或自身日志中泄露密钥未知。
- 保存数据库密钥使用 Electron `safeStorage.encryptString`；目录 `userData/database-keys/<账号路径SHA-256>.bin`，安全存储不可用则失败（2307–2410）。这不代表取得密钥的进程内存中从未出现明文，也不代表聊天缓存加密。
- 本 ASAR 清单不包含可据以验证 `wx_key.dll` 实现的 C/C++ 源码；没有核实 DLL 与公开源码或可复现构建的一致性。本次不获取密钥、不调用 Hook、不要求关闭安全软件。

## 适合工作台的 HTTP 读取接口

默认地址为 `http://127.0.0.1:6131`（主进程 700–702）。所有非 `/api/v1/health` 端点均要求 `Authorization: Bearer <token>`（17790–17795）。Token 是 32 随机字节的 43 字符 base64url，保存在 `userData/local-api-token.bin` 并使用 Electron safeStorage（chunk `query-agent-service-CZgKm6Yw.js:191–281`）。官方 GUI IPC 提供 reveal/copy/rotate（主进程 35563–35580）；本项目应让用户通过设置输入 Token 并保存至 Windows 凭据库，不扫描解密其他应用的秘密文件。

| 端点 | 实际 schema / 注意点 |
|---|---|
| `GET /api/v1/health` | `{ok,ready,service:"TraceMemo Reader",version,skill:{name,version,available},timestamp}`；没有账号身份（17126–17139） |
| `GET /api/v1/contact?filter=<文本>&type=user或group` | `{count,contacts:[{m_nsUsrName,m_nsNickName,md5,type,remark?,wechatNickname?,alias?,wechatId?,wxid?,...}]}`（17169–17177；group-report chunk 4796–4810） |
| `GET /api/v1/resolve?q=<文本或ID>` | 单个上述 contact 对象；传统 resolveMd5 采用 find，先精确、再部分匹配，可能悄悄选中重名的第一个；不适合作为白名单自动确认依据（17242–17248；group-report chunk 5351–5363） |
| `GET /api/v1/chatlog` | `talker` 必须；可选 time/startTime/endTime；无 limit 参数；可能读取整个指定会话范围（17197–17232），首版不选此接口 |
| `POST /api/v1/query/messages` | 可按已核验 conversationId 精确限定会话；详见下面；返回上限 200，不等于底层读取上限 |

已观察到的请求形状（纯示例，无真实 ID）：

```json
{
  "scope": {"kind": "conversation", "conversationId": "已核验的联系人md5"},
  "timeRange": {"kind": "absolute", "startTime": 0, "endTime": 1},
  "direction": "any",
  "messageTypes": ["text"],
  "order": "desc",
  "limit": 20,
  "excludeSystem": true
}
```

`timeRange.absolute` 的 startTime/endTime 为 Unix 秒；返回 `message.timestamp` 为毫秒。示例时间 0～1 只说明字段，不代表应查询该范围。精确 `scope` 会在联系人列表中按 md5 查找，可省略模糊的 `target.query`（14451–14501）。**14504 先读取该会话整个时间范围，14507 才排序/过滤/slice(limit)**；因此应限定很小的明确时间窗，不能把 limit=20 理解为底层只接触 20 条。

响应（主进程 14508–14513、14337–14361）：

```text
status: completed
target: {displayName,type}
query: {direction,messageTypes,order,limit,excludeSystem,resolvedTimeRange}
coverage: {state:complete}
returnedCount: number
messages: [{messageRef,timestamp,datetime,sender,direction,messageType,sourceKind,text?,attachment?,...}]
scope: {kind,conversationCount,displayName?,conversationType?}
```

错误状态包括 `contact_not_found`(404)、`ambiguous_contact`(409)、`knowledge_unavailable`(503)、`busy`(429)、`retrieval_incomplete`(206)，其他 400（17463–17505）。不得把 `coverage.state=complete` 解释为微信完整历史已验证；它只是此接口对请求处理的返回值。

## 账号身份与后续实施门槛

在审查的 HTTP route 表、query 消息响应与 health 中，没有发现可信的当前数据库账号 wxid/accountRoot 返回项。主进程 **GUI IPC** `settings:getSelf` 返回 `{ready:true,info:{wxid,nickname,avatar,accountRoot}}`（35503–35508；group-report chunk 5365–5404），但这不是现成 HTTP 接口；不要为获取身份而调用发送能力探测端点，后者可能访问 Hook 服务。

因此，连接前至少须处理：① 自动后台消息回读与按需白名单约定的冲突；② TraceMemo 自身明文缓存无 30 天保证；③ Windows 密钥 Hook 的实际机制仍未知；④ HTTP 账号身份无法可靠核验的切换账号隔离问题。可以先完成本项目禁用状态下的适配器、Token 设置、health 兼容性检查和合成数据测试，不能据此启用实际消息读取或宣称已读通。
