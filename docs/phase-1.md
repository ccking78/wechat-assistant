# 第一批：本机摘要与回复工作台

实施日期：2026-10-17（Asia/Shanghai）。本文件记录已实现功能与实际验证结果，未把微信或云端能力算作完成。

## 使用

在项目目录执行：

```powershell
.\scripts\start.ps1
```

打开 [本机控制台](http://127.0.0.1:8765/)。首次使用先在“模型与用量”保存阿里百炼（北京）或 DeepSeek 官方 API Key；不会在聊天中索取密钥。密钥存入当前 Windows 用户的凭据管理器，不写入项目数据库或 Git。

1. 在“消息工作台”输入会话名称、粘贴聊天文字，也可载入明确标记的虚构示例。
2. 选择模型并生成摘要。每项带原文行号和逐字片段，点击引用选中对应原文。
3. 输入回复意图与关系类型，生成草稿。草稿可修改、保存和复制，本批没有发送微信功能。
4. 在“我的口吻”填写并确认规则；也可以提交本人回复样本生成规则提案。提案审核保存后才生效，缺少样本时保持中性口吻，不声称已模仿本人。
5. 左侧记录可重新打开或删除。源文字修改时清除当前结果，避免把旧摘要误认为新文字的摘要。

## 安装与运行目录

源码在当前项目；独立运行环境在 `F:\ChatGPT\work\wechat-assistant`：

- `venv/`：Python 3.12 独立环境。
- `vendor/CowAgent/`：发布者源码，锁定 commit `d802eabaf63342c861f4cc369597cbb2c8f65548`。
- `data/assistant.sqlite3`：原文、结果、确认的口吻规则及用量。
- `cow-runtime/`：CowAgent 客户端日志目录；调用层没有创建 Agent 会话或自动记忆。
- `logs/`：本机服务器启动日志，不记录请求正文或 API Key。
- `browsers/`、`qa/`：测试浏览器及仅使用虚构文本的界面截图。

重新安装：使用 Python 3.12 或以上，在项目目录执行 `scripts/install.ps1`。依赖版本记录于 `requirements.lock`，CowAgent 源码在独立目录下载。该批仅安装并使用 CowAgent CLI 和无状态 HTTP 调用层，没有安装全部聊天渠道、通用 Agent 工具与自动记忆依赖；不要用此环境直接启动完整的 `cow start` 作为已验证工作流。

项目两个 Skill：`skills/wechat-message-summary/SKILL.md` 和 `skills/reply-in-my-voice/SKILL.md`，由固定调用流程按需加载。它们没有发送或任意执行工具。

后台已启动时，可在任务管理器中关闭该控制台的 Python 进程，或在前台启动窗口按 Ctrl+C；重新运行启动脚本即可。请勿同时启动多个实例写同一数据库。

## 已通过的验证

- 15 项后端及 CowAgent 适配测试：原文引用核验、草稿修改/重启恢复、服务商切换、规则提案待确认、预算先预留、超时不重试、密钥不回显、跨来源请求限制、删除与过期级联清理、重复文字保留、原始行号、并发预算、摘要超限提示分段、没有发送接口。
- 1 项真实 Chromium 完整流程：摘要、点击来源、草稿编辑与保存、刷新恢复、规则提案/确认、模型切换、预算编辑；检查 1500px 桌面与 390px 手机布局，无页面脚本错误或水平溢出。
- 两个 Skill 通过系统校验脚本。
- 独立 Skill 行为检查覆盖聊天中的越权指令、未确认的客户承诺、样本中的姓名和金额。发现摘要事项上限未写入 Skill 后已补齐，并新增分段提示测试。
- 精简 CowAgent `cow help` 能运行；`pip check` 没有损坏依赖。
- DeepSeek 真实 API：用同一组 3 行虚构聊天分别生成摘要和草稿。截止时间、预算未知及待回复内容可核对；草稿遵从“不承诺完成时间和报价”的意图。2 次调用的应用保守估算合计 ¥0.003058，不代表实际账单金额。

测试模型替代对象仅存在于 `tests/`；正式启动路径始终调用真实模型。未配置密钥时明确提示配置，不生成伪造的“AI 结果”。

运行测试：

```powershell
& 'F:\ChatGPT\work\wechat-assistant\venv\Scripts\python.exe' -m pytest --tb=short --basetemp='F:\ChatGPT\temp\wechat-assistant-tests'

$env:PLAYWRIGHT_BROWSERS_PATH = 'F:\ChatGPT\work\wechat-assistant\browsers'
$env:RUN_BROWSER_TESTS = '1'
& 'F:\ChatGPT\work\wechat-assistant\venv\Scripts\python.exe' -m pytest --tb=short --basetemp='F:\ChatGPT\temp\wechat-assistant-browser-tests'
```

浏览器首次使用须在该独立环境执行 `python -m playwright install chromium`，设置上面的浏览器目录。Skill 校验脚本在 Windows 需用 `python -X utf8` 读取中文文件。

## 预算与保存

应用预算初始为 20 元/月，按北京时间月份统计。调用前以输入 UTF-8 字节保守估计与固定最大输出 2048 Token 预留费用；请求完成后按用量及保守单价记录。没有可靠用量、进程意外退出或网络结果不明时保持预留金额，避免错误释放后超用。没有自动重试或跨服务商回退。

2026-10-17 核对的一手价格：

- 阿里 `qwen-flash` 北京地域，输入不超过 128K：输入 0.15、输出 1.5 元/百万 Token。本批输入长度远低于该档上限。[官方模型页](https://help.aliyun.com/zh/model-studio/qwen-flash)
- DeepSeek `deepseek-flash`：按人民币高峰未缓存输入 2、输出 8 元/百万 Token 保守计价；不抵扣空闲时段与缓存优惠。[官方价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)

价格集中在 `wechat_assistant/settings.py`；供应商调整价格后需复核再更新。统计只覆盖本应用发起的调用，不限制同一密钥在其他程序中的消费。

原文及派生摘要、草稿、规则提案保留 30 天。相同会话名和相同原文重复导入继承首次到期时间；相同文字的不同源行不合并。启动、读取记录及每小时检查到期数据，SQLite 开启 secure_delete。设备关闭期间在恢复启动时清理，不承诺对操作系统备份或存储介质实现物理安全擦除。经确认的抽象口吻规则版本长期保存；不自动从一次改稿生成长期偏好。

## 尚未完成与前置条件

- **阿里真实调用**：配置入口与切换测试通过，用户尚未保存阿里密钥；真实验证留待配置后完成。
- **用户口吻效果**：规则流程已实现，尚未收到本人回复样本，未完成个性化对照评估。
- **云端同步**：已按用户提供的 SSH 入口尝试只读 `free -m`。由于本机没有可信主机指纹，严格校验失败；未接受未知指纹，未验证身份认证，未执行远程命令。需先从可信控制台核对主机指纹并完成 SSH 登录，再查资源；不据此向 ECS 部署任何模块。
- **主号读取兼容性**：未指定测试会话、尚未执行微信 UI 验证；不影响第一批手动输入路径，但第二批必须通过验证。
- **小号、Puppet 费用、Codex 桥接、文件往返**：均属于后续批次；未执行。

当前适合作为第一批功能验收，不能称为已完成自动读取和回复的微信助手。
