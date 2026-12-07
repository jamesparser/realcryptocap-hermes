"""Tool handlers. Each returns a JSON string and never raises."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Optional

from .rcc_client import UPGRADE_LINE, ProRequired, RCCClient, fmt_pct, fmt_usd, parse_coins, table
from .schemas import PRO_DATASETS

logger = logging.getLogger(__name__)

DISCLAIMER = "Market data, not financial advice."

BRIEF_SYSTEM = (
    "You write short, trader-readable crypto market briefs. Use ONLY the data given. "
    "Order: bias (bullish/bearish/neutral and why), key levels from the 24h high/low, "
    "movers, then what to watch, citing headlines where relevant. Never invent prices. "
    "Do not mention Fear & Greed, sentiment scores, signal scores, funding, open interest, "
    "long/short ratios, liquidations, ETF flows or other derivatives data. Under 170 words. "
    "No buy or sell instructions."
)


def _err(msg: str) -> str:
    return json.dumps({"error": msg})


def _tier(client: RCCClient) -> str:
    return "pro" if client.is_pro() else "free"


def _clip(obj: Any, max_items: int = 30) -> Any:
    """Keep large history arrays to the most recent entries so results stay readable."""
    if isinstance(obj, list):
        return [_clip(x, max_items) for x in obj[-max_items:]]
    if isinstance(obj, dict):
        return {k: _clip(v, max_items) for k, v in obj.items()}
    return obj


class Handlers:
    """Holds the client factory and the optional host LLM so handlers stay testable."""

    def __init__(self, client_factory: Callable[[], RCCClient], llm: Optional[Any] = None):
        self._client_factory = client_factory
        self._llm = llm

    def price(self, args: dict, **kwargs) -> str:
        try:
            client = self._client_factory()
            coins = parse_coins(args.get("coins"), ["BTC"])
            res = client.lookup(coins)
            out = {
                "source": "realcryptocap.com (real market cap)",
                "tier": _tier(client),
                "coins": res["coins"],
                "table": table(res["coins"]) if res["coins"] else "",
                "note": DISCLAIMER,
            }
            if res["not_found"]:
                out["not_found"] = res["not_found"]
                out["not_found_hint"] = (
                    "Not in RealCryptoCap's native Top 600. Stablecoins, wrapped/staked and "
                    "tokenized assets are excluded on purpose."
                )
            if not client.is_pro():
                out["upgrade"] = UPGRADE_LINE
            return json.dumps(out)
        except Exception as e:  # network, bad data
            logger.warning("rcc_price failed: %s", e)
            return _err("RealCryptoCap is unreachable right now: %s" % str(e)[:200])

    def top(self, args: dict, **kwargs) -> str:
        try:
            client = self._client_factory()
            try:
                limit = int(args.get("limit") or 10)
            except (TypeError, ValueError):
                limit = 10
            capped = limit > client.max_top
            rows = client.top(limit)
            out = {
                "source": "realcryptocap.com (real market cap)",
                "tier": _tier(client),
                "coins": rows,
                "table": table(rows),
                "note": DISCLAIMER,
            }
            if capped:
                out["limited_to"] = client.max_top
            if not client.is_pro():
                out["upgrade"] = "Top 500 and more with a RealCryptoCap API key. " + UPGRADE_LINE
            return json.dumps(out)
        except Exception as e:
            logger.warning("rcc_top failed: %s", e)
            return _err("RealCryptoCap is unreachable right now: %s" % str(e)[:200])

    def market_brief(self, args: dict, **kwargs) -> str:
        try:
            client = self._client_factory()
            coins = parse_coins(args.get("coins"), ["BTC", "ETH", "SOL"])
            rows = client.lookup(coins)["coins"]
            analysis = client.analysis()
            news = client.headlines(5)
        except Exception as e:
            logger.warning("rcc_market_brief fetch failed: %s", e)
            return _err("RealCryptoCap is unreachable right now: %s" % str(e)[:200])

        data_block = (
            "Prices (RealCryptoCap real market cap):\n"
            + "\n".join(
                "- %s (%s): %s, 24h %s, 24h range %s - %s, cap %s, rank %s"
                % (r["name"], r["symbol"], fmt_usd(r["price_usd"]), fmt_pct(r["change_24h_pct"]),
                   fmt_usd(r["low_24h"]), fmt_usd(r["high_24h"]), fmt_usd(r["market_cap_usd"]), r["rank"])
                for r in rows
            )
            + "\n\nRealCryptoCap AI 24h analysis:\n" + (analysis or "none")
            + "\n\nHeadlines:\n"
            + ("\n".join("- %s (%s, %s)" % (n["title"], n["source"], n["date"]) for n in news) or "none")
        )

        brief, composed = None, False
        if self._llm is not None:
            try:
                result = self._llm.complete(
                    messages=[{"role": "system", "content": BRIEF_SYSTEM},
                              {"role": "user", "content": data_block}],
                    max_tokens=400,
                    temperature=0.3,
                    purpose="realcryptocap.market-brief",
                )
                brief = (getattr(result, "text", "") or "").strip() or None
                composed = brief is not None
            except Exception as e:
                logger.info("rcc_market_brief: host LLM unavailable, returning data only: %s", e)

        out = {
            "source": "realcryptocap.com",
            "tier": _tier(client),
            "brief": brief,
            "ai_composed": composed,
            "data": data_block,
            "coins": rows,
            "headlines": news,
            "note": DISCLAIMER,
        }
        if not composed:
            out["instructions"] = "Write the brief yourself from `data`, following: " + BRIEF_SYSTEM
        if not client.is_pro():
            out["upgrade"] = UPGRADE_LINE
        return json.dumps(out)

    # Pro / Ultra datasets
    def pro_dataset(self, name: str) -> Callable[..., str]:
        resource, label, _ = PRO_DATASETS[name]

        def handler(args: dict, **kwargs) -> str:
            try:
                client = self._client_factory()
                data = client.pro_data(resource)
                return json.dumps({"source": "realcryptocap.com", "tier": "pro", "dataset": label,
                                   "data": _clip(data), "note": DISCLAIMER})
            except ProRequired:
                return json.dumps({
                    "source": "realcryptocap.com", "tier": "free", "dataset": label, "pro_dataset": True,
                    "message": "%s is included with RealCryptoCap Pro and Ultra. Add your RealCryptoCap API key "
                               "(realcryptocap.com/account) in Settings > Plugins > realcryptocap." % label,
                    "upgrade": UPGRADE_LINE,
                })
            except Exception as e:
                logger.warning("%s failed: %s", name, e)
                return _err("RealCryptoCap is unreachable right now: %s" % str(e)[:200])

        return handler

    # /crypto slash command: instant table, no model call.
    def slash_crypto(self, raw_args: str) -> str:
        raw = (raw_args or "").strip()
        try:
            client = self._client_factory()
            if not raw or raw.lower().startswith("top"):
                parts = raw.split()
                n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 10
                rows = client.top(n)
                title = "Top %d by real market cap" % len(rows)
                missing = []
            else:
                res = client.lookup(parse_coins(raw, ["BTC"]))
                rows, missing, title = res["coins"], res["not_found"], "RealCryptoCap prices"
            text = "**%s**\n\n%s" % (title, table(rows) if rows else "No matching coins.")
            if missing:
                text += "\n\nNot found: %s" % ", ".join(missing)
            text += "\n\n_Source: realcryptocap.com. %s_" % DISCLAIMER
            return text
        except Exception as e:
            return "RealCryptoCap is unreachable right now: %s" % str(e)[:200]
