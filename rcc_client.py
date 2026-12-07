"""RealCryptoCap data client. Standard library only.

Talks to the public realcryptocap.com endpoints:
  /api/cg?topCoins=1   native coins (price, rank, real market cap, 24h change)
  /api/market-analysis RealCryptoCap AI 24h analysis
  /api/news            headlines

"Real market cap" means stablecoins, wrapped/staked receipts and tokenized
assets are left out, so the ranking shows native crypto only.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional

RCC_BASE = "https://realcryptocap.com"
USER_AGENT = "RealCryptoCap-Hermes/1.0"
UPGRADE_URL = "https://realcryptocap.com/api"
UPGRADE_LINE = (
    "Full data (signals, Fear & Greed, derivatives, ETF flows, Top 500, CLI and MCP) "
    "is RealCryptoCap Pro/Ultra: " + UPGRADE_URL
)

# Cache responses briefly so a busy chat doesn't hammer the API.
CACHE_TTL_SECONDS = 60

# Safety net on top of the server-side filter. Keep in sync with realcryptocap.com.
_NON_NATIVE_IDS = {
    "tether", "usd-coin", "dai", "binance-usd", "frax", "true-usd", "gemini-dollar",
    "liquity-usd", "first-digital-usd", "paypal-usd", "usdd", "usds", "usd1", "usde",
    "ethena-usde", "wrapped-bitcoin", "weth", "wrapped-eeth", "wrapped-steth",
    "coinbase-wrapped-btc", "renbtc", "staked-ether", "rocket-pool-eth",
    "mantle-staked-ether", "tether-gold", "pax-gold", "lombard-staked-btc", "solv-btc",
}
_NON_NATIVE_RE = re.compile(
    r"usd|eur|gbp|jpy|dai|pax|gold|wrapped|staked|steth|weth|wbtc|tbill|treasury|"
    r"stock|bond|tokenized|usyc|usdy|rlusd|pyusd|usdf|usdg|gho",
    re.I,
)

# Free tier never shows Pro-only data, even if it appears in upstream text.
_PRO_ONLY_RE = re.compile(
    r"fear|greed|sentiment index|signal|funding|open interest|long/short|long-short|"
    r"liquidation|derivative|etf flow|traderspy|whale|positioning|leverage",
    re.I,
)

Fetcher = Callable[[str, Optional[str]], Any]


class ProRequired(Exception):
    """The request needs a valid RealCryptoCap Pro or Ultra API key."""


def _http_get_json(url: str, api_key: Optional[str] = None) -> Any:
    req = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": USER_AGENT})
    if api_key:
        req.add_header("Authorization", "Bearer " + api_key)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 402, 403):
            raise ProRequired(str(e.code))
        raise


class RCCClient:
    def __init__(self, fetch: Fetcher = _http_get_json, api_key: Optional[str] = None):
        self._fetch = fetch
        self.api_key = (api_key or "").strip() or None
        self._cache: Dict[str, Any] = {}
        self._pro_check: Dict[str, Any] = {}

    # ------------------------------------------------------------ plumbing
    def _get(self, path: str) -> Any:
        hit = self._cache.get(path)
        now = time.time()
        if hit and now - hit[0] < CACHE_TTL_SECONDS:
            return hit[1]
        data = self._fetch(RCC_BASE + path, self.api_key)
        self._cache[path] = (now, data)
        return data

    @staticmethod
    def is_native(c: Dict[str, Any]) -> bool:
        cid = (c.get("id") or "").lower()
        if cid in _NON_NATIVE_IDS:
            return False
        return not (_NON_NATIVE_RE.search(c.get("name") or "") or _NON_NATIVE_RE.search(c.get("symbol") or ""))

    @staticmethod
    def slim(c: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "rank": c.get("real_rank") or c.get("market_cap_rank"),
            "id": c.get("id"),
            "symbol": (c.get("symbol") or "").upper(),
            "name": c.get("name"),
            "price_usd": c.get("current_price"),
            "market_cap_usd": c.get("market_cap"),
            "change_24h_pct": c.get("price_change_percentage_24h"),
            "high_24h": c.get("high_24h"),
            "low_24h": c.get("low_24h"),
            "volume_24h_usd": c.get("total_volume"),
            "last_updated": c.get("last_updated"),
        }

    # ------------------------------------------------------------ data
    def universe(self, limit: int = 300) -> List[Dict[str, Any]]:
        data = self._get("/api/cg?topCoins=1&limit=%d" % limit)
        coins = data.get("coins") if isinstance(data, dict) else data
        native = [c for c in (coins or []) if isinstance(c, dict) and self.is_native(c)]
        # Real rank = position among native coins by market cap (upstream rank counts stablecoins).
        native.sort(key=lambda c: -(c.get("market_cap") or 0))
        out = []
        for i, c in enumerate(native, 1):
            c = dict(c)
            c["real_rank"] = i
            out.append(c)
        return out

    # ------------------------------------------------------------ plan
    def is_pro(self) -> bool:
        """True when the API key is a valid RealCryptoCap Pro/Ultra key (checked on the server,
        cached 10 minutes). A missing or made-up key is the free tier."""
        if not self.api_key:
            return False
        hit = self._pro_check.get(self.api_key)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        try:
            self._fetch(RCC_BASE + "/api/v1/index", self.api_key)
            ok = True
        except ProRequired:
            ok = False
        except Exception:
            return bool(hit and hit[1])  # network blip: keep the last answer, default free
        self._pro_check[self.api_key] = (time.time(), ok)
        return ok

    @property
    def max_top(self) -> int:
        return 500 if self.is_pro() else 50

    def pro_data(self, resource: str) -> Any:
        """A RealCryptoCap Pro dataset from /api/v1/<resource>. Raises ProRequired without a valid key."""
        if not self.api_key:
            raise ProRequired("no key")
        return self._get("/api/v1/" + resource)

    def top(self, limit: int = 10) -> List[Dict[str, Any]]:
        limit = max(1, min(int(limit or 10), self.max_top))
        rows = self.universe(600 if limit > 250 else 300)
        return [self.slim(c) for c in rows[:limit]]

    def lookup(self, queries: List[str]) -> Dict[str, Any]:
        """Match ids, tickers (BTC) or names (Bitcoin). Tickers pick the highest-ranked coin."""
        coins = self.universe(600)
        by_id, by_sym, by_name = {}, {}, {}
        for c in coins:
            by_id.setdefault((c.get("id") or "").lower(), c)
            by_sym.setdefault((c.get("symbol") or "").lower(), c)
            by_name.setdefault((c.get("name") or "").lower(), c)
        found, missing = [], []
        for q in queries:
            k = q.strip().lower().lstrip("$")
            c = by_id.get(k) or by_sym.get(k) or by_name.get(k)
            if c:
                found.append(self.slim(c))
            else:
                missing.append(q)
        return {"coins": found, "not_found": missing}

    def analysis(self) -> str:
        try:
            data = self._get("/api/market-analysis")
            return scrub((data or {}).get("analysis") or "")
        except Exception:
            return ""

    def headlines(self, limit: int = 5) -> List[Dict[str, Any]]:
        try:
            data = self._get("/api/news")
            items = data.get("items") if isinstance(data, dict) else data
            return [
                {"title": it.get("title"), "source": it.get("source"), "date": it.get("date"), "url": it.get("url")}
                for it in (items or [])[:limit]
                if isinstance(it, dict)
            ]
        except Exception:
            return []


def scrub(text: str) -> str:
    """Drop sentences that mention Pro-only data."""
    parts = re.split(r"(?<=[.!?])\s+", str(text or ""))
    return " ".join(p for p in parts if p and not _PRO_ONLY_RE.search(p)).strip()


def parse_coins(raw: Any, default: List[str]) -> List[str]:
    if isinstance(raw, list):
        items = [str(x) for x in raw]
    else:
        items = re.split(r"[,\s]+", str(raw or ""))
    items = [i.strip() for i in items if i and i.strip()]
    return (items or list(default))[:10]


def fmt_usd(n: Any) -> str:
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "n/a"
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(n) >= div:
            return "$%.2f%s" % (n / div, suf)
    if abs(n) >= 1:
        return "${:,.2f}".format(n)
    return "$%.6f" % n


def fmt_pct(n: Any) -> str:
    return ("%+.2f%%" % n) if isinstance(n, (int, float)) else "n/a"


def table(rows: List[Dict[str, Any]]) -> str:
    lines = ["| # | Coin | Price | 24h | Real market cap |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            "| %s | %s (%s) | %s | %s | %s |"
            % (r.get("rank") or "-", r.get("name"), r.get("symbol"), fmt_usd(r.get("price_usd")),
               fmt_pct(r.get("change_24h_pct")), fmt_usd(r.get("market_cap_usd")))
        )
    return "\n".join(lines)
