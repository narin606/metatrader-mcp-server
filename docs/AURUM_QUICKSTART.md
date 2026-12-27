# Aurum AI — Windows quickstart (prototype)
 
The feature branch contains a separate, read-only synthetic-data dashboard. It does not start the existing MetaTrader MCP server, require an account, or connect to a broker. There is no AI model, verified exchange-depth feed, backtest or trade execution yet. All data is simulated. The existing project remains unchanged.

## Windows (PowerShell)

Install Python 3.12 x64 and Git if needed. From a local clone of this branch:

```powershell
git clone --branch feat/aurum-ai https://github.com/narin606/metatrader-mcp-server.git
cd metatrader-mcp-server
py -3.12 -m venv .venv-aurum
.\.venv-aurum\Scripts\python.exe -m pip install -r requirements-aurum.txt
$env:PYTHONPATH = "$PWD\src"
.\.venv-aurum\Scripts\python.exe -m unittest discover -s tests -p test_aurum.py -v
.\.venv-aurum\Scripts\python.exe -m aurum.api
```

Open http://127.0.0.1:8788/ in Edge or Chrome. Keep the terminal running; Ctrl+C stops it. This intentionally binds loopback only; do not forward the port. No need to change PowerShell execution policy.

The dashboard computes EMA20/50, Wilder RSI/ATR/ADX, confirmed swing support/resistance and multi-TF alignment from coherent synthetic bars. The Money Map is an independent synthetic order book (not reconstructed from OHLC); it demonstrates displayed bid/ask ratio and imbalance. CVD and live depth are not available.

## Windows broker integration (next milestone)

- The planned initial symbol is XAUUSD.sc. Confirm it in MT5 Market Watch.
- Open MT5 on the same Windows machine and sign into a demo account or read-only investor login locally. Do not share credentials or put them in Git.
- The existing MetaTrader MCP server is not assumed to work yet. Verify Python MetaTrader5 SDK connectivity, market symbol, tick, and closed candles independently before enabling a gateway.
- MT5ReadOnlyAdapter wraps the existing client.market contract, normalizes candles and excludes SDK position zero. It is tested with a fake client, not a live broker, and is deliberately not wired to the API. A single serialized connection owner, health monitoring, account read-only tests and depth capability probe are next.
- For real order flow, confirm COMEX feed licensing and costs (data provider not selected). A paid data budget is permission to evaluate offerings, not to subscribe or charge anything.
- RTX 3060 is optional. CPU handles indicators and this UI; local smaller quantized models can be evaluated once VRAM is known. An LLM is not required for the prototype.
- Keep everything on Windows initially. No Linux, Docker or separate VPS required. Consider remote access only after authentication is implemented.

## Verification performed
10 unit/API tests pass with Python 3.12 in the development environment; no Windows terminal test or live broker test has been performed. UI HTML is served in API test; browser rendering verification pending because the current development Chromium executable was unavailable. Indicator baseline is pure Python, not TA-Lib; external parity verification and backtesting are future milestones.

## Runbook and future work
See AURUM_AI_PLAN.md for the full storyboard. Next: Windows smoke test, live read-only gateway, broker symbol configuration, source timestamps and gaps, real market feed evaluation, then reproducible strategy research. Do not enable trading or use the prototype to infer profitable entries.
