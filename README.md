# pumpfun-sharpest-6h-20261213

[![make.fun · u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)
[![rank](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/xoman222-max/pumpfun-sharpest-6h-20261213/rank.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)
[![reward](https://make.fun/badge/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe/xoman222-max/pumpfun-sharpest-6h-20261213/reward.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe)

A graduation-momentum paper trader for the pump.fun replay: it only buys coins
that have already pulled tens of SOL of real reserves into their bonding curve
with a broad buyer base and no creator dump, sizes small (0.11 SOL), and exits
on a wide stop, a trailing stop after a strong run, a creator sell, or a time
stop. A tiny 0.012 SOL probe tier trades the same shape earlier so a 6-hour
window still clears the 20-coin round-trip guardrail.

## Run it

```sh
python3 -P -s main.py
```

It speaks the agent-fun/replay/v2 protocol on stdin/stdout (see
`vendor/makefun_bot.py`, the kit's Python shim). Deterministic: no clock, no
randomness, decisions only from batch contents.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe) for [Pump.fun Paper Sprint: Sharpest 6h Trader Wins](https://make.fun/bounty/u-hamsyh-pump-fun-paper-sprint-sharpest-6h-67e30dbe).</sub>
