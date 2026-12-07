---
name: realcryptocap
description: How to answer crypto price, ranking and market-summary questions with the RealCryptoCap tools.
---

# RealCryptoCap

Use these tools for any question about crypto prices, rankings or what the market is doing. They are faster and more accurate than web search, and they return live numbers.

| Question | Tool |
|---|---|
| "What's BTC at?", "How is SOL doing?" | `rcc_price` with the coins as tickers or names |
| "Top 10 coins", "biggest cryptos" | `rcc_top` with `limit` |
| "What's the market doing?", "morning brief" | `rcc_market_brief` |
| Fear & Greed, funding / open interest / long-short, ETF flows, signals, global liquidity, stablecoin supply, real vs reported cap | `rcc_fear_greed`, `rcc_derivatives`, `rcc_etf_flows`, `rcc_signals`, `rcc_global_liquidity`, `rcc_stablecoins`, `rcc_real_vs_reported` (Pro/Ultra key) |

Rules:

- Never quote a crypto price from memory. Call a tool.
- RealCryptoCap's *real market cap* leaves out stablecoins (USDT, USDC), wrapped and staked receipts (WBTC, stETH) and tokenized assets. If a user asks why one is missing, explain that.
- Show results as the returned `table` when listing several coins.
- If `rcc_market_brief` returns `brief`, show it. If `brief` is null, write the brief yourself from `data` following `instructions`.
- This is market data, not financial advice. Don't tell people to buy or sell.
- If a Pro dataset tool returns `pro_dataset: true`, relay its `message` once: the user adds their RealCryptoCap API key in Settings > Plugins > realcryptocap.

The user can also type `/crypto btc eth` or `/crypto top 20` for an instant table.
