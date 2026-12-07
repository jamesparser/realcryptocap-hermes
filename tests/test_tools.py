"""Offline tests: run with `python -m pytest tests` from the plugin's parent directory,
or `python tests/test_tools.py`."""

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent))

import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("rcc_plugin", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
rcc_plugin = importlib.util.module_from_spec(spec)
sys.modules["rcc_plugin"] = rcc_plugin
spec.loader.exec_module(rcc_plugin)
from rcc_plugin.rcc_client import ProRequired, RCCClient  # noqa: E402
from rcc_plugin.tools import Handlers  # noqa: E402


def coin(rank, cid, sym, name, price, cap, ch):
    return {"id": cid, "symbol": sym, "name": name, "current_price": price, "market_cap": cap,
            "market_cap_rank": rank, "price_change_percentage_24h": ch, "high_24h": price * 1.02,
            "low_24h": price * 0.98, "total_volume": cap / 50, "last_updated": "2026-11-11T03:03:47Z"}


FIXTURE = {
    "/api/cg": {"coins": [
        coin(1, "bitcoin", "btc", "Bitcoin", 73651.87, 1.48e12, -1.41),
        coin(2, "ethereum", "eth", "Ethereum", 2400.5, 2.9e11, -2.1),
        coin(3, "tether", "usdt", "Tether", 1.0, 1.8e11, 0.0),
        coin(4, "solana", "sol", "Solana", 160.2, 8.0e10, 3.3),
        coin(5, "wrapped-bitcoin", "wbtc", "Wrapped Bitcoin", 73600, 1.0e10, -1.4),
    ]},
    "/api/market-analysis": {"analysis": "Bias: Neutral. BTC is near $73,593. Fear & Greed is 29 (Fear). Watch $77,272 for strength."},
    "/api/news": {"items": [{"title": "Banks commit $270M to stablecoin venture", "source": "Cointelegraph",
                             "date": "Nov 10, 2026", "url": "https://example.com"}]},
}


PRO_KEY = "rci_validprokey123"


def fake_fetch(url, api_key=None):
    if "/api/v1/" in url:
        if api_key != PRO_KEY:
            raise ProRequired("401")
        return {"resource": url.rsplit("/", 1)[-1], "data": {"history": list(range(100)), "value": 11}}
    for k, v in FIXTURE.items():
        if k in url:
            return v
    raise RuntimeError("unexpected url " + url)


class FakeLLM:
    def complete(self, **kw):
        assert "Fear" not in kw["messages"][1]["content"], "Pro-only data leaked to the model"
        return type("R", (), {"text": "Bias: neutral. BTC holds $73.6K."})()


def handlers(llm=None, key=None):
    c = RCCClient(fetch=fake_fetch, api_key=key)
    return Handlers(lambda: c, llm=llm)


def test_price_by_ticker_and_name():
    out = json.loads(handlers().price({"coins": ["btc", "Solana", "usdt"]}))
    assert [c["symbol"] for c in out["coins"]] == ["BTC", "SOL"]
    assert out["not_found"] == ["usdt"]
    assert "upgrade" in out and out["tier"] == "free"


def test_top_excludes_stables_and_wrapped():
    out = json.loads(handlers().top({"limit": 10}))
    assert [c["symbol"] for c in out["coins"]] == ["BTC", "ETH", "SOL"]


def test_top_limit_capped_free():
    out = json.loads(handlers().top({"limit": 400}))
    assert out["limited_to"] == 50
    out = json.loads(handlers(key=PRO_KEY).top({"limit": 400}))
    assert "limited_to" not in out and out["tier"] == "pro" and "upgrade" not in out


def test_made_up_key_is_free_tier():
    out = json.loads(handlers(key="anything-at-all").top({"limit": 400}))
    assert out["limited_to"] == 50 and out["tier"] == "free" and "upgrade" in out


def test_pro_dataset_free_and_pro():
    from rcc_plugin.schemas import PRO_DATASETS
    for name in PRO_DATASETS:
        free = json.loads(handlers().pro_dataset(name)({}))
        assert free["pro_dataset"] and "message" in free and free["tier"] == "free"
        junk = json.loads(handlers(key="fake").pro_dataset(name)({}))
        assert junk["tier"] == "free"
        pro = json.loads(handlers(key=PRO_KEY).pro_dataset(name)({}))
        assert pro["tier"] == "pro" and len(pro["data"]["data"]["history"]) == 30


def test_brief_with_llm_scrubs_pro_data():
    out = json.loads(handlers(FakeLLM()).market_brief({}))
    assert out["ai_composed"] and out["brief"].startswith("Bias")
    assert "Fear" not in out["data"]


def test_brief_without_llm_returns_data():
    out = json.loads(handlers().market_brief({"coins": "eth"}))
    assert out["brief"] is None and "instructions" in out and "Ethereum" in out["data"]


def test_errors_are_json():
    c = RCCClient(fetch=lambda u, k=None: (_ for _ in ()).throw(OSError("down")))
    out = json.loads(Handlers(lambda: c).price({"coins": ["btc"]}))
    assert "error" in out


def test_slash_command():
    assert "Bitcoin" in handlers().slash_crypto("top 3")
    assert "Not found: xyz" in handlers().slash_crypto("btc xyz")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
