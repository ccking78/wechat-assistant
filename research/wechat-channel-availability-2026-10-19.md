> 历史记录：2026-10-19 用户已取消微信机器人/回复/Codex 入口，本项目仅保留群消息摘要。下文规划和接入建议已失效，不作为当前操作指引。当前状态见 README 与 docs/summary-only.md。

# 微信群机器人：运营渠道与本地替代可用性（2026-10-19）

核查日期：2026-10-19，Asia/Shanghai。本轮承接 [群机器人接入笔记](wechat-group-bot-connectivity-2026-10-19.md)，只核查第一方运营入口、公开价格/试用、当前微信 4.1.15.13 的接入条件及最多两个本地替代。没有注册、登录供应商、联系任何人、安装包、启动微信、扫码、购买、读取私人消息或发送消息。本文不包含私人账号、群名或主机地址。

版本口径：4.1.15.13 沿用上轮已核验记录。本轮进程检查未发现运行中的微信，未重新核验安装文件版本或 UIA；下文涉及该版本的兼容要求不代表本轮完成了客户端实测。已恢复项目工作台，验证机器人 `enabled=false`、`channel_connected=false`，未启动迹忆或微信，未新增模型调用费用。

## 可行动结论

**目前仍不能选定满足“本机当前微信版本 + 原生准确 @自己 + 群文字回复”的服务，也没有查证到应付款项。** 这表示公开证据不足，不表示这些服务已永久停服。

| 目标 | 本轮结果 | 今天可采取的最短下一步 |
| --- | --- | --- |
| PadLocal | 官方试用站入口仍不可达；未核实新注册、Token 发放、当前套餐或试用履约。 | 需要供应商可访问的新入口、有效试用 Token 或具名报价与支持范围；在这些信息出现前不下单、不宣称接通。 |
| Paimon | Wechaty 官方说明页和提供者 GitHub 主页可达；未找到可实际核验的自助发 Token/结算入口、当前价表或提供方近期可交付确认。 | 需要有效运营入口/Token及现行价格与协议说明；保留适配接口，真实自动回复仍关闭。 |
| 本地候选 1：wxauto4 / wxautox4 | 免费版官方兼容上限为 4.1.8.107；Plus 近期仍发布，但依赖 UIA，未查证原生入站 @ 列表，未登录购买页无有效报价。 | 不为本机当前 4.1.15.13 购买或启用。须先取得该版本的可复核 UIA 与 @ 证据。 |
| 本地候选 2：wechatauto-replica | 近期维护、读库与混合 GUI 发送公开实现存在；源码提供原始 source 读取接缝，但未实现或证明 native @ 解析。 | 只能作为需额外验证/开发的候选。缺少原生 @ 对照证据时 fail closed，不能算已具备可用渠道。 |

本轮已经收敛到上述两个本地候选，不再扩展第三个。下一项真正能改变接入结论的材料，是**有效服务 Token/现行报价**，或**当前版本受控样本中原生 @ 标识及其准确映射证明**；普通昵称触发、能打开项目主页、包能下载、历史试用说明都不能替代这些证据。

## PadLocal：网页不可达的边界

Wechaty 官方仍把 PadLocal 试用入口指向 `pad-local.com`，历史说明仍写 7 天试用。该页面可作为入口出处，不作为今天能发 Token 的承诺。[官方 PadLocal 服务页](https://wechaty.js.org/docs/puppet-services/padlocal/)、[官方 Token 页](https://wechaty.js.org/docs/puppet-services/tokens/)

本轮重复只读访问结果：

- 网页工具打开 HTTPS 入口返回不可访问；从官方 Token 页点击同一入口，返回 `502 Bad Gateway`。
- 根代理在本机 in-app browser 打开同一 HTTPS 官网，得到 `net::ERR_CONNECTION_CLOSED`（本轮本机观察，经根代理报告）。
- 本轮另用只读 HTTP 请求复核：HTTP 请求报发送错误，HTTPS 请求报 SSL 连接无法建立；没有取得网页内容。
- 没有进入注册/登录/结算流程，没有获得任何套餐价格或新 Token 发放证明。

这些结果只说明本轮访问路径未能取得服务页面，可能涉及站点、链路或访问策略；**不能据此断言永久停服**。既有适配器中的 `raw.atList` 实现与当前服务可购买性是两个不同问题。其公开源代码证明群 @ 接缝，但不证明此账号今天可登录。[PadLocal 1.20.1 的原生 atList 映射](https://github.com/wechaty/puppet-padlocal/blob/fe1c768e4955f5845e04e1bf484aa18c0b5cfbd4/src/padlocal/schema-mapper/message/message-parser-room.ts)

PadLocal 使用 Pad 协议服务；本机 Windows 微信 4.1.15.13 版本号本身不能决定它是否兼容，也不能替代供应商对账号准入、并行设备登录、Token 与原生 @ 支持的确认。目前这些当前条件均未核实。

## Paimon：文档可达，运营交付未确认

本轮可打开的第一方入口是 [Wechaty Paimon 文档](https://wechaty.js.org/docs/puppet-services/paimon/) 与其链接的 [提供者 zpaimon 主页](https://github.com/zpaimon)。文档仍保留 7 天试用和旧微信联系人；示例仍为 Wechaty `^0.68`，ToS/Privacy/SLA 标为待补，没有现行套餐价表。Token 总页中的 Paimon “Register here” 本轮呈现为无可点击注册链接的文字。[官方 Token 页](https://wechaty.js.org/docs/puppet-services/tokens/)

为区分提供方证据与申请人的期待，本轮还检查了官方支持仓库的两个 issue：

- [#744（2026-03-09 更新）](https://github.com/wechaty/puppet-supports/issues/744)：申请人报告旧联系人不可用并询问当前渠道；GitHub API 本轮显示 open、comments=0。
- [#771（2026-06-19 创建）](https://github.com/wechaty/puppet-supports/issues/771)：申请试用 Token；本轮 [comments API](https://api.github.com/repos/wechaty/puppet-supports/issues/771/comments) 返回空数组。

issue 位于第一方项目内，但上述正文是第三方用户提交，**不是供应商声明**；没有公开回复不能证明所有渠道都失效，也不能证明能够开通。当前可确认的只有文档存在、有人申请过，不能从 issue 标题、分配人或标签推导“2026 年试用仍交付”。没有联系提供者，也没有尝试旧联系人或注册。

**价格：未查证；当前 7 天试用是否可领取：未查证；Windows 4.1.15.13/该小号的个人群 native @：未查证。** 不引用旧文章月费/年费，不估计价格。

## 本地候选 1：wxauto4 / wxautox4

### 可确认的维护、版本和购买入口

本轮直接读取 PyPI JSON 元数据：

| 包 | 当前发布版本 | 最新文件上传日期 UTC | 元数据要求 |
| --- | --- | --- | --- |
| wxauto4 | 41.1.7 | 2026-09-01 | Python `>=3.9,<3.14`；有 cp39–cp313 的 Windows amd64 wheel。 |
| wxautox4 | 41.2.1 | 2026-09-23 | Python `>=3.9,<3.14`；有 cp39–cp313 的 Windows amd64 wheel。 |

来源：[wxauto4 PyPI 元数据](https://pypi.org/pypi/wxauto4/json)、[wxautox4 PyPI 元数据](https://pypi.org/pypi/wxautox4/json)。当前 [cluic/wxauto4 README](https://github.com/cluic/wxauto4/blob/main/README.md) 只写停止更新；这与 PyPI 仍发布并存，不能只看其中一个就推定能力。

[现行官方安装文档](https://docs.wxauto.org/docs/install.html) 明确：免费版最新支持到微信 **4.1.8.107**，Plus 以 `wxautox4` 安装并要求激活。文档对免费 Python 支持写 3.9–3.12，和当前 PyPI 含 cp313 wheel 不完全一致；这不是本任务的主要障碍，主要障碍是本机微信版本超出免费版列明上限。

[官方购买页](https://wxauto.org/purchase) 本轮可打开，但匿名抓取只出现套餐/服务区的空框架和订单 `¥0.00`。**这是未选服务的订单总计，不能当作激活码免费或有效套餐价。** 官方引导在 Du'sAPI 注册并登录后购买；本轮没有注册/登录，因此没有取得可核验报价，也没有核实免费试用。[获取激活码说明](https://docs.wxauto.org/docs/install.html)

授权期限能核实：FAQ 写激活码一年内可激活、激活后提供一年更新，过期后已获取版本可继续用；一个激活码对应一台电脑，不可解绑。不能据此补造价格或认为未来客户端都持续兼容。[官方 FAQ](https://docs.wxauto.org/docs/issues.html)

### 为什么尚不符合本机精确 @ 要求

官方明确产品基于 Windows UI Automation；本机先前观测到主窗口仅两个节点，当前未做新的本机 UI 探测，问题仍未排除。通用“微信 4.1”兼容范围或另一个项目的 README 不能证明 4.1.15.13 在此设备上可用。[官方技术边界](https://docs.wxauto.org/)

公开 Message 文档给出 `attr`、`type`、`info`、`sender`、`content`；`id` 是切换界面会改变的 UI ID，hash 也可能重复。未列出原生入站 `atuserlist`、原生 mention IDs 或可对照 wxid 的 `is_at_self` 保证。文档中的 `quote(..., at=...)` 是**出站 @ 参数**，不能当成接收入站原生 @ 的证据。`chat_info()` 示例也主要返回群类型/群名，而非稳定群 ID。[官方 Message 文档](https://docs.wxauto.org/docs/class/Message.html)

群文字发送和监听本身有公开接口/示例，例如 `AddListenChat`、`chat.SendMsg()`，但不足以完成严格 @ 闸门。[官方示例](https://docs.wxauto.org/docs/example.html)

本轮没有查证到一项由 wxauto 第一方明确支持、对**当前微信精确版本**有效且不需修改进程内存/降低安全措施的 UIA 恢复开关。普通 Windows UIAccess/屏幕阅读器说明不能自动升级为本机微信支持证据；未尝试任何开关或权限改变。

## 本地候选 2：wechatauto-replica

### 当前维护与微信版本证据

第一方仓库 [fanyuantaier/wechatauto-replica](https://github.com/fanyuantaier/wechatauto-replica) 本轮 API 显示未归档、最近推送 2026-10-17；快照为 `d322c4a9b1124228820bab363e5676016f188fc6`。PyPI 当前 `1.2.7.0`，wheel 于 2026-10-17 12:46:59 UTC 上传，要求 Python `>=3.9`。[PyPI 元数据](https://pypi.org/pypi/wechatauto-replica/json)、[项目元数据](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/pyproject.toml)

维护者 README 记录 Windows 10/11、Python 3.12 验证、微信 4.1.12+，包含 4.1.15.13 上的适配记录及 1.2.7.0 对 4.1.15.53 的记录；这是**作者设备上的第一方自报验证**，尚不是本机测试结果。README 同时说作者开学后维护时间有限。[固定快照 README](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/README.md)

其架构与空 UIA 树的问题相关：读取通过本地数据库解密，发送使用 UIA/OCR 混合驱动；`Chat.SendMsg()` 和 DB listener 有实现。[wx.py](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/wechatauto/wx.py)、[db.py](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/wechatauto/db.py)

但其默认 GUI 路径还会尝试热激活微信 Qt 无障碍 gate，涉及写入 Weixin.dll 所在进程内存。这不能描述为普通只读 UI 检查；本轮没有执行，不能因为它声称能恢复树就直接安装/实例化或宣布安全兼容。其数据库路径亦会从微信进程读取数据库密钥并生成解密缓存，与本轮“不访问私人数据/凭据”的边界不同。[README 架构说明](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/README.md)、[accessibility.py](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/wechatauto/accessibility.py)

### 源码中的真实 @ 缺口

核查当前源码得到以下具体边界：

1. `db.py` 的 `get_message_row(user, local_id, local_type=None, shard=None)` 能返回数据库原始 `source`、`packed_info`、`compress_content`、`sender_username` 和 `shard`。这是可能保留原生元数据的接缝，**不是已证实 source 一定含 atuserlist**。
2. 通常监听路径 `_msg_row_to_dict()` 输出消息内容、发送者、时间、分片等，不带原始 `source`。`wx.py::_db_row_to_message()` 也没有将 native @ 列表传入消息对象。
3. 所检查的 db.py、wx.py 未出现 `atuserlist`、`mention`、`is_at` 或 `at_list` 的解析/精确 @ 自己判定。出站 `SendMsg(..., at=...)` 存在也不能补齐入站证据。

以上均可在 [db.py 固定快照](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/wechatauto/db.py) 和 [wx.py 固定快照](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/wechatauto/wx.py) 复核。项目有群/账号 username 的读取能力，但严格 @ 适配仍需要源码/样本证明以及分片正确定位；不能用昵称、发送人 wxid 或“文本含 @”代替。

费用边界：当前包声明 Apache-2.0，并公开发布源码/安装包；未发现必须付费激活的声明，也没有付费服务或支持价表。只能称源码包公开可用，不能承诺维护支持免费、运行环境无成本或直接满足本任务。[pyproject.toml](https://github.com/fanyuantaier/wechatauto-replica/blob/d322c4a9b1124228820bab363e5676016f188fc6/pyproject.toml)

## 已排除项与停止条件

WeChatFerry 官方仓库本轮 API 明确 `archived=true`，最后推送 2026-07-10。README 最新路线仍记为 v39.5.2、上一适配说明为微信 3.9.12.51，没有当前 4.1.15.13 适配证据，不符合“仍维护且支持当前版本”候选条件，不继续展开。[官方仓库元数据](https://api.github.com/repos/lich0821/WeChatFerry)、[官方 README](https://github.com/lich0821/WeChatFerry/blob/master/README.MD)

“WxDat”本轮未定位到可确认归属、具备当前微信机器人群收发能力的第一方项目；不将同名天气工具或 dat 图片解密项目混入候选。

最短后续决策保持明确：

- 没有现行服务入口/有效 Token/报价时，不以历史试用或空订单总计推动付款。
- 没有当前版本的原生 @ ID 证据时，自动回复保持关闭；不放宽成昵称匹配。
- 若以后取得 native @ 样本，先验真 @自己、@别人、手打同名、重名成员、@所有人、自发消息、非目标群、重连去重和稳定群绑定；通过后才能把渠道标为可用。
- 公开证据不足的阻塞现在已明确，不继续发散搜索或把本地核心/UI完成误报为微信端到端接通。

## 可审阅的人工询价/试用请求稿（未发送）

收件入口：**help@wxauto.org**。出处为 [wxauto 官方文档首页](https://docs.wxauto.org/) 的“遇到问题”以及 [官方 FAQ](https://docs.wxauto.org/docs/issues.html) 的激活码支持联系方式。这里只核实其为网站公布的支持邮箱，没有发送邮件或验证投递成功。

主题：咨询 wxautox4 对微信 4.1.15.13 的兼容、真 @ 识别及试用授权

```text
您好，

我计划在本人 Windows 设备和已登录的个人微信账号上，做一个仅对预先选定群聊中真正 @自己的消息进行普通文字回复的本地辅助程序。当前微信 PC 版本是 4.1.15.13，现有 UIA 检查只看到主窗口两个节点。

购买前想确认：

1. 当前哪个 wxautox4 版本明确支持微信 4.1.15.13？上述空 UIA 树是否可在不降低系统安全、不修改微信进程内存的条件下解决？有无该精确版本的验证步骤或支持说明？
2. 是否提供能区分“群里真正选择了 @我”和“手打相同 @昵称文字”的入站事件字段/方法？能否排除同名成员和 @所有人？请提供字段/方法名、证据来源和最小示例；仅按文字或昵称匹配不能满足需求。
3. 是否有可用试用以先验证以上两点？请告知当前单台设备授权价格、付款及更新周期、到期后可用范围，以及更换电脑/重装系统时的激活和迁移限制。

谢谢。
```

这是待人工选择是否发送的具体稿件，不含真实群名、账号标识、凭据或主机地址。取得回复后只依据可核验的版本/字段/试用与报价更新本笔记；没有自动授权后续购买或运行。
