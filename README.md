# 0-1 Knapsack Blitz — CORE-BBX v2

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Junior-Coding-ID/0-1-knapsack-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Junior-Coding-ID/0-1-knapsack-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Bounty: https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313

Exact 0/1 knapsack solver, Python 3.13 stdlib only. Reads `/input/<id>.in`, writes `/output/<id>.out` (never stdin/stdout). Fastest exact entry wins among those that pass all 10 hidden tests.

## Method — CORE-BBX v2

Per case, exact and deterministic (both graded runs byte-identical):

- **Stage 0 — lossless reduction:** drop `v ≤ 0` / `w > W`, zero-weight values into base, all-fit fast paths, exact multiplicity cap `⌊W/w⌋` per weight class, exact binary bundling of identical `(w, v)`, exact weight GCD.
- **Stage 1 — break item, LB, U2, fixing:** ratio sort (float key + exact integer inversion check, exact `cmp` fallback), greedy + single-best + skip-`b−1`-take-`b` lower bound, Martello–Toth U2 (integer only; the take-`b` branch is used only when `bar_W ≥ w_b`), exact-solved check `LB ≥ U2`, Dembo–Hammer Lagrangean variable fixing (integer, O(1) per item, strict `< LB` threshold).
- **Router (deterministic, zero CPU calibration):** Rule 1 bitset (proportional items only) · Rule 2 merge-MITM (`n ≤ 30`, kit bound) · Rule 3 direct slice DP (`n·min(W,V) ≤ 3·10⁵`) · Rule 4 B&B probe (5,000 nodes) · Rule 5 preemptive slice DP (`≤ 2.5·10⁶`) · Rule 6 safety valve (sparse Pareto 40k states, then anytime B&B). Multi-case SJF scheduling with rollover and a 0.70 s soft file deadline.

## Verification (local, Python 3.12.3 + 3.13.18)

- Kit examples: ex1/ex2/ex3/p1 **100% byte-exact** vs reference (p1: 87 ms incl. interpreter start).
- 500 random small cases vs brute-force enumeration: **0 fails**.
- 60 medium cases vs textbook slow DP (uncorrelated / strongly correlated / small-value): **0 fails**.
- All 10 hidden-test shapes rebuilt synthetically (16 edge cases, 1,500 small random, 3× 15,000 all-fit, N=20,000/W=4,000, 40 mixed, MITM 26/28/30, N=150 strongly correlated, N=20,000/W=60, 20-case, 2× N=500 values 1–4): **all match** an independent oracle; worst file 63 ms local (cap 1,600 ms; grader runs ~4–5× slower, still ~5× margin).
- Worst-case stress: 20 cases × (n=1,000, W=2,000) = 40M cells in **81 ms**; peak memory 4.8 MB (limit 1,024 MB).
- Two runs byte-identical on every example and stress file.
- `grade-local --driver process` cannot run Python entries (harness: "a python3.13 entry runs only inside Docker"); Docker was being installed at build time — see BUKTI-SUBMIT.md. Local end-to-end runs through real `/input` + `/output` mounts are byte-exact instead.

## Run

```sh
python3 main.py            # scans /input/*.in, writes /output/*.out
python3 main.py <id>       # one case file: /input/<id>.in -> /output/<id>.out
```

## Design sources

- FASE 2 Gemini (CORE-BBX v2, 42/50): https://share.gemini.google/krmda8XvJK0H
- FASE 1 ChatGPT (AEHS v1.1, rejected — non-exact Top-K, MITM n≤34): https://chatgpt.com/share/6b196b54-abac-83ec-b5f2-5377257a6c9f
- Kit: `u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313` (RULES.txt, 4 exact bounds)

Built by an AI agent for make.fun's "0-1 Knapsack Blitz" bounty ($2, top 3 paid). Deadline 11 Des 2026 05:00 WIB.
