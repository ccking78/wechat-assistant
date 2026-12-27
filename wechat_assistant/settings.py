"""Runtime paths, provider catalogue and OS-managed credentials."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("WECHAT_ASSISTANT_HOME", r"F:\ChatGPT\work\wechat-assistant"))
COW_COMMIT = "d802eabaf63342c861f4cc369597cbb2c8f65548"
PROVIDERS = {
    "aliyun": {
        "name": "阿里百炼（北京）", "model": "qwen-flash",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "input_price": 0.15, "output_price": 1.5,
        "price_url": "https://help.aliyun.com/zh/model-studio/qwen-flash",
        "price_note": "输入低于 128K；不计缓存折扣，按标准价格估算。",
    },
    "deepseek": {
        "name": "DeepSeek 官方", "model": "deepseek-flash",
        "base_url": "https://api.deepseek.com/v1",
        "input_price": 2.0, "output_price": 8.0,
        "price_url": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
        "price_note": "按人民币高峰、未命中缓存价格保守估算；实际账单可能更低。",
    },
}


class Credentials:
    """Never serialize API keys into app settings, logs or HTTP responses."""

    service = "wechat-assistant"

    def get(self, provider: str) -> str | None:
        # Explicit Windows credential backend; no plaintext fallback.
        from keyring.backends.Windows import WinVaultKeyring
        return WinVaultKeyring().get_password(self.service, provider)

    def set(self, provider: str, value: str) -> None:
        from keyring.backends.Windows import WinVaultKeyring
        backend = WinVaultKeyring()
        if value:
            backend.set_password(self.service, provider, value)
        elif backend.get_password(self.service, provider):
            backend.delete_password(self.service, provider)
