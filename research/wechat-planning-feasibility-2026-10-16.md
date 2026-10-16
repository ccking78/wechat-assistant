# 微信助手策划：实施前的可行性闸门

核查日期：2026-10-16。仅查阅现有研究笔记及发布者公开文档；本次没有安装软件、执行第三方代码、读取微信消息、发消息或修改业务代码。此文是研究依据，不是已获确认的实施方案。

## 本轮用户已确定的条件

- 主号处理个人消息，另一个小号用作群机器人。
- 首批优先实现最容易落地的功能。
- 已购买阿里云 ECS：Ubuntu 22.04 64 位、2 vCPU、2 GiB RAM、3 Mbps、40 GiB ESSD Entry。此配置来自用户陈述，尚未登录服务器检查实际可用资源或现有业务。
- 全云或混合部署均可，优先简单、稳定；模型计划调用低成本 API。模型服务商、API 功能与可达性、具体费用上限尚未确定。

这使主号接入与小号群接入需要分别验证；小号使 Wechaty 有明确用途，但不等于 Puppet 已经可用。“易于落地”应优先按验证已通过的通道排序，而不是提前宣称主号 UI 自动化更容易。

## 决策建议

| 决策 | 当前结论 | 进入实施批次前必须明确的条件 |
| --- | --- | --- |
| 三个项目是否必须同时使用 | 不强制。CowAgent 做任务与 Skill 编排；pywechat/pyweixin 是主号桌面接入候选；Wechaty 是小号消息适配器候选。 | 用户已确认主号与小号分工，两条接入分别验证；允许已通过验证的部分先上线。 |
| 主号既有消息读取 | 是目前最大技术不确定性，尚未证明本机可用。 | 当前微信版本、实际登录账号的 UI 树、聊天控件与附件操作均需针对本机验证。 |
| 独立群机器人 | 用户已有小号用途，可用 Wechaty 设计，但还没有选定并验证当前可用的 Puppet。 | 小号加入哪些目标群；Puppet 可取得、可登录、支持所需群聊/媒体；费用与维护条件可接受。 |
| 在微信里指挥助手 | CowAgent 自带微信通道可作为候选入口；它不等于主号聊天读取接口。 | 手机客户端与入口可用性、消息/附件往返、主动通知限制需要独立验证。 |
| 本人口吻 Skill | 可独立设计为输出草稿与待确认事实的模块。 | 用户先定义适用联系人类型、语气目标与修改反馈；发送权限交给明确的程序策略。 |
| 微信与 Codex 连通 | 独立的桥接批次，需维护会话与附件状态。 | 明确可否接受桥接自建 Codex 会话，还是必须接续当前桌面聊天。后者尚无已证实的 Windows 路径。 |

以上为架构判断。依据：CowAgent 将 Skill 定义为描述工具工作流的文件，工具实现具体操作；Wechaty 本身依赖独立 Puppet 适配器；pywechat 项目已有聊天、监控与文件模块，因此不能仅为“群聊”就认定必须再引入 Wechaty。[CowAgent Skills](https://docs.cowagent.ai/skills/index)、[Wechaty Puppet](https://wechaty.js.org/docs/puppet-providers/)、[pywechat 微信 4.1+ 说明](https://github.com/Hello-Mr-Crab/pywechat/blob/main/Weixin4.0.md)

## 主号桌面接入的证据边界

主任务只读检查确认磁盘存在 **Weixin.exe 4.1.13.65**；**3.9.12.51 仅见卸载注册表记录**，不能说旧版当前可运行。未确定正在使用哪个客户端，未读取账号或消息。Windows build 26200、DisplayVersion 25H2 与 ProductName 的旧标记有差异，安装验证时按实际系统信息核对，不据此宣称精确 edition。

发布者 QuickStart 区分 `pywechat` 适配 3.9.x、`pyweixin` 适配 4.x；但同仓库 Weixin4.0.md 明确说明，讲述人开启 UI 树的方法已失效，账号间的 UI 树可见性不同。**本轮没有找到该发布者针对 4.1.13.65 的成功验证证据；“支持 4.x”不能替代该版本和该账号的实测。**[QuickStart](https://github.com/Hello-Mr-Crab/pywechat/blob/main/QuickStart.md)、[限制说明](https://github.com/Hello-Mr-Crab/pywechat/blob/main/Weixin4.0.md)

旧 issue 中关于 4.1.8/4.1.9 的成功或失败反馈，只证明环境差异存在，不能外推到 4.1.13.65；另有换设备后 UI 树可见的用户报告，但不是可重复性保证。本方案不把降级微信、修改注册表或借用他人账号作为默认前提。[issue #256](https://github.com/Hello-Mr-Crab/pywechat/issues/256)、[issue #276](https://github.com/Hello-Mr-Crab/pywechat/issues/276)

## Wechaty 与 CowAgent 的边界

Wechaty 的 Web Puppet 文档提示部分较新注册账号可能无法登录网页版，且 Web 协议有建群/邀请限制、联系人与群 ID 跨会话变化问题。PadLocal 文档列出群聊和文件能力，但需要 Token，并记载旧版本与 Wechaty 版本之间的兼容要求；这些页面不能证明现时 Token 一定可购买或能稳定登录。[Web Puppet](https://wechaty.js.org/docs/puppet-providers/wechat)、[PadLocal](https://wechaty.js.org/docs/puppet-providers/padlocal)

CowAgent 通道矩阵没有给个人微信勾选群聊支持；其自带微信入口不能作为读取所有现有私聊/群聊的证据。本轮微信详情页两次抓取超时，具体 24 小时主动推送等限制沿用前轮研究，实施前再核对。[通道矩阵](https://docs.cowagent.ai/channels/index)、[详情页](https://docs.cowagent.ai/channels/weixin)

## 最小验证与失败后路径（仅规划，尚未执行）

| 闸门 | 最小验证 | 通过标准 | 未通过时的路径 |
| --- | --- | --- | --- |
| G0 环境与账号 | 确认实际使用的微信、主号/小号分工、运行时间和桌面可用条件。 | 有明确的账号、设备和运行约束。 | 缩小首批范围，先采用手动提供文本/附件的摘要与口吻草稿。 |
| G0a 混合部署 | ECS 已确定为 Ubuntu 22.04，拟运行编排与非桌面通道；主号由 Windows 本地代理提供。验证本地桌面开机、锁屏、重新登录与断网恢复行为。 | 主号可用时段、云端识别其离线的行为、恢复后处理规则明确。 | 本地不可用时保留云端已采集数据的处理与助手对话；不承诺继续收取或发送主号消息。未来若改云 Windows 桌面，另验 RDP 断开后的稳定性。 |
| G1 UI 可读取 | 经方案确认后，只在用户指定测试会话检查结构与预置测试内容。 | 能识别正确会话、发送方、正文及顺序；不依赖猜测窗口或坐标。 | 记录不支持。可另行评估 OCR 原型，但它是新增开发与测试工作，不承诺等价于 pyweixin。 |
| G2 连续接收 | 指定测试会话提供少量带编号的测试消息，覆盖重启与重复事件。 | 每条只入库一次、无错会话；断线区间明确标识。 | 采用手动触发读取；不承诺全量连续捕获或离线补齐。 |
| G3 文本与附件往返 | 仅向明确授权的测试联系人/群测试文字和代表性附件。 | 实际收件人正确，文件内容校验一致，失败可追踪。 | 保留草稿/文件到本机，由用户手动发送。 |
| G4 Wechaty Puppet | 使用独立测试账号验证登录、@、群事件、文件与恢复。 | 选定适配器、版本、费用、稳定性观察结果。 | 延后 Wechaty；若 G1 通过，可用桌面接入处理该账号能看到的群，或将独立群机器人列为未支持。 |
| G5 Codex 桥接 | 创建受控任务、上传测试附件、返回产物、重启续聊。 | 任务/文件可追踪，同一消息不重复执行，所需恢复语义通过。 | 保留独立助手会话；当前桌面会话连续性不作承诺。 |

G1–G5 均属于后续实施验证，需要用户先确认方案后分批进行。策划阶段不以文档阅读代替实测。“95% 把握”应理解为需求清晰、主要依赖有验证办法和失败出口，而不是当前已经证明运行成功率达 95%。

## 应向用户澄清的关键问题

账号分工、首批优先顺序、ECS 系统配置和可接受混合部署均已确认，不重复询问。低成本 API 为方向，服务商、可达性与具体月度限额仍未知。

第二轮按答案再问：需要近期新增消息还是历史回溯、多大范围；回复是草稿、逐条确认还是指定联系人自动发；模型数据处理偏好和月度费用范围；微信端是否必须延续当前 Codex 桌面聊天，或独立持久会话足够。已有微信版本可自行只读核对的部分不重复让用户手填；此时不需要用户提供口吻样本。

## ECS 部署新增的关键限制

pywechat 的 QuickStart 只列 Windows 10/11 64 位，没有提供 Windows Server 已通过兼容测试的承诺。本轮也没有找到 pywechat 发布者验证“阿里云 ECS + Windows Server + 微信 4.1.13.65 + RDP 断开后仍完整运行”的证据。不能将能安装微信视为完整无人值守接入已可用。[环境要求](https://github.com/Hello-Mr-Crab/pywechat/blob/main/QuickStart.md)

pywechat issue #144 有锁屏读取失败报告，维护者说明常规 UI 自动化受锁屏限制；讨论没有给出本项目已完成且可复用的锁屏修复。其底层 pywinauto 官方远程执行指南明确指出：默认 RDP 最小化可能失去活动桌面，断开会锁定桌面；鼠标/键盘输入、焦点操作受影响。该指南同时列出少数应用可能使用的静默方法，因此不能把结论夸大为“任何 UIA 方法都绝对无法锁屏运行”。**对本项目应采用的结论是：pywechat 整套读取/导航/发文件工作流尚未证实可在锁屏或默认 RDP 断开状态运行。**[pywechat issue #144](https://github.com/Hello-Mr-Crab/pywechat/issues/144)、[pywinauto Remote Execution Guide](https://pywinauto.readthedocs.io/en/latest/remote_execution.html)

同指南列有保持活动桌面的远程方式与交互会话启动要求，这些只能作为未来改用云 Windows 桌面时的验证方向；本轮不配置远程工具、不改锁屏策略、不启动自动登录。已购 ECS 是 Linux，拟部署 CowAgent 等非 Windows 桌面模块；pyweixin 留在 Windows 本地代理，仍须满足 UI 可见性要求。[pywinauto 远程执行](https://pywinauto.readthedocs.io/en/latest/remote_execution.html)、[pywechat 环境要求](https://github.com/Hello-Mr-Crab/pywechat/blob/main/QuickStart.md)

## 2 GiB ECS 的精简部署审查

建议的起点是单个轻量 CowAgent 服务、外部模型 API、少量消息路由代码，以及本机磁盘上的 SQLite/文件。此为待测部署设计，**未发现发布者给出可据以保证该组合性能的 2 GiB 最低配置或并发指标**。CowAgent 手动安装文档允许只安装核心依赖并按需增加可选依赖，支持服务器运行；自定义模型文档支持外部 OpenAI-compatible API。[手动部署](https://docs.cowagent.ai/guide/manual-install)、[外部模型配置](https://docs.cowagent.ai/models/custom)

SQLite 用于我们新增的消息去重、任务状态和发送记录，不能据此宣称 CowAgent 的全部内部存储都采用同一个 SQLite 库。数据库留在 ECS 本机；Windows 代理通过应用接口提交事件，不跨网络共享和直接写同一个数据库文件。SQLite 官方说明支持这类应用服务器本地存储，但每个库同时只有一个写入者，因而写入短事务及排队需要纳入实现。[SQLite 适用范围](https://www.sqlite.org/whentouse.html)

| 模块 | 起步位置与取舍 | 依据与尚待验证 |
| --- | --- | --- |
| CowAgent、外部 API、轻量状态存储 | ECS，按需开功能，先以单个执行中的任务加排队验证。 | 外部 API 不在 ECS 上加载该聊天模型；实际空闲、峰值内存和失败恢复要测，不给未经测量的吞吐保证。 |
| 主号 pyweixin | 本地 Windows 交互桌面，主动建立到云端的受认证连接。 | Ubuntu 不符合 pywechat 的 Windows 要求；本地离线/锁屏时主号接入应明确标记暂停。通信方式是设计建议，尚未实现。 |
| 小号 Wechaty | Puppet 选定后再决定是否与 CowAgent 同机。 | 有的 Puppet 带 Web 浏览器，有的依赖外部服务；依赖和资源随 Puppet 改变，当前不能估算固定成本。 |
| 浏览器自动化 | 起步不常驻 Chromium，不并行多浏览器任务；需要后单独测。 | CowAgent 将浏览器列为可选重依赖，并提供 web_fetch 作为较轻的网页获取路径。文档约 300 MB 指依赖体积，**不是运行内存保证**。[浏览器文档](https://docs.cowagent.ai/tools/browser) |
| 本地模型/本地 rerank | 起步不在 ECS 部署聊天模型或本地重排模型；使用外部 API，检索先从必要功能开始。 | CowAgent 的本地 rerank 需 sentence-transformers 和本地 cross-encoder，默认关闭；关闭可避免额外模型加载。此为控制 2 GiB 共用资源的设计判断，不是断言任何小模型均无法运行。[记忆文档](https://docs.cowagent.ai/memory/index) |
| Codex worker、构建、OCR、批量转换 | worker 位置待定；不把浏览器、多任务构建、批量 OCR/音视频转换同时塞入初始 ECS 服务。 | 这些任务资源取决于具体工具与输入，当前无性能测量。先和消息服务隔离队列、限制并发，再按实际任务峰值决定位置。 |

40 GiB 磁盘还承载系统和现有软件，尚未知剩余空间。附件缓存、日志和备份需要明确保留期限和体积上限；3 Mbps 带宽下的大附件体验也应以代表性文件实测，不承诺实时大文件传输。首次获批实施时的验收应同时记录 ECS 现有业务、可用内存/磁盘、启动峰值、一次摘要峰值、附件往返，以及进程重启后的任务恢复。

当前最容易遗漏的部署决策只有三项：① Windows 代理可工作的时段以及离线期间是否只排队、何时作废待发草稿；② ECS 的地域和已部署业务，所选模型 API/Puppet 是否可直连；③ Codex worker 放本地还是云端，以及用户所需文件的归属和留存位置。这些先决定，再选具体服务配置。

## 实施设计约束

这些为建议而非库原生保证：一个会话只由一个接入模块负责收发；记录来源账号与会话 ID，过滤自己发出的事件并防重复；小号群聊知识与主号私人上下文分开；Skill 产出草稿，程序负责选择收件人、发送策略和状态。计划应标清哪些功能已由框架提供、哪些需编写适配层、哪些仍待兼容性验证。
