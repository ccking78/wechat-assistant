# 开发 Skill 准备记录

检查日期：2026-10-16。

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

GitHub 目标：用户明确指定新建私有仓库 ccking78/wechat-assistant。代码、方案及不含私人内容的测试素材可进入版本管理；密钥、聊天记录、附件、个人样本、数据库与运行缓存不提交。真实远端创建结果以本次工具验证为准。

本轮已初始化本地 Git 并配置忽略规则。远端尚未创建：当前 GitHub 连接器没有新建仓库工具，本机没有可用的非交互 GitHub 凭据，浏览器工具初始化失败。用户创建空私有仓库后，再核验可见性并上传；尚未配置指向未验证仓库的 origin。
