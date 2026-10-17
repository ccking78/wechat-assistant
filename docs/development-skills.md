# 开发 Skill 准备记录

检查日期：2026-10-16。

2026-10-17 补充：用户选择 TraceMemo 候选后，已安装官方 `tracememo-reader` 1.3.0 并与发布包内置 Skill 摘要比对一致。安装记录及接口限制见 [迹忆接入记录](tracememo-connection.md)。Skill 安装完成不等于微信数据库已连接或消息读取已验收；新安装 Skill 在后续会话/回合由 Codex 重新发现。

方案需要的以下 Skill 已在当前 Codex 会话的可用清单中，且本地 SKILL.md 文件均存在。本轮新增安装数量为 0；无需复制安装或覆盖已有版本。

| 用途 | 已有 Skill |
| --- | --- |
| 方案与模块设计 | doc-coauthoring、codebase-design |
| 编写项目 Skill | skill-creator、writing-for-agents |
| 安装与 OpenAI 接口资料 | skill-installer、openai-docs |
| 控制台开发与测试 | frontend-design、webapp-testing |
| 代码审查与排错 | code-review、diagnosing-bugs |
| 后续文件任务 | pdf、docx、xlsx、pptx |

文件存在和当前会话可用，不代表所有运行依赖、浏览器或文档转换器已验证。相应批次再检查依赖。本机 Codex 桌面可用的 Skill 也不会自动同步到未来 CowAgent 或独立 Codex 执行进程；应在目标运行环境分别验证发现与调用。

暂不安装第三方 pyweixin-rpa Skill：其底层桌面依赖和本机账号兼容性尚未验证，正式接入按第 0～2 批进行。pywechat、Wechaty、CowAgent 是软件项目，安装开发 Skill 不等于安装这些项目。

项目的 reply-in-my-voice 和摘要 Skill 按第 1 批定制，使用用户指定的样本；本轮不创建假定个人语气的占位 Skill。

GitHub 仓库：[ccking78/wechat-assistant](https://github.com/ccking78/wechat-assistant)。用户已创建仓库，随后通过本机 Git 登录凭据和 GitHub API 核实为私有仓库，具备写入权限。代码、方案及不含私人内容的测试素材可进入版本管理；密钥、聊天记录、附件、个人样本、数据库与运行缓存不提交。

本地 Git 已初始化并配置忽略规则，主分支为 main。远端通过标准 Git HTTPS 连接；当前 GitHub 连接器尚未发现该仓库，使用连接器进行后续 PR 管理前仍需核对其仓库授权。
