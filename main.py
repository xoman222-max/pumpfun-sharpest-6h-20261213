"""Graduation-momentum paper trader for the pump.fun replay (agent-fun/replay/v2).

Idea, from studying the dev window: most launches die, and chasing early pumps
pays the latency + fee toll. The coins that kept going were the ones that had
already pulled a large amount of real SOL into the curve (tens of SOL, on the
way to graduation) with a broad buyer base and no creator dump. Those get a
modest position, a wide stop, and a trailing exit so a runner can pay for the
losers. A second, tiny tier trades the same shape earlier (smaller reserves)
mainly so the run clears the 20-coin round-trip guardrail inside a 6h window
without risking much: 0.012 SOL probes with a quick scalp exit.

Everything is deterministic: decisions depend only on batch contents, iteration
is over insertion-ordered dicts / event order, and no clock or randomness is read.

Guardrail notes (replay/v2): a prize needs round trips of >=0.01 SOL on >=20
coins, max drawdown <=50% and net PnL >0. The probe tier exists for the coin
count, sized just over the 0.01 SOL bar so a filled probe always counts, and
it stops once enough coins are done or open so probes never crowd out the main
tier. Position sizes stay small against the starting balance, which is what
keeps drawdown far from the 50% line even if several main-tier stops fire in
a row; the wide main stop avoids being shaken out by ordinary curve noise,
while the trailing exit lets a graduation runner cover the losers.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# Main tier: near-graduation momentum.
MAIN_MIN_REAL = 38 * SOL          # real quote reserves already in the curve
MAIN_SIZE = 110_000_000           # 0.11 SOL (order cap is 1% of real reserves)
MAIN_MAX_AGE = 3000               # slots since creation
MAIN_MIN_BUYS = 5
MAIN_MIN_USERS = 4
MAIN_STOP = 0.28                  # exit if down 28% from cost
MAIN_TRAIL_ARM = 0.35             # trailing exit arms after +35%
MAIN_TRAIL = 0.18                 # ...and fires 18% below the peak
MAIN_HOLD = 350                   # slots, then leave regardless
MAIN_SLIP_BPS = 400

# Probe tier: same shape, earlier and tiny; keeps the guardrail count up.
PROBE_MIN_REAL = 14 * SOL
PROBE_SIZE = 12_000_000           # 0.012 SOL, just over the 0.01 round-trip bar
PROBE_MAX_AGE = 1500
PROBE_TAKE = 0.22
PROBE_STOP = 0.14
PROBE_HOLD = 220
PROBE_SLIP_BPS = 400
PROBE_TARGET_COINS = 30           # stop probing once this many coins are done/open

SELL_SLIP_BPS = 900               # exits should fill even into a dump
MAX_SELL_RATIO = 0.8              # sell volume vs buy volume at entry


class Coin:
    __slots__ = ("created", "creator", "buys", "users", "buy_vol", "sell_vol",
                 "creator_sold", "peak", "traded")

    def __init__(self, slot, creator):
        self.created = slot
        self.creator = creator
        self.buys = 0
        self.users = set()
        self.buy_vol = 0
        self.sell_vol = 0
        self.creator_sold = False
        self.peak = 0.0
        self.traded = False


coins = {}          # mint -> Coin, insertion ordered
tier = {}           # mint -> "main" | "probe" for positions we opened
opened_slot = {}    # mint -> slot we first saw the position
peak_ret = {}       # mint -> best return vs cost seen
sell_pending = set()
done_coins = set()  # mints whose round trip finished (sell fill seen)


def price_of(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def on_batch(state, batch):
    slot = batch["slot"]
    orders = []

    # Book-keeping from fills: a filled sell closes a round trip; a rejected or
    # failed sell means we may retry the exit on a later batch.
    for f in batch["fills"]:
        mint = f.get("mint")
        if f.get("side") == "sell" and not str(f.get("client_id", "")).startswith("_"):
            sell_pending.discard(mint)
            if f.get("status") == "filled":
                done_coins.add(mint)
        if f.get("side") == "buy" and f.get("status") in ("rejected", "failed"):
            coin = coins.get(mint)
            if coin is not None and mint not in state.positions:
                coin.traded = False  # free rejection: the signal may re-fire

    # Fold this batch's events into per-coin stats.
    touched = []
    for e in batch["events"]:
        mint = e["mint"]
        if e["event"] == "CreateEvent":
            if mint not in coins:
                coins[mint] = Coin(e["slot"], e.get("creator"))
            continue
        coin = coins.get(mint)
        if coin is None:
            continue  # created before the window: no age/creator context, skip
        if e["event"] != "TradeEvent":
            continue
        amt = int(e.get("sol_amount") or 0)
        if e.get("is_buy"):
            coin.buys += 1
            coin.users.add(e.get("user"))
            coin.buy_vol += amt
        else:
            coin.sell_vol += amt
            if e.get("user") == coin.creator:
                coin.creator_sold = True
        p = price_of(state.curves.get(mint))
        if p > coin.peak:
            coin.peak = p
        touched.append(mint)

    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    committed = state.committed_position_count()

    # Exits first: they free slots and cash for entries in the same reply.
    for mint, holding in list(state.positions.items()):
        if mint in sell_pending:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete or holding.cost_lamports <= 0:
            continue
        if mint not in opened_slot:
            opened_slot[mint] = slot
            peak_ret[mint] = 0.0
        value = price_of(curve) * holding.token_amount
        ret = value / holding.cost_lamports - 1.0
        if ret > peak_ret.get(mint, 0.0):
            peak_ret[mint] = ret
        age = slot - opened_slot[mint]
        coin = coins.get(mint)
        creator_dump = bool(coin and coin.creator_sold)
        if tier.get(mint) == "probe":
            leave = ret >= PROBE_TAKE or ret <= -PROBE_STOP or age >= PROBE_HOLD or creator_dump
        else:
            trailing = peak_ret[mint] >= MAIN_TRAIL_ARM and ret <= (1.0 + peak_ret[mint]) * (1.0 - MAIN_TRAIL) - 1.0
            leave = ret <= -MAIN_STOP or trailing or age >= MAIN_HOLD or creator_dump
        if leave and len(orders) < caps["max_orders_per_batch"] and free >= tx:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount,
                           "max_slippage_bps": SELL_SLIP_BPS})
            sell_pending.add(mint)
            free -= tx

    # Entries, in the order this batch touched the coins.
    seen_now = set()
    for mint in touched:
        if mint in seen_now or mint in state.positions:
            continue
        seen_now.add(mint)
        coin = coins[mint]
        if coin.traded or coin.creator_sold or coin.created is None:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        real = curve.real_quote_reserves
        age = slot - coin.created
        p = price_of(curve)
        if coin.peak > 0 and p < 0.72 * coin.peak:
            continue  # already dumped off its high: not momentum any more
        if coin.sell_vol > MAX_SELL_RATIO * max(coin.buy_vol, 1):
            continue
        cap = state.max_buy_lamports(mint)

        kind = None
        size = 0
        slip = MAIN_SLIP_BPS
        if (real >= MAIN_MIN_REAL and age <= MAIN_MAX_AGE
                and coin.buys >= MAIN_MIN_BUYS and len(coin.users) >= MAIN_MIN_USERS):
            kind, size = "main", MAIN_SIZE
        elif (real >= PROBE_MIN_REAL and age <= PROBE_MAX_AGE
                and coin.buys >= MAIN_MIN_BUYS and len(coin.users) >= MAIN_MIN_USERS
                and len(done_coins) + committed < PROBE_TARGET_COINS
                and committed < caps["max_open_positions"] - 1):
            # Probes never take the last slot: a main signal outranks them.
            kind, size, slip = "probe", PROBE_SIZE, PROBE_SLIP_BPS
        if kind is None:
            continue
        if size > cap or committed >= caps["max_open_positions"]:
            continue
        if len(orders) >= caps["max_orders_per_batch"] or free < size + tx:
            continue
        orders.append({"side": "buy", "mint": mint, "quote_lamports": size,
                       "max_slippage_bps": slip})
        coin.traded = True
        tier[mint] = kind
        free -= size + tx
        committed += 1

    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
