"""M1 data locations and column order shared by the generator and forecast."""

from pathlib import Path

import yaml

DATA_DIR = Path(__file__).resolve().parent
CHANNELS = ("tickets", "chats", "calls")
TIERS = ("free", "pro", "enterprise")
SUPPORT_TARGETS = tuple(f"{channel}_total" for channel in CHANNELS)
SUPPORT_PAST = ("marketing_spend_usd", "website_sessions", "backlog_7d")


def read_config() -> dict:
    return yaml.safe_load((DATA_DIR / "config.yaml").read_text(encoding="utf-8"))
