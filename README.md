# WeChat Assistant

个人微信助手项目，计划结合 CowAgent、pywechat/pyweixin、Wechaty 和自建口吻 Skill，实现消息摘要、人工确认回复、群聊机器人及本机 Codex 文件任务。

第一批已实现本机消息工作台：手动文本摘要、带引用的来源核对、回复草稿与编辑、口吻规则提案/确认、阿里与 DeepSeek 配置、用量预算和 30 天清理。微信自动读取、微信发送及云端同步尚未接入。

```powershell
.\scripts\start.ps1
```

打开 `http://127.0.0.1:8765/`，在“模型与用量”保存 API Key，然后粘贴文字。密钥使用 Windows 凭据管理器，本批没有发送微信的工具。

- [实施方案](docs/wechat-assistant-plan.md)
- [开发 Skill 准备记录](docs/development-skills.md)
- [第一批安装、使用与验证记录](docs/phase-1.md)
- [调研资料](research/)

本机承担模型编排、微信界面操作和 Codex 执行；ECS 只承担经过资源验证的轻量通信与存储。业务实现按方案逐批验证。

仓库仅保存代码、文档和非私人测试素材。密钥、聊天内容、个人口吻原始样本、附件、数据库和运行缓存不提交。
