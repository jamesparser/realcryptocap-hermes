# RealCryptoCap for Hermes Agent

Live crypto prices, **real market cap** rankings and AI market briefs inside Hermes. Free, no API key, no account.

Ask Hermes "what's BTC at?", "top 20 coins" or "give me a crypto morning brief" and it answers from live [RealCryptoCap](https://realcryptocap.com) data instead of guessing from memory or running a slow web search.

**Real market cap** ranks native crypto only. Stablecoins (USDT, USDC), wrapped and staked receipts (WBTC, stETH) and tokenized assets are left out, so the Top 10 is ten actual cryptocurrencies.

## What you get

| | |
|---|---|
| `rcc_price` | Price, rank, real market cap, 24h change, 24h high/low and volume. Takes tickers (`BTC`), names (`Solana`) or CoinGecko ids. |
| `rcc_top` | Top coins by real market cap (up to 50 free, 500 with a key). |
| `rcc_market_brief` | A short trader brief: bias, key levels, movers and headlines, written by your own Hermes model from live data via `ctx.llm`. If no model is available it returns the data for the agent to summarise. |
| Pro datasets (Pro/Ultra key) | `rcc_fear_greed`, `rcc_derivatives` (funding, open interest, long/short), `rcc_etf_flows`, `rcc_signals`, `rcc_global_liquidity`, `rcc_stablecoins`, `rcc_real_vs_reported`. Without a valid key they return a short note on how to add one. |
| `/crypto` | Instant price table with no model call: `/crypto btc eth sol`, `/crypto top 20`. |
| Skill | `realcryptocap:realcryptocap` tells the agent which tool to use and to never quote prices from memory. |

Results are cached for 60 seconds. Errors come back as JSON, never as crashes.

## Install

```bash
hermes plugins install jamesparser/realcryptocap-hermes
hermes plugins enable realcryptocap
```

Or copy this folder to `~/.hermes/plugins/realcryptocap/` and run `hermes plugins enable realcryptocap`.

## Optional: RealCryptoCap API key

Prices, rankings, the market brief and `/crypto` work free (Top 50). A Pro or Ultra key from your [realcryptocap.com account](https://realcryptocap.com/account) unlocks the Top 500 and the Pro datasets. The key is checked on realcryptocap.com, so only a real Pro/Ultra key unlocks them. Set it in **Settings → Plugins → realcryptocap** in Hermes Desktop, or add `REALCRYPTOCAP_API_KEY=...` to your Hermes `.env`. Pro/Ultra also includes the full RealCryptoCap API, CLI and MCP server (signals, Fear & Greed, derivatives, ETF flows).

## Disclosure

- **Network:** HTTPS GET requests to `realcryptocap.com` only (`/api/cg`, `/api/market-analysis`, `/api/news`, and `/api/v1/*` for the Pro datasets). The only data sent is the request itself; if you set an API key it is sent as a Bearer header to realcryptocap.com.
- **Model calls:** `rcc_market_brief` sends the fetched market data (prices, analysis, headlines) to your active Hermes model through `ctx.llm`. No conversation content is sent.
- No shell commands, file writes, background processes, telemetry or stored credentials. Standard library only.
- Market data, not financial advice.

## Development

```bash
python tests/test_tools.py          # offline tests with fixture data
hermes plugins validate . --install-deps
hermes plugins doctor . --ci
```

## License

MIT. Built by Node0 Data Systems / [RealCryptoCap](https://realcryptocap.com).
