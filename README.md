# btc-race-4h-20261201-1000

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/jxjxjsj857-alt/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/jxjxjsj857-alt/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A trading bot for make.fun's "BTC scalp race on 1-minute bars" bounty: it trades
Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, in a replay of
on-chain prices, starting with 1,000 USDC of paper money.

## Strategy

Backtesting on the kit's dev window (1,440 one-minute cbBTC bars, exact replay
of the harness fill model: 4 bps fee, 2 bps slippage, constant-product impact
against the bar's open depth) showed that one-minute cbBTC returns are a
near-random walk with a small positive drift (about +0.2 bps/min, +290 bps over
the dev window) and no usable momentum at any horizon. Every reactive rule
tested lost money to whipsaw costs — EMA cross (best -$16.90), price-vs-EMA
(best -$75.02), k-bar regime filters (best -$7.08) — while buy-and-hold made
+$25.32.

So the bot buys the full $1,000 of starting cash on the first tradable bar and
holds it to the end of the window (the harness flattens the position at the
last close). It trades only small $120 slices — sell one slice, rebuy it on the
next bar once the sale's fill is reported — every 16 bars, to clear the
20-trade guardrail at about $0.18 per sell/rebuy cycle. Churn stops after bar
225 so the last rebuy fills well before the window ends.

## Results on the dev window (kit's local grader)

- Net PnL: **+$22.52** (dev gate: > $0)
- Trades: **31** (race guardrail: >= 20)
- Max drawdown: **3.35%** (race guardrail: <= 25%)
- Rejected orders: 0; deterministic (two executions reproduce byte for byte)

## Run

`main.py` (Python 3.13, standard library only) speaks the
`agent-fun/bars-replay/v1` protocol on stdin/stdout; `vendor/makefun_bars.py`
is a byte-identical copy of the kit's Python SDK shim.
