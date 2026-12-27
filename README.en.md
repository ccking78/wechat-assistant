<p align="center">
  <img src="docs/overview/cover.svg" width="100%" alt="WeChat Assistant: Local-first read-only group message summary workbench">
</p>

<p align="center">
  <strong>WeChat Assistant · Local-First Read-Only Group Summary Workbench</strong><br>
  A localhost FastAPI tool that turns long group chat logs into structured <strong>highlights, people to reply to, action items, and explicit deadlines</strong> — with source quotes and zero auto-sending.
</p>

<p align="center">
  <a href="#strict-read-only-scope">Scope</a> &ensp;·&ensp;
  <a href="#workflow">Workflow</a> &ensp;·&ensp;
  <a href="#quick-start">Quick Start</a> &ensp;·&ensp;
  <a href="README.md">简体中文</a>
</p>

---

## Strict Read-Only Scope

To avoid account risk and brittle UI automation, this project is intentionally scoped as a **local, read-only summary workbench**:

- **Controlled Input**: Paste chat transcripts manually, or optionally preview up to 20 recent text messages (last 1 hour) from a single approved test group via TraceMemo — always reviewed by you before summarizing.
- **Cited Output**: Extracts key updates, people waiting for replies, action items, and explicitly stated deadlines, each paired with an original quote.
- **Local Privacy & Budget Cap**: Runs exclusively on `127.0.0.1:8765`, stores Aliyun/DeepSeek API keys in Windows Credential Manager (`keyring`), enforces a `20 CNY/month` app-level budget cap, and keeps local history for up to 30 days.
- **Explicitly Removed**: No auto-reply, no message sending, no reply drafting, and no Codex execution hooks.

## Workflow

<p align="center">
  <img src="docs/overview/flow.svg" width="100%" alt="Read-only workflow from pasted text or TraceMemo preview through manual review and budgeted LLM summarization to local cited cards">
</p>

## Quick Start

Requires Python 3.12+ on Windows:

```powershell
.\scripts\start.ps1
```

Open `http://127.0.0.1:8765/`, configure your model API key in **Model & Usage**, paste group messages, and generate a cited summary. Earlier planning docs under `docs/` and `research/` are kept for historical context; [docs/summary-only.md](docs/summary-only.md) is the current source of truth.

---

[Scope & Verification (zh-CN)](docs/summary-only.md) · [TraceMemo Limits (zh-CN)](docs/tracememo-preview.md) · [简体中文](README.md)
