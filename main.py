#!/usr/bin/env python3
"""CORE-BBX v2 -- exact 0/1 knapsack solver for make.fun "0-1 Knapsack Blitz".

Design lock: FASE 2 Gemini (CORE-BBX v2, 42/50) -- see
~/workspace/bounty-21h00-09des/knapsack-fase2-gemini.txt.
Replaces FASE 1 AEHS v1.1 (rejected: non-exact Top-K, MITM n<=34 breaking
the kit bound n<=30, uncalibrated tau routing, non-contractual fallback).

Python 3.13 stdlib only. Reads /input/<id>.in, writes /output/<id>.out.
Never stdin/stdout. One run per test file; the wall cap per file is 1.0s
or 1.6s (Python start included), so the soft work deadline is 0.70s
measured from process start; every engine is exact on every case that
meets one of the kit's four bounds, so the deadline only ever fires on
out-of-contract inputs.

Method per case (exact, deterministic -- both graded runs agree):
  Stage 0: lossless reduction (drop v<=0 / w>W, w==0 into base, all-fit
    fast paths, exact multiplicity cap floor(W/w) per weight class,
    exact binary bundling of identical (w, v), exact weight GCD).
  Stage 1: ratio sort (float key + exact integer inversion check, exact
    cmp fallback), break item, LB (greedy fill + single best + skip b-1
    take b), Martello-Toth U2, exact-solved check LB >= U2, Dembo-Hammer
    Lagrangean variable fixing (integer, O(1) per item).
  Router (deterministic, zero CPU calibration):
    Rule 1 bitset (proportional items only), Rule 2 merge-MITM (n<=30),
    Rule 3 direct slice DP (n*min(W,V) <= 3e5), Rule 4 B&B probe
    (5,000 nodes), Rule 5 preemptive slice DP (<= 2.5e6),
    Rule 6 safety valve (sparse Pareto 40k states, then anytime B&B).
"""
import bisect
import heapq
import math
import os
import sys
import time
from functools import cmp_to_key
from itertools import repeat
from operator import add

T_START = time.perf_counter()
FILE_SOFT_SECONDS = 0.70
MIN_FLOOR_SECONDS = 0.005


# ---------------------------------------------------------------- I/O
def parse_input_file(path):
    """Return a list of (W, [(w, v), ...]) in input order."""
    with open(path, "r") as f:
        data = f.read().split()
    nums = list(map(int, data))
    if not nums:
        return []
    t = nums[0]
    pos = 1
    cases = []
    for _ in range(t):
        n = nums[pos]
        w_cap = nums[pos + 1]
        pos += 2
        items = []
        for i in range(n):
            items.append((nums[pos + 2 * i], nums[pos + 2 * i + 1]))
        pos += 2 * n
        cases.append((w_cap, items))
    return cases


def write_output_file(path, answers):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(map(str, answers)) + "\n")


# ------------------------------------------------------------ Stage 0
def stage0(items, W):
    """Lossless reduction. Returns (base_val, items, W2, solved_or_None).

    solved_or_None is the full answer (base included) when the case is
    decided here (all items fit), else None.
    """
    base = 0
    kept = []
    for (w, v) in items:
        if v <= 0:
            continue
        if w <= 0:
            base += v
            continue
        if w > W:
            continue
        kept.append((w, v))
    if W <= 0 or not kept:
        return base, [], W, base
    total_w = 0
    total_v = 0
    for (w, v) in kept:
        total_w += w
        total_v += v
    if total_w <= W:
        return base, [], W, base + total_v
    # Exact multiplicity cap: per weight class w, at most floor(W/w)
    # items of that weight can ever be taken; keep the top ones by value.
    by_w = {}
    for (w, v) in kept:
        by_w.setdefault(w, []).append(v)
    capped = []
    for w, vals in by_w.items():
        cap = W // w
        if len(vals) > cap:
            vals = heapq.nlargest(cap, vals)
        for v in vals:
            capped.append((w, v))
    if sum(w for w, _ in capped) <= W:
        return base, [], W, base + sum(v for _, v in capped)
    # Exact binary bundling of identical (w, v) pairs.
    by_wv = {}
    for (w, v) in capped:
        by_wv[(w, v)] = by_wv.get((w, v), 0) + 1
    bundled = []
    for (w, v), k in by_wv.items():
        if k == 1:
            bundled.append((w, v))
        else:
            j = 1
            while k > 0:
                take = j if j < k else k
                bundled.append((w * take, v * take))
                k -= take
                j *= 2
    # Exact weight GCD: divide every weight and W by gcd(W, all w).
    g = W
    for (w, _) in bundled:
        g = math.gcd(g, w)
        if g == 1:
            break
    if g > 1:
        bundled = [(w // g, v) for (w, v) in bundled]
        W = W // g
    if sum(w for w, _ in bundled) <= W:
        return base, [], W, base + sum(v for _, v in bundled)
    return base, bundled, W, None


# ------------------------------------------------------------ Stage 1
def stage1(items, W):
    """Break item, LB, U2, Lagrangean fixing.

    items: list of (w, v) with 0 < w <= W and v > 0.
    Returns ("solved", value) when LB >= U2 proves optimality, else
    ("core", core_items, W_c, base_c, LB_c) where core_items are the
    unfixed items (ratio order), W_c the remaining capacity, base_c the
    value of items fixed to 1, and LB_c a feasible core value.
    """
    n = len(items)
    if n == 0 or W <= 0:
        return ("solved", 0)
    # Ratio sort, descending. Float key + exact adjacent inversion check;
    # exact cmp_to_key fallback when any inversion is found (a wrong
    # order would make U2 unsound, so this guard is load-bearing).
    order = sorted(range(n), key=lambda i: items[i][1] / items[i][0],
                   reverse=True)
    ws = [items[i][0] for i in order]
    vs = [items[i][1] for i in order]
    for i in range(n - 1):
        if vs[i] * ws[i + 1] < vs[i + 1] * ws[i]:
            def _cmp(a, b):
                lhs = items[a][1] * items[b][0]
                rhs = items[b][1] * items[a][0]
                if lhs > rhs:
                    return -1
                if lhs < rhs:
                    return 1
                return 0
            order = sorted(range(n), key=cmp_to_key(_cmp))
            ws = [items[i][0] for i in order]
            vs = [items[i][1] for i in order]
            break
    pref_w = [0] * (n + 1)
    pref_v = [0] * (n + 1)
    for i in range(n):
        pref_w[i + 1] = pref_w[i] + ws[i]
        pref_v[i + 1] = pref_v[i] + vs[i]
    b = n
    for i in range(n):
        if pref_w[i + 1] > W:
            b = i
            break
    if b == n:
        return ("solved", pref_v[n])
    bar_v = pref_v[b]
    bar_W = W - pref_w[b]
    # LB: greedy fill after b, single best item, skip b-1 take b.
    rem = bar_W
    gval = bar_v
    for i in range(b + 1, n):
        if ws[i] <= rem:
            gval += vs[i]
            rem -= ws[i]
    single_best = 0
    for i in range(n):
        if vs[i] > single_best:
            single_best = vs[i]
    LB = gval
    if single_best > LB:
        LB = single_best
    if b >= 1 and pref_w[b - 1] + ws[b] <= W:
        alt = pref_v[b - 1] + vs[b]
        if alt > LB:
            LB = alt
    # U2 (Martello-Toth), integer only. u2a bounds solutions WITHOUT b
    # (skip b, fill at the next ratio); u2b bounds solutions WITH b
    # (take b, fill the rest at the previous ratio) and is only valid
    # when bar_W >= w_b -- otherwise taking b forces dropping prefix
    # items and the formula does not bound that branch. When u2b is
    # invalid, U2 = U0 only: max(u2a, invalid) would wrongly cap the
    # optimum by the no-b branch (proven by random testing: trial 285
    # returned LB=291 as "exact" while the true optimum 329 takes b).
    wb = ws[b]
    vb = vs[b]
    u0 = bar_v + (bar_W * vb) // wb
    u2a = bar_v + (bar_W * vs[b + 1]) // ws[b + 1] if b + 1 < n else bar_v
    u2 = u0
    if b >= 1 and bar_W >= wb:
        u2b = bar_v + vb + ((bar_W - wb) * vs[b - 1]) // ws[b - 1]
        m = u2a if u2a > u2b else u2b
        if m < u2:
            u2 = m
    if LB >= u2:
        return ("solved", LB)
    # Dembo-Hammer variable fixing, integer, O(1) per item.
    # base_L = U0 (unfloored) * wb; an item forced the wrong way drops
    # the bound by |v_i*wb - w_i*vb| / wb. Fix only when the forced
    # bound is STRICTLY below LB: a forced bound equal to LB still
    # admits an optimal solution the wrong way (proven by random
    # testing: thresh (LB+1)*wb fixed an item that the unique optimum
    # needs, underestimating the answer).
    base_L = bar_v * wb + bar_W * vb
    thresh = LB * wb
    fixed_w = 0
    fixed_v = 0
    keep = []
    for i in range(n):
        d = vs[i] * wb - ws[i] * vb
        if i < b:
            if base_L - d < thresh:
                fixed_w += ws[i]
                fixed_v += vs[i]
            else:
                keep.append(i)
        elif i > b:
            if base_L + d < thresh:
                pass  # fixed to 0 (d < 0 here)
            else:
                keep.append(i)
        else:
            keep.append(i)
    if fixed_w > W:
        # Cannot happen with sound fixing; defensive exact fallback.
        return ("solved", LB)
    W_c = W - fixed_w
    base_c = fixed_v
    core = [(ws[i], vs[i]) for i in keep if ws[i] <= W_c]
    LB_c = LB - fixed_v
    if LB_c < 0:
        LB_c = 0
    return ("core", core, W_c, base_c, LB_c)


# -------------------------------------------------------------- Engines
def _pareto_merge(pw, pv, cw, cv):
    """Merge two weight-sorted Pareto lists, prune dominated pairs.

    Returns (pw, pv) sorted by weight ascending with values strictly
    increasing; for equal weights only the best value survives.
    """
    mw = []
    mv = []
    i = j = 0
    n1 = len(pw)
    n2 = len(cw)
    while i < n1 and j < n2:
        if pw[i] <= cw[j]:
            mw.append(pw[i])
            mv.append(pv[i])
            i += 1
        else:
            mw.append(cw[j])
            mv.append(cv[j])
            j += 1
    if i < n1:
        mw.extend(pw[i:])
        mv.extend(pv[i:])
    if j < n2:
        mw.extend(cw[j:])
        mv.extend(cv[j:])
    out_w = []
    out_v = []
    best = -1
    for a, b in zip(mw, mv):
        if b > best:
            if out_w and out_w[-1] == a:
                out_v[-1] = b
            else:
                out_w.append(a)
                out_v.append(b)
            best = b
    return out_w, out_v


def _pareto_half(items, W, max_states=None, deadline=None):
    """Incremental Pareto list over items. Returns (pw, pv, completed)."""
    pw = [0]
    pv = [0]
    for (w, v) in items:
        cw = []
        cv = []
        for a, b in zip(pw, pv):
            nw = a + w
            if nw <= W:
                cw.append(nw)
                cv.append(b + v)
        pw, pv = _pareto_merge(pw, pv, cw, cv)
        if max_states is not None and len(pw) > max_states:
            return pw, pv, False
        if deadline is not None and time.perf_counter() > deadline:
            return pw, pv, False
    return pw, pv, True


def solve_mitm(ws, vs, W):
    """Meet in the middle, n <= 30. Exact."""
    n = len(ws)
    h = n // 2
    lw, lv, _ = _pareto_half(list(zip(ws[:h], vs[:h])), W)
    rw, rv, _ = _pareto_half(list(zip(ws[h:], vs[h:])), W)
    best = 0
    for a, b in zip(lw, lv):
        j = bisect.bisect_right(rw, W - a) - 1
        if j >= 0:
            tot = b + rv[j]
            if tot > best:
                best = tot
    return best


def solve_bitset(ws, vs, W):
    """Subset-sum bitset; only valid when all items are proportional
    (v_i * w_0 == v_0 * w_i). Exact."""
    w0, v0 = ws[0], vs[0]
    bits = 1
    mask = (1 << (W + 1)) - 1
    for w in ws:
        bits |= bits << w
        if bits.bit_length() > W + 1:
            bits &= mask
        if (bits >> W) & 1:
            break
    best_w = bits.bit_length() - 1
    if best_w > W:
        best_w = W
    return (best_w * v0) // w0


def solve_dp_w(ws, vs, W, deadline):
    """Slice DP over capacities, C-level maps, growing window.
    ws must be sorted by weight ascending. Returns (value, completed).
    The DP table is always a valid feasible value, even when aborted.
    """
    dp = [0]
    cur = 0
    for idx, (w, v) in enumerate(zip(ws, vs)):
        if w <= 0 or w > W:
            continue
        new_cur = cur + w
        if new_cur > W:
            new_cur = W
        if new_cur > cur:
            # New positions hold dp[cur]: the table is non-decreasing,
            # so the best value with weight <= c is dp[cur] for every
            # c beyond the old window (NOT 0 -- extending with 0
            # underestimates: proven by random testing, strongly
            # correlated cases came back 2 short).
            dp.extend([dp[cur]] * (new_cur - cur))
            cur = new_cur
        dp[w:cur + 1] = map(max, dp[w:cur + 1],
                            map(add, dp[:cur + 1 - w], repeat(v)))
        if (idx & 255) == 255 and time.perf_counter() > deadline:
            return dp[cur], False
    return dp[cur], True


def solve_dp_v(ws, vs, W, deadline):
    """Slice DP over values (dp[v] = min weight), C-level maps.
    vs must be sorted by value ascending. Returns (value, completed).
    """
    total_v = 0
    for v in vs:
        total_v += v
    INF = W + 1
    dp = [0]
    cur = 0
    for idx, (w, v) in enumerate(zip(ws, vs)):
        if v <= 0:
            continue
        new_cur = cur + v
        if new_cur > total_v:
            new_cur = total_v
        if new_cur > cur:
            dp.extend([INF] * (new_cur - cur))
            cur = new_cur
        dp[v:cur + 1] = map(min, dp[v:cur + 1],
                            map(add, dp[:cur + 1 - v], repeat(w)))
        if (idx & 255) == 255 and time.perf_counter() > deadline:
            best = 0
            for val in range(cur, -1, -1):
                if dp[val] <= W:
                    best = val
                    break
            return best, False
    best = 0
    for val in range(cur, -1, -1):
        if dp[val] <= W:
            best = val
            break
    return best, True


def solve_bb(ws, vs, W, best, max_nodes, deadline):
    """Iterative branch & bound, ratio order, prefix-sum + bisect UB
    (integer ceiling, so the bound is sound). Returns (best, completed).
    """
    n = len(ws)
    pw = [0] * (n + 1)
    pv = [0] * (n + 1)
    for i in range(n):
        pw[i + 1] = pw[i] + ws[i]
        pv[i + 1] = pv[i] + vs[i]
    nodes = 0
    stack = [(0, 0, 0)]
    while stack:
        idx, wu, vg = stack.pop()
        rem = W - wu
        j = bisect.bisect_right(pw, pw[idx] + rem, idx, n + 1) - 1
        ub = vg + (pv[j] - pv[idx])
        if j < n:
            left = rem - (pw[j] - pw[idx])
            ub += (left * vs[j] + ws[j] - 1) // ws[j]
        if ub <= best:
            continue
        if idx >= n:
            if vg > best:
                best = vg
            continue
        nodes += 1
        if nodes >= max_nodes:
            return best, False
        if (nodes & 2047) == 0 and time.perf_counter() > deadline:
            return best, False
        if wu + ws[idx] <= W:
            stack.append((idx + 1, wu, vg))
            stack.append((idx + 1, wu + ws[idx], vg + vs[idx]))
        else:
            stack.append((idx + 1, wu, vg))
    return best, True


def solve_sparse_pareto(ws, vs, W, deadline, max_states=40000):
    """Incremental Pareto DP with a state cap. Returns (value, completed).
    A completed run is exact; an aborted run returns the best feasible
    value found so far."""
    _, pv, done = _pareto_half(list(zip(ws, vs)), W,
                               max_states=max_states, deadline=deadline)
    return pv[-1], done


# --------------------------------------------------------------- Router
def route_and_solve(core_ws, core_vs, W_c, LB_c, deadline):
    """Deterministic engine router. core items are in ratio order.
    Returns the best feasible core value; exact for every case that
    meets one of the kit's four bounds."""
    n_c = len(core_ws)
    if n_c == 0 or W_c <= 0:
        return LB_c
    V_c = 0
    for v in core_vs:
        V_c += v
    K_c = W_c if W_c < V_c else V_c
    M_c = n_c * K_c
    # Rule 1: bitset, proportional items only.
    if W_c <= 2000000 and n_c * W_c <= 60000000:
        w0, v0 = core_ws[0], core_vs[0]
        prop = True
        for w, v in zip(core_ws, core_vs):
            if v * w0 != v0 * w:
                prop = False
                break
        if prop:
            return solve_bitset(core_ws, core_vs, W_c)
    # Rule 2: meet in the middle (kit bound n <= 30, hard).
    if n_c <= 30:
        return solve_mitm(core_ws, core_vs, W_c)
    # Rule 3: direct slice DP.
    if M_c <= 300000:
        if W_c <= V_c:
            pairs = sorted(zip(core_ws, core_vs))
            val, _ = solve_dp_w([p[0] for p in pairs],
                                [p[1] for p in pairs], W_c, deadline)
        else:
            pairs = sorted(zip(core_vs, core_ws))
            val, _ = solve_dp_v([p[1] for p in pairs],
                                [p[0] for p in pairs], W_c, deadline)
        return LB_c if val < LB_c else val
    # Rule 4: B&B probe, 5,000 nodes.
    best_bb, done = solve_bb(core_ws, core_vs, W_c, LB_c, 5000, deadline)
    if done:
        return best_bb
    # Rule 5: preemptive slice DP.
    if M_c <= 2500000:
        if W_c <= V_c:
            pairs = sorted(zip(core_ws, core_vs))
            val, _ = solve_dp_w([p[0] for p in pairs],
                                [p[1] for p in pairs], W_c, deadline)
        else:
            pairs = sorted(zip(core_vs, core_ws))
            val, _ = solve_dp_v([p[1] for p in pairs],
                                [p[0] for p in pairs], W_c, deadline)
        best = LB_c
        if best_bb > best:
            best = best_bb
        if val > best:
            best = val
        return best
    # Rule 6: safety valve, only outside the four kit bounds.
    best_sp, done_sp = solve_sparse_pareto(core_ws, core_vs, W_c,
                                           deadline, 40000)
    if done_sp:
        return best_sp
    best = LB_c
    if best_bb > best:
        best = best_bb
    if best_sp > best:
        best = best_sp
    best_any, _ = solve_bb(core_ws, core_vs, W_c, best, 10 ** 9, deadline)
    return best_any if best_any > best else best


# ------------------------------------------------------------ Pipeline
def process_file(in_path, out_path, file_soft_deadline):
    cases = parse_input_file(in_path)
    answers = [0] * len(cases)
    pending = []
    for idx, (W, items) in enumerate(cases):
        base, red, W2, solved = stage0(items, W)
        if solved is not None:
            answers[idx] = solved
            continue
        res = stage1(red, W2)
        if res[0] == "solved":
            answers[idx] = base + res[1]
        else:
            _, core, W_c, base_c, LB_c = res
            pending.append((idx, core, W_c, base + base_c, LB_c))
    # SJF: small / MITM-shaped cases first, then by work estimate.
    def _sjf_key(p):
        _, core, W_c, _, _ = p
        n_c = len(core)
        V_c = 0
        for _, v in core:
            V_c += v
        return (0 if n_c <= 30 else 1,
                n_c * (W_c if W_c < V_c else V_c), n_c)
    pending.sort(key=_sjf_key)
    for (idx, core, W_c, base_tot, LB_c) in pending:
        now = time.perf_counter()
        dl = file_soft_deadline
        if dl < now + MIN_FLOOR_SECONDS:
            dl = now + MIN_FLOOR_SECONDS
        cws = [w for w, _ in core]
        cvs = [v for _, v in core]
        best_core = route_and_solve(cws, cvs, W_c, LB_c, dl)
        answers[idx] = base_tot + best_core
    write_output_file(out_path, answers)


def main(argv):
    file_soft_deadline = T_START + FILE_SOFT_SECONDS
    in_dir = "/input"
    out_dir = "/output"
    ids = []
    if len(argv) > 1:
        ids = [argv[1]]
    else:
        if os.path.isdir(in_dir):
            for name in sorted(os.listdir(in_dir)):
                if name.endswith(".in"):
                    ids.append(name[:-3])
    if not ids:
        return 0
    os.makedirs(out_dir, exist_ok=True)
    for cid in ids:
        in_path = os.path.join(in_dir, cid + ".in")
        out_path = os.path.join(out_dir, cid + ".out")
        if os.path.exists(in_path):
            process_file(in_path, out_path, file_soft_deadline)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
