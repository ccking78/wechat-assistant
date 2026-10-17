# 微信 UI 控件不可见时的 GitHub 接入候选

调查日期：2026-10-17（Asia/Shanghai）。本机已知状态：Windows 微信 4.1.13.65，主号、小号均仅暴露两个外壳控件。本文只做公开资料和源码调查，未安装或执行候选代码，未恢复聊天读取。

## 结论

存在更适合继续验证的项目，但没有证据支持“安装某个 Skill 就一定能解决本机问题”。Skill 只是操作说明，关键在它调用的底层程序。应优先评估**不依赖 UIA 的本地数据库读取**；另一类办法是写微信进程内存来打开 UIA，已经改变了当前只读兼容性检查的边界。OCR 可绕开控件，但用户已选择暂不采用，本次只记录备选。

| 优先级 | 项目 | 本次问题的针对性 | Skill 与适配证据 | 判断 |
|---|---|---|---|---|
| 1 | [TraceMemo](https://github.com/Wxw-Gu/TraceMemo) | 读取已连接的本地微信数据库，不靠聊天 UI 控件 | 有真实 `tracememo-reader/SKILL.md`，明确支持 Codex；Windows 指南推荐 4.1.9.57，未证明本机 4.1.13.65 | 产品完整度较高，适合先审查数据库连接依赖，再做小范围读取验证 |
| 2 | [wechat-decrypt](https://github.com/freanocank/wechat-decrypt) | 数据库解密及明文镜像查询，可绕开 UIA | 有真实 Codex Skill 和可选 stdio MCP；Windows 密钥流程涉及 Frida，未证明本机确切版本 | 开发接入较直接，但初始化与数据落盘需先审计 |
| 3 | [wechatauto-replica](https://github.com/fanyuantaier/wechatauto-replica) | 消息走数据库；可热写 Qt gate 打开 UIA | 明确记录 4.1.13.65 和“Qt 外壳 + 两节点”现象；未发现现成运行 Skill | 与症状最吻合的源码证据；数据库读取可单独评估，内存写入不能当只读探测 |

上述判断是选型推断，并非本机实测成功。热度只反映仓库关注量，不能代替兼容性验证。

## 三个主要候选的证据

### TraceMemo：最接近“直接给 Codex 读取历史消息”的现成 Skill

正式 Skill 位于 [`docs/skill/tracememo-reader/SKILL.md`](https://github.com/Wxw-Gu/TraceMemo/blob/c366dd11871d75d5f511e843605b689731759622/docs/skill/tracememo-reader/SKILL.md)，当前文档版本 1.3.0。它通过本机 HTTP API 查询会话、联系人、指定时间聊天记录与消息上下文；默认端口 6131，数据端点使用 Bearer Token。先决条件是用户已完成 TraceMemo 数据库连接，安装 Skill 本身不会取得数据库访问能力。[Reader 使用说明](https://github.com/Wxw-Gu/TraceMemo/blob/c366dd11871d75d5f511e843605b689731759622/docs/agent/reader-skill.md)

该 API 同时有发送、定时任务、写报告端点，因此不能把整个产品称为只读。我们的接入应只暴露限定会话和时间范围的查询接口，排除发送与任务修改能力。官方说明也区分本机读取与 Agent 后续是否提交云端模型。[Reader Skill 的端点和隐私边界](https://github.com/Wxw-Gu/TraceMemo/blob/main/docs/agent/reader-skill.md)

GitHub API 快照：618 Stars、177 Forks，主分支最近提交 10 月 15 日（`c366dd1`）。v2.5.1 于 10 月 15 日发布，修复 Windows 空消息问题；Windows 指南推荐版本是 4.1.9.57，文档中的部分“4.1.13”证据仅针对 macOS，不应套用到 Windows 4.1.13.65。[仓库](https://github.com/Wxw-Gu/TraceMemo) · [v2.5.1](https://github.com/Wxw-Gu/TraceMemo/releases/tag/v2.5.1)

### wechat-decrypt：较小的数据库读取 Skill

根目录有真实 [`SKILL.md`](https://github.com/freanocank/wechat-decrypt/blob/f0b3f9f95dda2d954ee3dbe1d139fb1944a5ecfd/SKILL.md)，面向本地微信数据库解密和查询，可配 Codex 与可选 MCP。GitHub API 快照为 67 Stars、34 Forks，最近提交 10 月 14 日（`f0b3f9f`）。Windows 提取流程会关闭微信，要求用户从桌面重新启动，并使用 Frida，随后维护可查询的明文镜像。README 有 4.1.12.55 的修复记录，未找到 4.1.13.65 的确切测试证据。[仓库和 Windows 文档入口](https://github.com/freanocank/wechat-decrypt/tree/f0b3f9f95dda2d954ee3dbe1d139fb1944a5ecfd)

它对“UI 控件不可见”是换数据来源，不是修复 UIA。实施前需核对 Frida 的实际行为、登录影响、密钥保存权限、明文副本范围和删除策略；不能仅把 Skill 复制进 Codex 就宣布接通。

### wechatauto-replica：确切版本和症状最匹配，但必须分开读取与内存修改

GitHub API 快照：458 Stars、132 次提交，最近提交 2026-10-10，版本 1.2.6.1；作者同时保留“入学后维护时间有限”的说明。README 明确将消息读取设为 SQLCipher 数据库路线，将 UIA/OCR 用于界面操作；9 月 12 日变更记录称测试过 4.1.13.65。[仓库及版本记录](https://github.com/fanyuantaier/wechatauto-replica/blob/62503d76a0db069171cb4e42e87090ad285db489/README.md)

源码 `uia_driver.py` 的表中列有 4.1.13.65；`_hot_activate_accessibility` 申请进程读写权限，通过 `WriteProcessMemory` 将候选 gate 字节写为 1，成功后保留，候选失败时回滚。`_wake_accessibility` 还设置系统读屏标志。**这不是仅读取窗口元数据，也不是单纯 OCR。**[固定提交源码](https://github.com/fanyuantaier/wechatauto-replica/blob/62503d76a0db069171cb4e42e87090ad285db489/wechatauto/uia_driver.py)

`WeChatDB` 有单独的数据库 API，初始化会加载或提取密钥并建立工作缓存；`WeChat()` 顶层类还创建 GUI，不应直接当成无副作用的只读入口。数据库路线仍需检查账号选择、缓存、原库读取方式与密钥权限。包要求 Python ≥3.9，包含 `uiautomation`、pywin32、cryptography、OpenCV 等，元数据标为 Beta。[数据库源码](https://github.com/fanyuantaier/wechatauto-replica/blob/62503d76a0db069171cb4e42e87090ad285db489/wechatauto/db.py) · [顶层类](https://github.com/fanyuantaier/wechatauto-replica/blob/62503d76a0db069171cb4e42e87090ad285db489/wechatauto/wx.py) · [依赖](https://github.com/fanyuantaier/wechatauto-replica/blob/62503d76a0db069171cb4e42e87090ad285db489/pyproject.toml)

## 其他搜索结果为何不直接采用

| 候选 | 公开证据 | 对本次问题的局限 |
|---|---|---|
| [WeChatAuto.SDK](https://github.com/scottfly189/WeChatAuto.SDK) | 277 Stars，10 月 16 日仍有提交；.NET / Python；UI Tree + RapidOCR；[Issue #3](https://github.com/scottfly189/WeChatAuto.SDK/issues/3) 于 10 月 12 日加入 `IsForceOpenUITree` | [ForceOpenUITree.cs](https://github.com/scottfly189/WeChatAuto.SDK/blob/29c3aba3fef58e7b2ecd2a3f805994eb8961690e/WeChatAuto4_X/WeChatAuto/Utils/ForceOpenUITree.cs) 同样写进程 gate，默认 `checkOnly=false`；未找到本机确切版本证明。不能把“混合 OCR”理解为所有读取都无需 UIA；需审查商业 API 边界 |
| [LeoMusk/wechat-rpa-bot-skill](https://github.com/LeoMusk/wechat-rpa-bot-skill) | 真实 [SKILL.md](https://github.com/LeoMusk/wechat-rpa-bot-skill/blob/cd108b07d22d2eea7873ff074a678dac37fc050f/SKILL.md)，94 Stars，7 月 6 日最近提交；声明 Windows 微信 ≥4.1.7，有拉消息、历史 API | Skill 是本地 EXE/MCP 的安装接入说明；需激活，安装器带管理员提示和三通道自启。仓库未给足底层源码或“UIA 完全不可见”成功证据；价格及确切版本须供应方确认 |
| [dingdinghzq/wechat-skill](https://github.com/dingdinghzq/wechat-skill) | 真 Codex Skill，1 Star，6 月 16 日最近提交 | 底层仍是 bundled pyweixin，换包装不能证明 UIA 问题解决；安装脚本还会清除旧 MCP 配置，不应盲装。[Skill 文件](https://github.com/dingdinghzq/wechat-skill/blob/28185e057d74d742b2b8448244e90b1b69eb5947/SKILL.md) |
| [Hello-Mr-Crab/pywechat 的 OpenClaw Skill](https://github.com/Hello-Mr-Crab/pywechat/blob/main/Skill/OpenClaw/pyweixin-rpa/SKILL.md) | 有可运行依赖检查和 UI 可见性检查 | Skill 自己要求 UIA 不可见时停止；作者说明讲述人方案已失效。[4.1+ 说明](https://github.com/Hello-Mr-Crab/pywechat/blob/main/Weixin4.0.md) |
| [cacr92/WeReply](https://github.com/cacr92/WeReply) | 9 Stars，1 月 30 日最近提交；DeepSeek 回复建议工具，写入输入框供用户发送 | [Windows Agent](https://github.com/cacr92/WeReply/blob/6a2debd152a2a8850bdb14c09a678e0c9ae5c792/platform_agents/windows/wxauto_agent.py) 导入 wxauto；仓库的 Codex Skills 为开发流程说明，未看到绕开 UIA 的聊天读取实现。`wereply/wechat-automation` 在本次 GitHub API 查询返回 404，不能当可验证仓库 |
| [yaozhwen/wechatOcr](https://github.com/yaozhwen/wechatOcr) | 1 Star、2 次提交，9 月 22 日最近提交；WGC + RapidOCR + OpenCV，可输出 JSON | 真正不靠 UIA 的可见聊天 OCR 原型，但没有现成 Skill、确切客户端版本或较广使用证据；只见屏幕，成员名/文字/顺序需核对；不自动选会话或翻历史。[截图源码](https://github.com/yaozhwen/wechatOcr/blob/b2cde637550e1406f15887cd7bc32e6f6c5716c2/wechat_ocr/capture.py) |
| [wechat-use](https://github.com/leeguooooo/wechat-use/blob/main/SKILL.md) | 真实 Skill，191 Stars；Windows 有实验版本 | 文档明确 Windows 只测试 4.0.6.17，不能用 macOS 4.1.9 兼容声明代替本机证据 |
| [WeFlow](https://github.com/hicccc77/WeFlow) | 约 15.2k Stars，提供本地 HTTP API；当前 README 指向 Alpha 继任项目 | 当前源码要求自行提供第三方原生解密组件，不能将高 Star 数当作现成数据库连接能力；本轮未验证其继任产品。[组件要求](https://github.com/hicccc77/WeFlow/blob/main/docs/third-party-components.md) |
| [wetrace-skill](https://github.com/afumu/wetrace-skill) | 真实 Skill，55 Stars；调用本机 Wetrace API | README 将“已解密数据库”和已启动的 Wetrace 服务列为前置条件，Skill 本身不解决首次获取数据库的问题；未取得本机确切版本的证据 |

另有 `wechat-ocr-native-win32`、`wechat_ocr_sdk` 等微信自带 OCR 引擎封装。它们能识别给定图片，但不等于具备会话定位、消息归属、顺序和完整历史读取能力；不可仅因名称含 WeChat OCR 就当作现成助手接入。[Node OCR 封装](https://github.com/loongj-code/wechat-ocr-native-win32) · [多语言 OCR SDK](https://github.com/MapleREHub/wechat_ocr_sdk)

## 建议的下一次验证范围

先对 TraceMemo / wechat-decrypt 的 Windows 密钥和数据库连接流程做源码审计，确定哪一个能只给当前工作台提供白名单会话的有限查询。准备好可审查的适配方案后再启用本机验证；当前聊天读取继续暂停，手动粘贴继续可用。内存 gate 修改与 OCR 各保留为独立备选，不和普通 Skill 安装一起执行。

验证成功标准应包含：本机确切版本能连接、账号明确、指定会话解析唯一、时间和发送人核对正确、重复消息不误合并、密钥不进日志或仓库、原微信数据库不修改、临时明文按已约定期限清理。公开 README 的“已适配”不能代替这些检查。
