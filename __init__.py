"""RealCryptoCap plugin for Hermes Agent: live crypto prices, real market cap rankings
and AI market briefs from realcryptocap.com."""

from __future__ import annotations

import logging
from pathlib import Path

from . import schemas
from .rcc_client import RCCClient
from .tools import Handlers

logger = logging.getLogger(__name__)

API_KEY_ENV = "REALCRYPTOCAP_API_KEY"


def _api_key() -> str:
    try:
        from agent.secret_scope import get_secret

        return (get_secret(API_KEY_ENV) or "").strip()
    except Exception:
        return ""


_client = RCCClient()


def _client_factory() -> RCCClient:
    # Re-read the key each call so a key saved in Settings works without a restart.
    _client.api_key = _api_key() or None
    return _client


def register(ctx):
    llm = getattr(ctx, "llm", None)
    h = Handlers(_client_factory, llm=llm)

    ctx.register_tool(name="rcc_price", toolset="realcryptocap", schema=schemas.RCC_PRICE, handler=h.price)
    ctx.register_tool(name="rcc_top", toolset="realcryptocap", schema=schemas.RCC_TOP, handler=h.top)
    ctx.register_tool(
        name="rcc_market_brief", toolset="realcryptocap", schema=schemas.RCC_MARKET_BRIEF, handler=h.market_brief
    )

    for name in schemas.PRO_DATASETS:
        ctx.register_tool(name=name, toolset="realcryptocap", schema=schemas.pro_schema(name), handler=h.pro_dataset(name))

    ctx.register_command(
        "crypto",
        h.slash_crypto,
        description="Live crypto prices from RealCryptoCap (e.g. /crypto btc eth, /crypto top 20)",
        args_hint="[coins | top N]",
    )

    skill_md = Path(__file__).parent / "skills" / "realcryptocap" / "SKILL.md"
    if skill_md.exists():
        ctx.register_skill("realcryptocap", skill_md)
