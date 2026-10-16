# WeChat Assistant

个人微信助手项目，计划结合 CowAgent、pywechat/pyweixin、Wechaty 和自建口吻 Skill，实现消息摘要、人工确认回复、群聊机器人及本机 Codex 文件任务。

当前为开发准备阶段，尚未安装微信接入项目或连接服务器。

- [实施方案](docs/wechat-assistant-plan.md)
- [开发 Skill 准备记录](docs/development-skills.md)
- [调研资料](research/)

本机承担模型编排、微信界面操作和 Codex 执行；ECS 只承担经过资源验证的轻量通信与存储。业务实现按方案逐批验证。

仓库仅保存代码、文档和非私人测试素材。密钥、聊天内容、个人口吻原始样本、附件、数据库和运行缓存不提交。
