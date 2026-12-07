"""Tool schemas: what the model reads to decide when to call each tool."""

COINS_PARAM = {
    "type": "array",
    "items": {"type": "string"},
    "description": "Coins as tickers, names or CoinGecko ids, e.g. ['BTC', 'ethereum', 'Solana']. Up to 10.",
}

RCC_PRICE = {
    "name": "rcc_price",
    "description": (
        "Live crypto prices from RealCryptoCap: USD price, real market cap rank, real market cap, "
        "24h change, 24h high/low and volume for specific coins. Use this whenever the user asks "
        "for a crypto price or how a coin is doing, instead of web search or memory. Real market "
        "cap leaves out stablecoins, wrapped/staked receipts and tokenized assets."
    ),
    "parameters": {
        "type": "object",
        "properties": {"coins": COINS_PARAM},
        "required": ["coins"],
    },
}

RCC_TOP = {
    "name": "rcc_top",
    "description": (
        "Top native cryptocurrencies ranked by RealCryptoCap real market cap (no stablecoins, "
        "wrapped or tokenized assets), with price and 24h change. Use for 'top coins', "
        "'biggest cryptos', market overviews and rankings."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "limit": {
                "type": "integer",
                "description": "How many coins, 1-50 (up to 500 with a RealCryptoCap API key). Default 10.",
            }
        },
    },
}

RCC_MARKET_BRIEF = {
    "name": "rcc_market_brief",
    "description": (
        "A short trader-ready crypto market brief built from live RealCryptoCap data: prices, "
        "real market cap and 24h change for the chosen coins, the RealCryptoCap AI 24h market "
        "analysis, and current crypto headlines. Use when the user asks what the crypto market "
        "is doing, for a market summary, or for a morning brief."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "coins": dict(COINS_PARAM, description="Coins to focus on. Default ['BTC', 'ETH', 'SOL']."),
        },
    },
}


# Pro / Ultra datasets (need a RealCryptoCap Pro or Ultra API key).
PRO_DATASETS = {
    "rcc_fear_greed": ("fear-greed", "Crypto Fear & Greed index",
        "Crypto Fear & Greed index from RealCryptoCap: current reading, classification and recent history."),
    "rcc_derivatives": ("derivatives", "Derivatives data",
        "Bitcoin and crypto derivatives from RealCryptoCap: funding rates, open interest and long/short ratios."),
    "rcc_etf_flows": ("etf-flows", "ETF flows",
        "Spot Bitcoin and Ethereum ETF net flows from RealCryptoCap: latest day, recent history and totals."),
    "rcc_signals": ("signals", "RealCryptoCap trading signals",
        "RealCryptoCap market signals: RCI signal score, momentum and risk gauges for the crypto market."),
    "rcc_global_liquidity": ("global-liquidity", "Global liquidity",
        "Global liquidity (central bank balance sheets and money supply) versus Bitcoin, from RealCryptoCap."),
    "rcc_stablecoins": ("stablecoins", "Stablecoin supply",
        "Total stablecoin supply and recent changes from RealCryptoCap, a gauge of money entering or leaving crypto."),
    "rcc_real_vs_reported": ("real-vs-reported", "Real vs reported market cap",
        "RealCryptoCap real crypto market cap versus the headline reported market cap, with the excluded "
        "categories (stablecoins, wrapped/staked receipts, tokenized assets)."),
}


def pro_schema(name: str) -> dict:
    _, _, desc = PRO_DATASETS[name]
    return {
        "name": name,
        "description": desc + " Included with RealCryptoCap Pro and Ultra (API key in plugin settings).",
        "parameters": {"type": "object", "properties": {}},
    }
