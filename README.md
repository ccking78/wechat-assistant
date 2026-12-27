<p align="center">
  <img src="docs/overview/cover.svg" width="100%" alt="微信群消息只读摘要工作台（WeChat Assistant）：提取重要事项、待回复人、待办与截止时间并逐项附原文引用">
</p>

<p align="center">
  <strong>微信群消息只读摘要工作台（WeChat Assistant）</strong> · 本机优先的 FastAPI 群聊整理工具<br>
  把冗长的群聊记录整理成<strong>重要事项、待回复人、待办与明确截止时间</strong>，逐项附原文引用，<strong>只读不发送</strong>。
</p>

<p align="center">
  <a href="#为什么做成只读工作台而不是自动机器人">设计取舍</a> &ensp;·&ensp;
  <a href="#工作流图解">工作流图解</a> &ensp;·&ensp;
  <a href="#快速开始">快速开始</a> &ensp;·&ensp;
  <a href="docs/summary-only.md">范围与验证</a> &ensp;·&ensp;
  <a href="README.en.md">English</a>
</p>

---

## 为什么做成“只读工作台”，而不是微信自动机器人？

在完成本机微信兼容性排查与风险评估后，本项目在 2026-10-19 明确收缩了边界：**放弃高风险的微信自动回复、扫码机器人和外发写操作，把全部精力聚焦在“安全地帮你读完群消息”这一件事上**。

| 能力边界 | 当前支持（已实现） | 明确不做（已移除或拒绝） |
| :--- | :--- | :--- |
| **消息导入** | 手动粘贴群聊文字；可选获准小号单群 TraceMemo 按需预览（最近 1 小时、最多 20 条文字，先核对原文再摘要） | 不后台轮询、不自动启动迹忆、不扩大到微信主号 |
| **摘要产出** | 提炼重要事项、需要回复的人、行动待办与原文明确提及的截止时间，**每条附原始片段引用** | 不编造原文未出现的截止日期、不输出口吻回复草稿 |
| **凭据与预算** | 支持阿里 / DeepSeek API 配置，密钥存于 Windows 凭据管理器（`keyring`），内置 **20 元/月**预算上限与最多 30 天本地留存 | 密钥、聊天原文与数据库绝不提交 Git；无微信发送与 Codex 执行入口 |

## 工作流图解

<p align="center">
  <img src="docs/overview/flow.svg" width="100%" alt="微信群消息只读摘要工作流：粘贴或迹忆预览、人工原文核对、模型预算校验、本地可溯源摘要">
</p>

## 快速开始

需要 Python 3.12+（Windows PowerShell 一键启动）：

```powershell
.\scripts\start.ps1
```

启动后浏览器打开 `http://127.0.0.1:8765/`：
1. 在页面「模型与用量」中配置阿里或 DeepSeek API 密钥（自动保存至系统凭据管理器）；
2. 直接粘贴群聊文字（或在迹忆已就绪时按需预览获准小号测试群的最近消息并核对原文）；
3. 点击生成摘要，即可按四类结构化卡片查看重点与原文出处。

> [!NOTE]
> **历史文档说明**：`docs/` 与 `research/` 中保留了早期多阶段规划与微信兼容性调研记录，仅作演进备查；当前生效的唯一范围以本页及 [docs/summary-only.md](docs/summary-only.md) 为准。只读功能不构成微信平台准入或账号安全保证。

<details>
<summary><strong>展开查看：项目结构、测试与同系列仓库关系</strong></summary>

### 核心目录

```text
wechat_assistant/   FastAPI 应用（app.py）、摘要引擎（engine.py）、本地存储（store.py）、
                    迹忆预览适配（tracememo.py）与前端静态工作台（static/）
skills/             wechat-message-summary 摘要规则技能
scripts/            本机启动脚本（start.ps1）
docs/               当前范围验收（summary-only.md）、迹忆限制（tracememo-preview.md）及历史记录
research/           微信客户端与桥接方案可行性调研笔记
tests/              单元测试与接口校验（pytest）
```

### 运行测试

```bash
pip install -e ".[test]"
pytest
```

### 同系列仓库分工

- **[wechat-assistant](https://github.com/ccking78/wechat-assistant)**（本仓库）：微信群消息本机只读摘要，严守零发送边界。
- **[qq-group-bot](https://github.com/ccking78/qq-group-bot)**：走 QQ 官方 API 的受控 `@` 问答机器人，与本仓库完全隔离。
- **[qq-companion](https://github.com/ccking78/qq-companion)**：基于 NapCat / OneBot 的免 @ 陪伴型 QQ 群友。

</details>

---

[当前范围与验证](docs/summary-only.md) · [迹忆预览限制](docs/tracememo-preview.md) · [历史调研记录](research/) · [English](README.en.md)
