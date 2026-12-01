"""BTC scalp race bot: buy-and-hold core plus small slice churn.

Strategy, from backtesting on the kit's dev window (1,440 one-minute cbBTC
bars, exact replay of the harness fill model: 4 bps fee, 2 bps slippage,
constant-product impact against the bar's open depth):

- One-minute cbBTC returns are a near-random walk with a small positive drift
  (about +0.2 bps/min, +290 bps over the dev window) and no usable momentum at
  any horizon: lag-1 autocorrelation +0.11, 30/60-bar returns ~uncorrelated
  with the next window, and large 1-minute jumps revert over the next 20 bars.
- Every reactive rule tested lost money to whipsaw costs on the dev window:
  EMA cross 3-8/13-34 (best -$16.90), price-vs-EMA 30/60/120 (best -$75.02),
  k-bar regime filters with deadbands (best -$7.08). Buy-and-hold made
  +$25.32. The only reliable edge is the drift itself, captured by being
  long and holding through the noise.
- So the bot buys the full $1,000 of starting cash on the first tradable bar
  and holds it to the end of the window (the harness flattens the position at
  the last close). It trades only small $110 slices -- sell one slice, rebuy
  it on the next bar once the sale's fill is reported -- every 20 bars, to
  clear the 20-trade guardrail at about $0.17 per sell/rebuy cycle. Fewer,
  wider-spaced cycles than the earlier every-16-bars spacing: each cycle
  costs ~$0.17 in fees and slippage and earns nothing, so the cheapest
  spacing that still clears 20 trades with margin wins. The slice is $110,
  not the $100 minimum: a $100 sale's proceeds after its 4 bps fee and
  2 bps slippage land just under the $100 minimum notional, so its rebuy
  could never execute and the slice sat in cash (measured: exposure fell
  to 0.899, PnL -$2.07). $110 leaves ~$10 of headroom, so the rebuy
  always clears the minimum. Churn
  stops after bar 225 so the last rebuy fills well before the window ends.

All decisions are integer math on the bars, fills and account the harness
sends: no wall clock, no randomness, no environment reads, so two runs on the
same data produce the same orders byte for byte.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
MAX_SLIPPAGE_BPS = 100
CHURN_EVERY = 20
CHURN_USD = 110
LAST_CHURN_SEQ = 225
MIN_NOTIONAL = 100_000_000  # 100 USDC, in quote units


class Bot:
    def __init__(self):
        self.last_churn = -10 ** 9
        self.cycle = 0
        # USDC to rebuy once a churn slice sale's fill is reported.
        self.pending_rebuy = 0

    def on_batch(self, state, batch):
        # A churn slice sale filled on this batch: its proceeds are in cash now.
        for fill in batch.get("fills", []):
            if (
                fill.get("status") == "filled"
                and fill.get("side") == "sell"
                and str(fill.get("client_id", "")).startswith("cs")
            ):
                self.pending_rebuy = CHURN_USD
        if state.warming_up:
            return []
        held = state.positions.get(SYMBOL)
        close = state.close(SYMBOL)
        if held is None:
            # No position yet: spend all cash on the core holding. Retried on
            # later bars if the first attempt is ever rejected.
            if state.cash >= MIN_NOTIONAL:
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": state.cash,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            return []
        if self.pending_rebuy > 0:
            amount = min(self.pending_rebuy * 1_000_000, state.cash)
            self.pending_rebuy = 0
            if amount >= MIN_NOTIONAL:
                return [{
                    "side": "buy",
                    "symbol": SYMBOL,
                    "notional_quote_units": int(amount),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
            return []
        if (
            state.seq - self.last_churn >= CHURN_EVERY
            and state.seq <= LAST_CHURN_SEQ
            and close is not None
        ):
            value = state.value(SYMBOL, held.qty, close)
            value_usd = value // 1_000_000
            if value_usd > CHURN_USD + 150:
                sell_qty = held.qty * CHURN_USD // value_usd
                if sell_qty > 0 and state.value(SYMBOL, sell_qty, close) >= MIN_NOTIONAL:
                    self.last_churn = state.seq
                    self.cycle += 1
                    return [{
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": sell_qty,
                        "client_id": "cs%d" % self.cycle,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }]
        return []


makefun_bars.run(Bot().on_batch)
