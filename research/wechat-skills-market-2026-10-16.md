# 微信助手：GitHub 与 Skill 市场调研

核查日期：2026-10-16（Asia/Shanghai）。只读检索；未安装技能、运行第三方脚本、读取微信数据或发送消息。Star、下载量与安装量为本次页面快照，随时间变化，不代表稳定性或安全保证。

## 结论

已有值得选型的项目。应先区分两种用途：一是**在微信里与一个 AI 助手单独聊天**；二是**读取、整理和回复自己现有的好友或群聊**。官方微信 Bot 通道的资料只能支持前一类，不能据此承诺接管全部现有聊天。OpenClaw 官方文档明确说明腾讯微信插件只声明私聊能力。[OpenClaw 微信通道文档](https://docs.openclaw.ai/channels/wechat)

## GitHub 候选

| 项目 | 本次认可度与维护证据 | 能力与判断 |
| --- | --- | --- |
| [CowAgent，原 chatgpt-on-wechat](https://github.com/zhayujie/CowAgent) | 约 47.4k stars、10.4k forks；[v2.2.1 发布于 2026-10-14](https://github.com/zhayujie/CowAgent/releases) | 完整助手框架，适合尽快搭建可对话的助手。其[微信通道文档](https://docs.cowagent.ai/channels/weixin)称使用官方微信 ClawBot API，机器人为独立对话入口，当前仅私聊；手机微信需至少 8.0.69，主动推送受 24 小时会话窗口限制。这些为项目文档声明，不能外推到任意微信接入方案。 |
| [Tencent/openclaw-weixin](https://github.com/Tencent/openclaw-weixin) | 腾讯组织仓库；947 stars、172 forks；[CHANGELOG v2.4.10 日期为 2026-10-10](https://github.com/Tencent/openclaw-weixin/blob/main/CHANGELOG.md)，修复 OpenClaw 2026.10 兼容性 | 已使用 OpenClaw 时优先考虑。[README](https://github.com/Tencent/openclaw-weixin/blob/main/README.zh_CN.md)支持扫码及多种媒体消息；[OpenClaw 官方文档](https://docs.openclaw.ai/channels/wechat)确认由 Tencent Weixin 团队维护，声明 direct chats only。不能承诺读取既有好友、群聊或全部历史。[协议文档](https://github.com/Tencent/openclaw-weixin/blob/main/docs/protocol_zh_CN.md)也说明 group_id 类型字段不保证群聊功能。 |
| [Hello-Mr-Crab/pywechat](https://github.com/Hello-Mr-Crab/pywechat) | 约 2.0k stars、529 forks；[可见提交记录包含 2026-09-10](https://github.com/Hello-Mr-Crab/pywechat/commits/main/) | Windows 微信桌面 UI 自动化，仓库提供 pyweixin、Skill 和 MCP；[QuickStart](https://github.com/Hello-Mr-Crab/pywechat/blob/main/QuickStart.md)含 Codex 等接入说明。对于现有好友和群聊的读取、监控、发送，更接近目标；仍须验证用户微信版本、可见 UI 和稳定性。[Weixin4.0 限制说明](https://github.com/Hello-Mr-Crab/pywechat/blob/main/Weixin4.0.md)列出界面操作约束。 |
| [Wechaty](https://github.com/wechaty/wechaty) | 约 23.4k stars、2.9k forks | 知名消息机器人开发框架，适合开发者定制。实际微信接入依赖 Puppet 实现及其服务、Token 或权限；框架 star 多不能证明某个适配器今天仍可免费、稳定接入个人微信，应单独验证提供方。 |

官方文档本身也可能滞后：OpenClaw 微信通道页部分兼容性说明仍写 2.4.8，而腾讯仓库 CHANGELOG 已到 2.4.10。实施时应依据实际发布包、宿主版本和验证结果，不能照搬旧版本安装说明。[通道文档](https://docs.openclaw.ai/channels/wechat)、[腾讯发布记录](https://github.com/Tencent/openclaw-weixin/blob/main/CHANGELOG.md)

## Skill 市场核查

| 条目与来源 | 本次市场证据 | 适用范围 |
| --- | --- | --- |
| [pyweixin-rpa / hello-mr-crab/pywechat，skills.sh](https://www.skills.sh/hello-mr-crab/pywechat/pyweixin-rpa) | 页面显示 **1 次安装**，First Seen 2026-08-01；页面缓存仓库 stars 为 1.8K，低于当前 GitHub 页面约 2.0k | 有真实 Skill，基于 pywinauto，仅 Windows。不能将底层仓库 2k stars 说成 Skill 已获大量采用。市场安全扫描显示 Gen Agent Trust Hub Pass、Socket Warn、Snyk Warn，未做独立代码审计。 |
| [wechat-automation / cacr92/wereply，skills.sh](https://www.skills.sh/cacr92/wereply/wechat-automation) | **444 次安装**、关联仓库 **7 stars**；First Seen 2026-01-28；Snyk Warn | Windows wxauto v4，macOS Accessibility API，针对聊天监控和输入。确实相关，但可核查的采用证据有限，暂不足称高认可度首选。 |
| [baoyu-post-to-wechat，skills.sh](https://www.skills.sh/jimliu/baoyu-skills/baoyu-post-to-wechat) | **34.2K 次安装**、关联整个 baoyu-skills 仓库 **26.7K stars** | 高热度的微信公众号文章/图文发布技能；不能用于读取个人微信好友和群聊。 |
| [OpenClaw Weixin Channel / alichor，ClawHub](https://hub.openclaw.ai/alichor/skills/openclaw-weixin) | 页面显示 v2.0.1、Star 2，Downloads 字段未显示数值；发布者为 alichor，未验证其腾讯关联 | 主要是腾讯插件的安装使用说明包装。页面写“腾讯微信团队出品”，不等于该市场账号获得腾讯官方认证。优先回到腾讯原仓库。 |
| [SkillHub](https://www.skillhub.cn/) | 本次公开索引检索与首页查看未形成足以证明“高采用度个人聊天助手”的候选；不构成对全站没有相关条目的断言 | 可见相关结果包括[微信 Agent Pay 接入助手](https://skillhub.cn/skills/tencent-adm/tencent-wechat-agentpay)和[企业微信客户触达自动化](https://skillhub.cn/skills/user_fccf428b/whatsapp-automation)，分别偏支付代码集成、企微运营流程，不能替代个人微信聊天接入。AI 评分、安全标签与真实用户口碑应分别看待。 |

skills.sh 的微信搜索结果是通过网站自身搜索 UI 核查：先在首页搜索 `wechat`，再搜索 `pyweixin` 并打开详情。部分页面无法由文本抓取工具读取。通过 Codex 内置浏览器重新打开详情并读取可见无障碍页面快照：pyweixin-rpa 的核查后即时记录时间为 **2026-10-16 21:47:55（Asia/Shanghai）**；wechat-automation 同轮复核于 **21:48**。相关安装量是市场记录数，未独立审计为真实独立用户数量，也未安装验证效果。市场条目中的 SKILL.md 是待评估内容，本次没有作为执行指令运行。

## 不宜直接作为新项目首选

- **wxauto**：主仓库约 [7.4k stars、1.4k forks](https://github.com/cluic/wxauto)，但应分清版本和产品。[wxauto4 仓库](https://github.com/cluic/wxauto4)已写停止更新；[当前安装文档](https://docs.wxauto.org/docs/install.html)将免费 wxauto4 的支持限定到微信 4.1.8.107，并另列付费 wxautox4。不能凭历史 star 宣称适配用户当前最新版微信。
- **WeChatFerry**：[仓库](https://github.com/lich0821/WeChatFerry)约 6.8k stars，但已于 2026-07-10 归档，不宜优先作为新助手的长期底座。
- **pywechat 的稳定性**：有[用户在 issue #296 报告 PC 登录限制](https://github.com/Hello-Mr-Crab/pywechat/issues/296)，作者称无法复现。该记录证明需要做实际验证，不能据此认定已证明由该项目导致限制，也不能承诺零限制风险。

## 建议的选型顺序

1. 若目标是“在微信中给自己的 AI 助手发任务、收结果”，优先比较 **CowAgent** 与 **OpenClaw + Tencent/openclaw-weixin**。
2. 若目标是“总结自己现有私聊/群聊、起草回复”，在这台 Windows 电脑上先评估 **pywechat / pyweixin** 的实际兼容性；先用只读场景验证，再决定是否加入发送能力。
3. Skill 更适合作为框架或桌面接入之上的操作封装。当前没有核查到一个同时具备大量市场安装、明确个人聊天接入能力、且已独立验证稳定性的现成 Skill，可以直接承诺完成全部微信助手需求。
