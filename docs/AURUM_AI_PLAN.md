# Aurum AI — product storyboard and development plan

**Status:** proposed, planning only (2026-12-27). No executable changes or live trading enabled.
**Baseline:** narin606/metatrader-mcp-server, main at `bd2ff591e32cb492fafefe74221d502dd78b71ef` (v0.5.1, MIT; preserve upstream copyright).
**Objective:** turn an existing MT5 bridge into a read-only, evidence-grounded quantitative gold trading copilot. Replace chart screenshots with reproducible calculations, historical evaluation and optional genuine order-flow data. Initial instrument XAUUSD; COMEX GC is a separate related instrument, not interchangeable. The software is a decision-support and research tool, not a promise of returns.

## 1. Repository audit

Method: static inspection via GitHub of pyproject.toml, LICENSE, CLAUDE.md, client, connection, market, history, order, MCP, REST and quote-server source. A local clone failed certificate verification; no full tree or test suite was executed, no live terminal was accessed. Existing README functionality is not proof of working integration.

| Existing component | Finding | Decision |
|---|---|---|
| src/metatrader_client/client.py | Established MT5Client facade: connection, market, history, account, orders | Reuse as adapter; keep trading functions out of analysis surface |
| client_connection.py, connection/ | Terminal init, login, health and retry/cooldown | Reuse and harden; ensure one connection owner, explicit degraded state, check default config |
| market/get_candles_latest.py | Uses copy_rates_from_pos(..., 0, count) and returns descending time | Adapt: ascending UTC, explicit closed-bar flag, validated count, coverage, deduplication |
| market/get_candles_by_date.py | UTC date handling; from-only calls copy_rates_from with 1000; swaps reversed ranges | Adapt: explicit bounded range/pagination, reject invalid range, test missing/truncated history |
| market/get_symbol_price.py, get_symbol_info.py | Bid/ask/last; tick volume; contract metadata | Reuse; preserve source time/time_msc where available, distinguish tick vs real traded volume, validate tick size and units |
| types/timeframe.py | M1, M5, M15, M30, H1, H4, D1 and more | Reuse |
| metatrader_quote/server.py | WebSocket poll loop, cached quote on connect, single-thread executor, change detection on bid/ask/volume | Reuse for display; not full tick history, depth or true trade tape; default 100 ms polling, can miss events, same-price updates omitted; avoid wall-clock fallback for missing source timestamps |
| metatrader_openapi/main.py and routers | FastAPI, JSON market endpoints, CORS wildcard, mutation routes, reload=True | Reuse market routing patterns, build separate authenticated analysis API, no write routes, restricted origin, disable production reload |
| metatrader_mcp/server.py | FastMCP; exposes order writes, CSV results; get_candles_by_date is not decorated; position tools annotate list but return CSV strings; lifespan disconnects even if init failed | New read-only MCP namespace/tool allowlist, structured typed outputs, correct registration and lifecycle |
| metatrader_mcp/utils.py | Remote defaults 0.0.0.0, explicitly disables DNS rebinding protection for wildcard binding | Do not expose legacy server; loopback default, retain protection, private authenticated network, fail closed |
| client_history.py | get_deals returns debug string before SDK call; dataframe path separate | Repair and validate timezones, fees, partial fills, pagination; defer until journal |
| client_order.py and openapi/routers/orders.py | REST place_market passes SL/TP kwargs not accepted by facade; MCP exposes ungated trades / bulk close | Quarantine; no execution in MVP, no accidental code path; legacy endpoints separately deprecated or gated before use |
| pyproject.toml | Python >=3.10, FastMCP, FastAPI, MetaTrader5, pandas/numpy, websockets | Keep stack; establish reproducible pinned environment; split Windows gateway from Linux analytics and mock tests |
| Mt5-trade-manager (separate repo; README only reviewed) | Demo-only bulk SL/TP with preview/confirm and audit trail; no real-account support | Study later, no dependency initially. Reuse preview and safety patterns only after source audit. |

Additional issues to verify: synchronous SDK calls inside async REST routes, multiple services independently accessing MT5, lack of demonstrated auth in reviewed endpoints, slow WebSocket consumers, data gaps and reconnect behavior. The current server uses Windows terminal paths; use a native Windows MT5 host as the default, not an unverified Wine setup. Existing code needs an actual Windows/demo smoke test.

## 2. Proposed system and boundaries

```mermaid
flowchart TD
    A[MT5 Windows read-only gateway] --> D[Normalized data + UTC source timestamps]
    B[Optional licensed COMEX GC feed] --> D
    C[Macro calendar and reference data] --> D
    D --> S[(Parquet for market events; PostgreSQL for metadata)]
    S --> E[Deterministic quantitative engine]
    S --> F[Order-flow engine and replay]
    S --> G[Strategy evaluation engine]
    E --> H[Evidence API]
    F --> H
    G --> H
    H --> I[LLM analyst with read-only tools]
    H --> J[Web dashboard]
    I --> J
    J --> K[Risk checks and paper journal]
```

- Windows gateway: one owner of MT5 SDK, serialized access, reconnection backoff, health/status, symbol mapping, completed candles and tick batches, optional broker-supplied DOM.
- Analytics service: Python + FastAPI, pandas/numpy + TA-Lib after license/dependency review; independently testable with fixtures; no MT5 login dependency in offline mode.
- Storage: Parquet partitioned by source/venue/instrument/date for high-rate events, PostgreSQL for runs, configurations, journal and analysis provenance. Start with local fixtures and Parquet; add Postgres when needed.
- Frontend: React or Preact + TypeScript + Tailwind, responsive dark dashboard. Canvas heatmap with original UI. Reuse tested components where licenses permit. Avoid proprietary appearance cloning.
- LLM: framework-neutral tool calling, local Qwen/Ollama or configurable cloud model. The same calculation services power MCP, REST and UI. No direct trading credentials, arbitrary SQL, shell, order mutation, or filesystem access in the AI toolset.
- Deployment: local-first; authenticated private network (e.g. Tailscale) for other devices; no public market or account endpoints. Keys stay in local secret storage; no credentials in repo, logs, command-line history or UI bundles.
- All market views show source, venue, instrument, currency, event timestamp, receipt timestamp, status (live/delayed/replay/synthetic/unavailable), and data coverage. No stale data masquerading as current.

### Proposed new modules (names may change during implementation)
```
src/metatrader_client/       # retain and repair MT5 gateway adapter
src/metatrader_quote/        # retain quote display stream
src/aurum/
  data/                      # broker, futures, replay, validated schemas
  indicators/                # calculations and market structure
  orderflow/                 # book snapshots/deltas, trade tape, volume profile
  research/                  # strategy rules, backtests, walk-forward evaluation
  risk/                      # deterministic checks, paper position sizing
  agents/                    # prompts, tool registry, evidence validation
  api/                       # authenticated read-only REST/WS and MCP
  journal/                   # paper decisions / audited outcomes
web/                         # original responsive dashboard
tests/unit, tests/integration, tests/fixtures
docs/                        # roadmap, data contract, baseline & operating runbook
```

## 3. User storyboard

Every screen includes status banner, instrument switch, date/time context and a clear distinction between live/recorded/demo. Mockups below are structural, not copied interfaces. All figures in demos must be marked synthetic until validated.

### Scene 01 — Overview (landing page)
```
 XAUUSD | MT5 | Feed status | As-of UTC / SGT           [Refresh]
 [Bid / Ask] [Spread] [Session] [ATR / Regime] [News]
 ┌───────────────────────────┬──────────────────────────────┐
 │ Candles + S/R + EMA       │ Multi-TF matrix              │
 │ timeframe selector        │ TF Trend RSI ADX ATR etc.    │
 │ selected data timestamp   │ M5 M15 M30 H1 H4 D1          │
 ├───────────────────────────┴──────────────────────────────┤
 │ Bull / Bear / Neutral evidence • conflicts • data gaps   │
 └──────────────────────────────────────────────────────────┘
```
User opens dashboard, taps a timeframe, sees indicators and market structure update. Dig into a reading to see lookback, values, source, calculation version and completed-bar timestamp. Show trend counts (not probability), indicate warm-up or missing data. Acceptance: six TF readings match frozen fixtures; changing instrument or TF never retains a misleading previous result.

### Scene 02 — Money Map / order flow
```
 [Venue: GC futures / broker DOM] [Contract] [Live / Replay]
 ┌────────────────────────────────────┬─────────────────────┐
 │ Liquidity intensity vs time/price  │ Current bid/ask DOM │
 │ Price path and actual executions   │ Bid/Ask size ratio  │
 │ Cancelled / added liquidity        │ Imbalance + walls   │
 ├────────────────────────────────────┴─────────────────────┤
 │ Trade delta / CVD • session volume profile • POC / VWAP │
 └──────────────────────────────────────────────────────────┘
```
User zooms levels, examines how bid/ask liquidity persists, appears, disappears or is traded through. Specify side and size units. Calculate imbalance within a stated depth/window; chart colors represent displayed resting sizes. Display execution bubbles and CVD only when actual trades and reliable aggressor side exist; classify unknown separately. Broker tick volume is not true market traded volume. MT5 CFD depth is broker-limited and may not be supported. Do not fabricate depth from OHLC. Distinguish estimated footprint/volume from actual data. If GC is selected, show contract expiry/roll, feed delay and basis versus XAUUSD, never silently overlay futures levels as spot levels. Acceptance: deterministic replay reconstructs book and detects gaps; missing source makes panel unavailable, not fake.

### Scene 03 — AI analyst
```
 [Ask: Analyze XAUUSD M5/M15/H1/H4 now]       [Run analysis]
 [Snapshot ID • as-of • coverage • tool calls]
 Bull case | Bear case | Neutral / wait conditions
 Evidence table | disputed facts | catalysts | invalidation
 Conditional scenarios | net R:R | historical evidence if available
 [Save hypothesis to paper journal]
```
Agent calls tools rather than guessing figures. Each numerical claim carries provenance and an as-of timestamp. It identifies conflicting timeframes, missing depth, opposing evidence and explicit invalidation. No fabricated win rate/confidence; no claim of profitable signal before test. Output schema: snapshot_id, evidence_refs, timeframe rows, liquidity_ids, hypotheses, invalidation, data_limitations, risk_check and research_run_id or null. Use a verifier to reject numbers unsupported by outputs; fall back to deterministic report if LLM is unavailable. Acceptance: adversarial prompts cannot access trade tools; stale/unavailable inputs yield wait/insufficient evidence.

### Scene 04 — Strategy Lab
```
 [Strategy definition] [Data range] [Train/validation/test]
 [Costs: bid/ask, commissions, slippage, swaps, fill model]
 Equity curve | Drawdown | trade distribution | per regime metrics
 N | Win rate | mean win/loss in R | profit factor | expectancy
 [Run ID] [Data/config hashes] [Export] [Replay]
```
User chooses a versioned entry/exit hypothesis and backtests before using it. Prefer a simple bar strategy baseline before event-driven order-book strategy. Compare against no-trade/basic rule baseline. Historical matching is defined prospectively with no future leaks. Report sample size, time period, costs, uncertainty, consecutive losses, max DD, out-of-sample and holdout results; don't optimize on holdout. Gross/net expectancy and planned R:R are distinct. Acceptance: same input/config produces identical metrics; tests cover look-ahead, spread, partial fills where applicable, same-bar SL/TP ambiguity, and missing data; no results when input coverage is inadequate.

### Scene 05 — Risk & paper positions
```
 [Paper / read-only broker positions] [Daily loss cap] [Exposure]
 Pre-trade checklist | quote/spread | stop distance | estimated cost
 Proposed entry / SL / TP | planned reward/risk | position size
 [Allowed by paper rules / Blocked with reasons] [Record hypothesis]
```
User previews downside using contract size, tick value/size, account currency conversion, lot step/minimum and costs. Use user-approved limits and broker specifications, not LLM recommendations. Invalid specs/stale feeds block eligibility. Log rule violations and do not permit overrides through chat. No order send, modify or close in MVP. Any later demo execution is a separate explicit decision and gated service with preview-confirm, idempotency, reject unknown result/reconcile, no auto retries and demo-only account checks.

### Scene 06 — Journal & review
```
 [Period] [Setup] [Session] [Paper vs read-only]
 Timeline of decisions | notes | invalidation | outcomes | costs
 Rule compliance | emotional checklist | comparable setup results
 [Weekly review: mistakes, changes, next research hypotheses]
```
User records plan before outcome and compares against actual or paper fills. Audit history is append-only; corrections versioned. Separate deposits/withdrawals/fees and distinguish paper from real trade records. Acceptance: partial fills and timezones reconciled; feedback on rule adherence not just P&L.

## 4. Quantitative specification (MVP first)

| Feature | Definition / implementation |
|---|---|
| TF trend | Versioned baseline e.g. price vs EMA50, EMA20 vs EMA50 and recent slope; conflicting conditions -> neutral. ADX indicates trend strength, not direction. |
| Momentum | RSI(14), MACD(12,26,9) with warm-up and explicit parameters |
| Volatility | ATR(14), rolling realized volatility or percentile; source and period explicit |
| S/R | Confirmed swing levels / clustered prices, previous session high/low; only confirmed using bars available at as-of. |
| Relative alignment | counts of bullish / bearish / neutral classifications across selected TFs; NOT odds of a rise |
| Book imbalance | (sum bid size - sum ask size)/(sum bid + sum ask), at specified depth/price distance; denominator 0 -> unavailable |
| Volume delta | aggressive buy executed volume minus aggressive sell executed volume, not pending size; CVD cumulative from chosen session or start |
| Volume profile | executed volume per price bucket, POC highest volume price, VWAP weighted by actual trade size; approximate from bars only with visible label |
| Planned R:R | absolute target minus entry / absolute entry minus stop; direction, costs and invalidation separately validated |
| Net expectancy | mean net P&L divided by initial planned risk in consistent units or win rate * average net win minus loss rate * average net loss; specify zero outcomes |
| Drawdown | peak-to-trough using equity curve; sample and calculation conventions explicit |
| ML later | XGBoost/LightGBM baseline, time-ordered walk-forward calibration; LSTM/Transformer only if measurable incremental value, GPU optional; no invented probabilities |

Tool contract: get_market_snapshot, get_candles, calculate_indicators, get_multitimeframe, get_support_resistance, get_orderbook, get_orderflow, get_backtest_results, evaluate_paper_risk, get_data_health. Strict JSON types, bounded inputs, explicit source/time, no data if source unavailable. Historical evaluations run separately with a fixed cutoff, run ID, reproducible configurations and limits.

## 5. Third-party candidates and build-vs-buy

| Candidate | Proposed reuse | Limitation / gate |
|---|---|---|
| [TA-Lib Python](https://github.com/TA-Lib/ta-lib-python) (BSD-2-Clause per README) | Native indicator calculations | Verify against known fixtures, pin compatible wheels |
| [OrderFlowMap](https://github.com/Azhagesan-dev/OrderFlowMap) (MIT per README) | Study depth chart, CVD, volume profile; optional reuse | Data adapter targets Indian exchanges; audit implementation and license before copy |
| [open-dom-heatmap](https://github.com/HannesKapsch/open-dom-heatmap) (MIT per repo) | Candidate standalone heatmap renderer | Brings no feed. Compare accuracy, replay, performance vs OrderFlowMap in spike; choose one |
| [NautilusTrader](https://github.com/nautechsystems/nautilus_trader) (LGPL-3.0 per repo) | Candidate for event-driven order-book backtesting | Prefer small bar backtest first; determine license implications before incorporation; don't activate live adapters |
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) (Apache-2.0 per repo) | Research agent patterns | No assumption of gold suitability; deterministic tool schema and validation take priority |
| [Qlib](https://github.com/microsoft/qlib) | Later ML research | Equity-centric defaults may require adaptation; no need for GPU initially |
| [Databento schemas](https://databento.com/docs/schemas) | Candidate licensed COMEX L2 MBP-10 / L3 MBO feed and history | Confirm instruments, exchange entitlements, pricing and display/storage/replay terms before purchase. Don't republish price data. |
| [MT5 market_book_get](https://www.mql5.com/en/docs/python_metatrader5/mt5marketbookget_py) | Probe read-only broker depth | Broker dependent; separate from global gold / COMEX |

No dependency is chosen solely by popularity. Before reusing code: inspect license at chosen commit, preserve notices, inspect provenance, dependency vulnerabilities and tests, pin versions, evaluate sample feeds and integration cost. Public repo contains no private account info.

## 6. Implementation backlog and gates

Build in small reviewable commits. No automatic execution or paid services until separately approved.

| Milestone | Deliverables | Done when |
|---|---|---|
| M0 Audit & foundation | AUR-001 full clone + inventory, AUR-002 tests and CI baseline, AUR-003 read-only security boundary, AUR-004 fixture/replay provider | Main preserved; CI deterministic without MT5; no trade tool in new API/MCP schema; unauthenticated and stale requests rejected; source provenance |
| M1 Market pipeline | AUR-010 one Windows gateway, AUR-011 normalized bars/ticks/metadata, AUR-012 health/gap/reconnect, AUR-013 historical persistence | Demo terminal can return fresh quotes and completed M5–D1 bars with UTC/as-of and coverage; fixture works without user action |
| M2 Dashboard & indicators | AUR-020 TA-Lib indicators, AUR-021 trend/S-R, AUR-022 multi-TF matrix + charts, AUR-023 evidence API | Fixture indicators verified; chart/data match; mobile basic usability; no stale look-ahead |
| M3 Order flow | AUR-030 synthetic/replay heatmap spike, AUR-031 data entitlement probe, AUR-032 optional broker DOM adapter, AUR-033 GC vendor adapter, AUR-034 depth replay/metrics | Real feed only after permission; snapshot/delta replay, gap handling; coverage and provenance; no synthetic output displayed as live |
| M4 Strategy lab | AUR-040 simple strategy backtest net of cost, AUR-041 data split/walk-forward, AUR-042 reproducible report, AUR-043 order-flow backtest adapter if feed | Acceptance tests for look-ahead/fills/costs; repeatable runs; holdout untouched by tuning; report sample and uncertainty |
| M5 AI analyst | AUR-050 tool registry REST/MCP, AUR-051 coordinator/analysts, AUR-052 provenance verifier, AUR-053 report/LLM fallbacks | Full fixture analysis with numeric traceability; fault-injection tests; no order tool; prompt injection cannot mutate anything |
| M6 risk and journal | AUR-060 paper sizing/checks, AUR-061 journal and history audit, AUR-062 review dashboard | Rule limits configured by user; no execution; audited paper plans, P&L and rule compliance |
| M7 ML research | AUR-070 dataset and labels, AUR-071 baseline and calibration, AUR-072 optional deep model with GPU | Demonstrate incremental out-of-sample value vs baseline with costs, uncertainty and robustness; otherwise retain baseline |
| M8 demo validation | AUR-080 forward paper simulation and monitoring, AUR-081 performance review and go/no-go | Enough independent observations across regimes, no unresolved security/data issues; no live deployment implied |

MVP is M0–M5 with a basic pre-trade risk panel (read-only). M3 can ship replay-only if exchange feed access is unresolved; the panel must not label it live. Full journal follows. M0–M2 are the next implementation slice; do not train models or copy complex third-party code before basic data reliability.

## 7. Validation / operations checklist

- Unit tests: UTC chronological closed candles, broker suffix, invalid values, duplicates, gaps, no future leakage, indicator warm-up and trusted numeric references.
- Integration tests: fake SDK, Windows demo smoke tests, disconnect/reconnect, auth, CORS, request bounds, WebSocket slow consumer, API schema, missing feed, exact expected status.
- Replay tests: snapshot + sequence/delta ordering, resync on gaps, bid/ask separation, aggressor side unknown, data delay, roll and basis.
- Backtest tests: commission/spread/slippage/swaps, deterministic fills, ambiguous bars conservatively flagged, no use of future data, reproducibility, walk-forward and out-of-sample metrics. No backtest can prove future profit.
- LLM tests: unsupported numeric claim rejected, adversarial prompt cannot access sensitive data or execution; tool failure and no data produce incomplete/wait not fabricated advice.
- Observability: health, lag, gap rate, reconnect counts, API errors and model/tool latency; logs redacted. Keep secrets off mobile clients and out of public repo.
- Deployment: separate MT5 read-only gateway; analytics local or private host; dashboard accessible on private network. No public port forwarding. Pin packages and document rollback. Demo first.

## 8. Owner input — needed only for integration

1. Which broker and exact gold symbol (e.g. XAUUSD vs GOLD or XAUUSD suffix)? Broker/server name is enough for planning. Never share passwords here or in Git.
2. Which Windows machine can run the MT5 terminal while in use? A native Windows machine is recommended; is it available? A demo account or investor/read-only login is preferable. Owner signs in locally, checks Market Watch and confirms symbol.
3. Optional: desired data budget (start $0; paid COMEX data only if later approved), and whether gold futures access already exists. Broker DOM may be unavailable and the official depth feed may cost money.
4. Optional: preferred local model vs cloud and later risk parameters. Begin with fixtures and paper-only without waiting for these.
5. Approval of architecture: default is original dark responsive web dashboard plus local-first backend; XAUUSD only initially, M5/M15/M30/H1/H4/D1, read-only. Existing public repository remains as-is on main; consider private product repository if account details or proprietary strategy details will be included.

Engineering can begin M0–M2 without access to a personal account: mock/replay fixtures, security boundary, math, schema, and UI. Broker login/depth required only for verified real feed. No credentials, live account orders, purchase, or hosting change requested in this plan.

## 9. References and limitations

Audit file paths are relative to the baseline commit above. Sources for external options are linked in section 5; descriptions reflect public documentation, not installation or performance tests. This proposal selects a modular architecture and a tentative name; user confirmation can change them. The planning branch is documentation-only and does not alter the original main branch. No guaranteed returns or automated live trading.
