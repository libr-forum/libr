#!/usr/bin/env python3
"""Turn experiment runs into the paper's numbers, tables and pgfplots figures.

Inputs: experiments/results/<run>/ (testbed runs from run.sh / matrix.sh) and
experiments/results/inproc/ (in-process E3/E4 CSVs). Output: paper/overleaf/v2/*.tex.
Every macro in results.tex carries an `% EV:` comment naming the runs it comes from.
Usage: analyze.py [ROOT]   (ROOT = repo root, default: parent of this file's dir)
"""
import csv
import glob
import json
import math
import os
import statistics as st
import subprocess
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.path.join(ROOT, "experiments", "results")
INPROC = os.path.join(RUNS, "inproc")  # in-process E3/E4 runs (LIBR_EXP=1 go test ./forum)
OUT = os.environ.get("LIBR_PAPER_OUT", os.path.join(ROOT, "paper", "overleaf", "v2"))
os.makedirs(OUT, exist_ok=True)

COLORS = {4: "2a78d6", 7: "eb6834", 10: "1baf7a"}  # validated categorical slots 1-3
MARKS = {4: "*", 7: "square*", 10: "triangle*"}
DASH = {4: "solid", 7: "dashed", 10: "dotted"}

macros = []


def macro(name, value, ev):
    macros.append(f"\\newcommand{{\\{name}}}{{{value}}} % EV: {ev}")


def jl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line.startswith("{"):
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return out


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def fmt(x, nd=0):
    return f"{x:,.{nd}f}".replace(",", "{,}")


def posts(run):
    return [r for r in jl(os.path.join(RUNS, run, "bench.jsonl")) if r.get("tag", "").startswith("post-")]


def spans(run):
    """per post tag -> {op: ms} for phase spans, and total request bytes."""
    ph, by = {}, {}
    for e in jl(os.path.join(RUNS, run, "trace.jsonl")):
        tag = e.get("tag", "")
        if not tag.startswith("post-"):
            continue
        op = e.get("op")
        if op in ("quorum", "stored", "indexed") and not e.get("err"):
            ph.setdefault(tag, {})[op] = e["ms"]
        if op == "lookup" and not e.get("err"):  # two per post (cert key, index key), in parallel
            d = ph.setdefault(tag, {})
            d["lookup"] = max(d.get("lookup", 0), e["ms"])
        if op in ("vote", "store", "index_put"):
            by[tag] = by.get(tag, 0) + e.get("bytes", 0)
    return ph, by


# ---------------------------------------------------------------- E1 latency
# Three fresh networks per configuration (r1..r3); post-0 opens every connection and
# is reported separately as the cold post.
WORD = {4: "Four", 7: "Seven", 10: "Ten"}


def e1runs(m, prof):
    return [r for r in (f"e1-m{m}-{prof}-r{i}" for i in (1, 2, 3)) if posts(r)]


def warm(ps):
    return [p for p in ps if p["tag"] != "post-0"]


rows = []
cdf = {}
for m in (4, 7, 10):
    for prof in ("lan", "wan", "lossy", "het"):
        runs = e1runs(m, prof) if prof != "het" else [r for r in [f"e1-m{m}-het"] if posts(r)]
        if not runs:
            continue
        ok, q, lk, st_, ix, nall, per_run, cold, by = [], [], [], [], [], 0, [], [], []
        for run in runs:
            ps = posts(run)
            w = warm(ps)
            nall += len(w)
            okr = [p["ms"] for p in w if not p.get("err")]
            ok += okr
            per_run.append(pct(okr, 50))
            cold += [p["ms"] for p in ps if p["tag"] == "post-0" and not p.get("err")]
            ph, b_ = spans(run)
            for tag, v in ph.items():
                if tag == "post-0":
                    continue
                if "quorum" in v: q.append(v["quorum"])
                if "lookup" in v: lk.append(v["lookup"])
                if "stored" in v: st_.append(v["stored"])
                if "indexed" in v: ix.append(v["indexed"])
            by += [v for t, v in b_.items() if t != "post-0"]
        key = WORD[m] + prof.capitalize()
        ev = f"tb/{','.join(runs)} ({len(ok)} warm posts)"
        rows.append((m, prof, len(ok), nall, pct(ok, 50), pct(ok, 95), pct(q, 50), pct(lk, 50), pct(st_, 50), pct(ix, 50), min(per_run), max(per_run)))
        if prof == "wan":
            cdf[m] = sorted(ok)
        macro(f"EoneMed{key}", fmt(pct(ok, 50)), ev + " median")
        macro(f"EonePninetyfive{key}", fmt(pct(ok, 95)), ev + " p95")
        macro(f"EoneRunLo{key}", fmt(min(per_run)), ev + " lowest per-network median")
        macro(f"EoneRunHi{key}", fmt(max(per_run)), ev + " highest per-network median")
        macro(f"EoneQuorum{key}", fmt(pct(q, 50)), ev + " median quorum phase")
        macro(f"EoneLookup{key}", fmt(pct(lk, 50)), ev + " median of the slower DHT lookup per post")
        if cold:
            macro(f"EoneCold{key}", fmt(st.median(cold)), f"tb/{','.join(runs)} median of the cold first post ({len(cold)} networks)")
        if by:
            macro(f"EoneBytes{key}", fmt(st.median(by) / 1000, 1), ev + " median request+reply bytes per post")

wan = [r for r in rows if r[1] == "wan"]
if wan:
    macro("EoneMaxPninetyfiveWan", fmt(math.ceil(max(r[5] for r in wan) / 10) * 10), "tb/e1-m{4,7,10}-wan-r* max p95, rounded up to 10 ms")
    r4 = next((r for r in wan if r[0] == 4), None)
    if r4:
        macro("EoneQuorumShareFourWan", fmt(100 * r4[6] / r4[4]), "tb/e1-m4-wan-r* median quorum / median end-to-end, percent")
for d in (30, 50):
    ps = warm(posts(f"e1-m4-wan-d{d}"))
    ok = [p["ms"] for p in ps if not p.get("err")]
    if ok:
        ph, _ = spans(f"e1-m4-wan-d{d}")
        lk = [v["lookup"] for t, v in ph.items() if "lookup" in v and t != "post-0"]
        macro(f"EoneMedDb{'Thirty' if d == 30 else 'Fifty'}", fmt(pct(ok, 50)), f"tb/e1-m4-wan-d{d} median ({len(ok)} warm posts, {d} DB nodes)")
        macro(f"EoneLookupDb{'Thirty' if d == 30 else 'Fifty'}", fmt(pct(lk, 50)), f"tb/e1-m4-wan-d{d} median slower lookup")
        qu = [v["quorum"] for t, v in ph.items() if "quorum" in v and t != "post-0"]
        macro(f"EoneQuorumDb{'Thirty' if d == 30 else 'Fifty'}", fmt(pct(qu, 50)), f"tb/e1-m4-wan-d{d} median quorum phase")

for (m, lan_run) in ((4, "e1-m4-lan-r1"), (10, "e1-m10-lan-r1")):
    pass
c4 = [p["cert_bytes"] for r in e1runs(4, "lan") for p in posts(r) if p.get("cert_bytes")]
c10 = [p["cert_bytes"] for r in e1runs(10, "lan") for p in posts(r) if p.get("cert_bytes")]
v4 = [p["votes"] for r in e1runs(4, "lan") for p in posts(r) if p.get("votes")]
v10 = [p["votes"] for r in e1runs(10, "lan") for p in posts(r) if p.get("votes")]
if c4 and c10:
    macro("EfiveCertFour", fmt(st.median(c4)), "tb/e1-m4-lan-r* median certificate bytes")
    macro("EfivePerVote", fmt((st.median(c10) - st.median(c4)) / (st.median(v10) - st.median(v4))),
          "tb/e1-m10-lan-r* vs tb/e1-m4-lan-r*: cert bytes difference / vote count difference")
for m in (4, 10):
    by = []
    for r in e1runs(m, "lan"):
        _, b_ = spans(r)
        by += [v for t, v in b_.items() if t != "post-0"]
    if by:
        macro(f"EfiveBytes{WORD[m]}", fmt(st.median(by) / 1000, 1), f"tb/e1-m{m}-lan-r* median bytes per post")

with open(os.path.join(OUT, "tab-phases.tex"), "w") as f:
    f.write("% Generated by experiments/analyze.py. EV: tb/e1-m*-{lan,wan,lossy}-r{1,2,3}, tb/e1-m*-het\n")
    f.write("\\begin{table}[t]\n\\centering\n\\caption{\\textbf{The quorum phase is under a quarter of posting latency on \\emph{wan}.} Posting latency (ms) by committee size $n$ and network profile, over warm posts from three fresh networks (one for \\emph{het}): median, 95th percentile, range of per-network medians, and the median of each phase. Storing and indexing run in parallel after the quorum and each starts with a DHT lookup.}\n\\label{tab:phases}\n\\footnotesize\n\\setlength{\\tabcolsep}{2.6pt}\n")
    f.write("\\begin{tabular}{@{}llrrrrrrr@{}}\n\\toprule\n$n$ & net & posts & p50 & p95 & run p50s & quorum & lookup & store \\\\\n\\midrule\n")
    for m, prof, nok, nall, p50, p95, q, lk, s_, i, lo, hi in sorted(rows, key=lambda r: (["lan", "wan", "lossy", "het"].index(r[1]), r[0])):
        rng = f"{fmt(lo)}--{fmt(hi)}" if prof != "het" else "(one)"
        f.write(f"{m} & {prof} & {nok}/{nall} & {fmt(p50)} & {fmt(p95)} & {rng} & {fmt(q)} & {fmt(lk)} & {fmt(s_)} \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

with open(os.path.join(OUT, "fig-latency.tex"), "w") as f:
    # Where posting time goes: median of each phase. Storing and indexing run in
    # parallel after the quorum; the bar shows the store path (lookup, then receipts).
    bars = [(m, prof) for prof in ("wan", "het") for m in (4, 7, 10)]
    byk = {(r[0], r[1]): r for r in rows}
    labels = [f"{prof[0]}{m}" for m, prof in bars if (m, prof) in byk]  # plain ids for pgfplots
    ticks = [f"\\emph{{{prof}}}, $n{{=}}{m}$" for m, prof in bars if (m, prof) in byk]
    f.write("% Generated by experiments/analyze.py. EV: tb/e1-m{4,7,10}-wan-r{1,2,3}, tb/e1-m{4,7,10}-het; medians per phase\n")
    coords = list(reversed(labels))
    if "w10" in coords and "h4" in coords:  # a gap between the wan and het groups
        coords.insert(coords.index("w10"), "gap")
    f.write("\\begin{figure}[t]\n\\centering\n\\begin{tikzpicture}\n\\begin{axis}[xbar stacked, width=0.9\\columnwidth, height=4.8cm, bar width=7pt,\n"
            f" symbolic y coords={{{','.join(coords)}}}, ytick={{{','.join(labels)}}}, yticklabels={{{','.join('{' + t + '}' for t in ticks)}}}, xmin=0, xmax=800, clip=false,\n"
            " font=\\footnotesize\\sffamily, tick label style={font=\\footnotesize\\sffamily}, label style={font=\\footnotesize\\sffamily}, tick pos=left,\n"
            " xlabel={median time (ms)}, axis x line*=bottom, axis y line*=left, axis line style={black!50}, xmajorgrids, grid style={black!12}, enlarge y limits=0.1,\n"
            " legend style={font=\\footnotesize\\sffamily, draw=none, fill=none, at={(0.5,1.02)}, anchor=south, legend columns=3}, legend cell align=left]\n")
    segs = [("quorum", 6, "ptgreen"), ("DHT lookup", 7, "black!22"), ("store receipts", None, "ptblue!65")]
    for name, idx, col in segs:
        pts = []
        for (m, prof), lab in zip([b for b in bars if b in byk], labels):
            r = byk[(m, prof)]
            v = r[idx] if idx is not None else max(r[8] - r[7], 0)
            pts.append(f"({v:.0f},{lab})")
        f.write(f"\\addplot[fill={col}, draw=white, line width=0.6pt] coordinates {{{' '.join(pts)}}};\n\\addlegendentry{{{name}}}\n")
    for (m, prof), lab in zip([b for b in bars if b in byk], labels):
        r = byk[(m, prof)]
        f.write(f"\\node[anchor=west, font=\\footnotesize\\sffamily, text=black!70] at (axis cs:{r[6] + r[8]:.0f},{lab}) {{{fmt(r[4])} ms}};\n")
    f.write("\\end{axis}\n\\end{tikzpicture}\n\\caption{\\textbf{DHT lookups through relays take most of a post's time.} Median of each phase of a warm post (\\emph{wan}: three networks per size; \\emph{het}: one); the label gives the end-to-end median. Storing and indexing run in parallel, so the bar shows the store path.}\n\\label{fig:latency}\n\\end{figure}\n")

# ---------------------------------------------------------------- E2a moderator faults
n_a = None
for k, word in ((1, "One"), (2, "Two"), (3, "Three")):
    run = f"e2a-m7-down{k}-v2"
    ps = posts(run)
    if not ps:
        continue
    ok = [p["ms"] for p in ps if not p.get("err")]
    bad = [p["ms"] for p in ps if p.get("err")]
    n_a = len(ps)
    macro(f"EtwaAOk{word}", str(len(ok)), f"tb/{run} successful posts")
    macro(f"EtwaAMed{word}", fmt(pct(ok or bad, 50)), f"tb/{run} median ms ({'successes' if ok else 'failures'})")
    if bad:
        errs = sorted({p['err'][:60] for p in ps if p.get('err')})
        macro(f"EtwaAErr{word}", errs[0].replace("_", "\\_"), f"tb/{run} first error text")
if n_a:
    macro("EtwaAN", str(n_a), "tb/e2a-m7-down* posts per run")

# ---------------------------------------------------------------- E2b churn
# Each run records which DB nodes held each post (holders.txt) and the order nodes
# stopped (stopped.txt), so the model predicts survival from the real replica sets.
curve, model, nposts, holdsizes = {}, {}, [], []
churn_steps = [2, 4, 6, 8, 10, 12, 13]
for run in sorted(glob.glob(os.path.join(RUNS, "e2b-churn-v2-s*"))):
    name = os.path.basename(run)
    nposts.append(len(posts(name)))
    held = {}
    hp = os.path.join(run, "holders.txt")
    if os.path.exists(hp):
        for line in open(hp):
            db, h = line.split()
            held.setdefault(h, set()).add(db)
    holdsizes += [len(v) for v in held.values()]
    stopped = [l.strip() for l in open(os.path.join(run, "stopped.txt"))] if os.path.exists(os.path.join(run, "stopped.txt")) else []
    for path in glob.glob(os.path.join(run, "check-*.jsonl")):
        k = int(os.path.basename(path)[6:-6])
        rs = jl(path)
        if not rs:
            continue
        curve.setdefault(k, []).append(sum(r["ok"] for r in rs) / len(rs))
        if held:
            gone = set(stopped[:k])
            alive = sum(1 for r in rs if held.get(r["hash"], set()) - gone)
            model.setdefault(k, []).append(alive / len(rs))
if curve:
    ks = sorted(curve)
    full = max((k for k in ks if min(curve[k]) >= 1.0), default=0)
    macro("EtwbFullUntil", str(full), "tb/e2b-churn-v2-s{1,2,3}: largest stopped count with every post retrievable in every order")
    if 13 in curve:
        macro("EtwbAtThirteen", fmt(100 * st.mean(curve[13])), "tb/e2b-churn-v2-s* mean % retrievable with 13 of 16 DB nodes stopped")
        macro("EtwbModelThirteen", fmt(100 * (1 - math.comb(13, 4) / math.comb(16, 4))), "analysis: 1 - C(13,4)/C(16,4)")
    if 13 in model:
        macro("EtwbHeldThirteen", fmt(100 * st.mean(model[13])), "tb/e2b-churn-v2-s*: % of posts with a holder still running at 13 stopped (from holders.txt)")
        gap = max(abs(a - b) for k in ks if k in model for a, b in zip(curve[k], model[k]))
        macro("EtwbGap", fmt(100 * gap), "tb/e2b-churn-v2-s*: max |retrievable - holder-alive| over steps and orders, points")
    if holdsizes:
        macro("EtwbHoldersMed", fmt(st.median(holdsizes)), "tb/e2b-churn-v2-s* median DB nodes holding a post")
    macro("EtwbN", str(int(st.median(nposts))), "tb/e2b-churn-v2-s* posts per run")
    with open(os.path.join(OUT, "fig-churn.tex"), "w") as f:
        f.write("% Generated by experiments/analyze.py. EV: tb/e2b-churn-v2-s{1,2,3}; dashed = analysis\n")
        f.write("\\begin{figure}[t]\n\\centering\n\\begin{tikzpicture}\n\\begin{axis}[width=\\columnwidth, height=4.2cm, xlabel={DB nodes stopped (of 16)}, ylabel={posts retrievable (\\%)}, ymin=0, ymax=105, xmin=0, xmax=14,\n"
                " font=\\footnotesize\\sffamily, tick label style={font=\\footnotesize\\sffamily}, label style={font=\\footnotesize\\sffamily}, tick pos=left,\n"
                " grid=major, grid style={black!12}, axis x line*=bottom, axis y line*=left, axis line style={black!50},\n"
                " legend style={font=\\footnotesize\\sffamily, draw=none, fill=white, fill opacity=0.9, text opacity=1, at={(0.02,0.04)}, anchor=south west}, legend cell align=left]\n")
        lo = " ".join(f"({k},{100 * min(curve[k]):.1f})" for k in ks)
        hi = " ".join(f"({k},{100 * max(curve[k]):.1f})" for k in ks)
        f.write(f"\\addplot[color=ptblue!45, line width=0.5pt, forget plot] coordinates {{{lo}}};\n\\addplot[color=ptblue!45, line width=0.5pt, forget plot] coordinates {{{hi}}};\n")
        f.write(f"\\addplot[color=ptblue, line width=1pt, mark=*, mark size=1.5pt] coordinates {{{' '.join(f'({k},{100 * st.mean(curve[k]):.1f})' for k in ks)}}};\n\\addlegendentry{{retrieved: mean, min and max of {len(nposts)} orders}}\n")
        mdl = " ".join(f"({k},{100 * (1 - math.comb(k, 4) / math.comb(16, 4)):.1f})" for k in range(0, 15))
        f.write(f"\\addplot[color=black!70, dashed, line width=0.8pt] coordinates {{{mdl}}};\n\\addlegendentry{{four uniformly random holders}}\n")
        f.write("\\end{axis}\n\\end{tikzpicture}\n\\caption{\\textbf{A post survives while any node that holds it runs.} Posts retrieved by hash as NAT-only DB nodes stop in random order. At every step the retrieved fraction equals the fraction of posts with a recorded holder still running.}\n\\label{fig:churn}\n\\end{figure}\n")

hold = os.path.join(RUNS, "placement-unused", "holdings.txt")
if os.path.exists(hold):
    hs = [int(l.split()[1]) for l in open(hold) if l.strip()]
    macro("EtwbHoldMin", str(min(hs)), "tb/placement certificates per DB node (16 nodes, 60 posts, K=4)")
    macro("EtwbHoldMax", str(max(hs)), "tb/placement")
    macro("EtwbHoldTotal", str(sum(hs)), "tb/placement total stored copies")

# ---------------------------------------------------------------- E3 eclipse (in-process)
e3 = sorted(glob.glob(os.path.join(INPROC, "e3-r*")))
if e3:
    grid, tries, rates, gets = {}, [], [], []
    for d in e3:
        with open(os.path.join(d, "e3_eclipse.csv")) as f:
            for r in csv.DictReader(f):
                grid.setdefault((int(r["sybils"]), int(r["readers"])), []).append((int(r["visible"]), int(r["posts"])))
        with open(os.path.join(d, "e3_grind.csv")) as f:
            tries += [int(r["keys_tried"]) for r in csv.DictReader(f)]
        with open(os.path.join(d, "e3_rate.csv")) as f:
            rates += [float(r["keys_per_second_one_core"]) for r in csv.DictReader(f)]
        with open(os.path.join(d, "e3_get.csv")) as f:
            for r in csv.DictReader(f):
                gets.append((int(r["late_sybils"]), r["get_ok"] == "true"))
    macro("EthreeTriesMed", fmt(st.median(tries)), f"inproc/e3-r1..{len(e3)} median keys tried for 4 Sybils vs 16 honest nodes ({tries})")
    rate = round(st.median(rates), -2)  # printed value; every derived time uses it
    macro("EthreeRate", fmt(round(rate, -2)), f"inproc/e3 median Ed25519 key+peer-ID generations per second, one core ({[round(x) for x in rates]})")
    sc = os.path.join(INPROC, "e3_scaling.csv")
    if os.path.exists(sc):
        with open(sc) as f:
            srows = list(csv.DictReader(f))
        for n, word in (("16", "Sixteen"), ("100", "Hundred"), ("1000", "Thousand"), ("10000", "TenK")):
            t = sorted(int(r["keys_tried"]) for r in srows if r["honest"] == n)
            if t:
                macro(f"EthreeScale{word}", fmt(st.median(t)), f"inproc/e3_scaling.csv median keys for 4 Sybils vs N={n} ({len(t)} trials)")
                macro(f"EthreeScaleNinety{word}", fmt(pct(t, 90)), f"inproc/e3_scaling.csv p90 keys, N={n}")
                macro(f"EthreeScaleN{word}", str(len(t)), f"inproc/e3_scaling.csv trials, N={n}")
        t = sorted(int(r["keys_tried"]) for r in srows if r["honest"] == "10000")
        if t:
            macro("EthreeSecTenK", fmt(st.median(t) / rate, 1), "inproc: median keys at N=1e4 / EthreeRate")
            macro("EthreeSecTenKNinety", fmt(pct(t, 90) / rate, 0), "inproc: p90 keys at N=1e4 / EthreeRate")
    hold = [s for s, ok in gets if ok]
    fail = [s for s, ok in gets if not ok]
    macro("EthreeLateMaxOk", str(min(max(s for s, ok in gets if ok and all(o for s2, o in gets if s2 <= s)) for _ in [0])) if hold else "0", "inproc/e3-r* largest late-Sybil count at which Get succeeded in every run")
    macro("EthreeLateFail", str(min(fail)) if fail else "none", "inproc/e3-r* smallest late-Sybil count at which Get failed")
    macro("EthreeLateRuns", f"{sum(1 for s, ok in gets if s == 20 and not ok)}/{sum(1 for s, ok in gets if s == 20)}", "inproc/e3-r* runs where 20 late Sybils hid the post")
    macro("EthreeRuns", str(len(e3)), "inproc/e3 run count")
    with open(os.path.join(OUT, "tab-eclipse.tex"), "w") as f:
        f.write("% Generated by experiments/analyze.py. EV: inproc/e3-r*\n")
        f.write(f"\\begin{{table}}[t]\n\\centering\n\\caption{{\\textbf{{Four Sybils hide a bucket from the default reader; fewer than $r$ hide nothing.}} Posts visible in a Sybil-targeted feed bucket (of 5 per run, summed over {len(e3)} runs) by Sybil count $s$ and index nodes read $r$. The outcome follows from the read rule; the runs confirm the implementation. The default reader reads $r=K=4$. Red: the Sybils hide every post; green: the reader sees every post.}}\n\\label{{tab:eclipse}}\n\\footnotesize\n")
        f.write("\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n & $r=1$ & $r=2$ & $r=3$ & $r=4$ \\\\\n\\midrule\n")
        for s in range(0, 5):
            cells = []
            for r in range(1, 5):
                v = grid.get((s, r), [])
                seen, tot = sum(a for a, _ in v), sum(b for _, b in v)
                # Shade hidden cells (Sybils win) so the s >= r boundary reads as a diagonal.
                shade = "\\cellcolor{ptred!30}" if tot and seen == 0 else ("\\cellcolor{ptgreen!12}" if tot and seen == tot else "")
                cells.append(f"{shade}{seen}/{tot}")
            f.write(f"$s={s}$ & " + " & ".join(cells) + " \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

# ---------------------------------------------------------------- E4 removal (in-process)
p4 = os.path.join(INPROC, "e4_removal.csv")
if os.path.exists(p4):
    with open(p4) as f:
        rs = list(csv.DictReader(f))
    trials = len({r["trial"] for r in rs})
    macro("EfourTrials", str(trials), "inproc/v2/e4_removal.csv trials per removal kind")
    hidden = sum(1 for r in rs if int(r["index_holders_gone"]) < 4 and r["visible_after_reindex"] == "false")
    hid_n = sum(1 for r in rs if int(r["index_holders_gone"]) < 4)
    back = sum(1 for r in rs if int(r["index_holders_gone"]) == 4 and r["visible_after_reindex"] == "true")
    back_n = sum(1 for r in rs if int(r["index_holders_gone"]) == 4)
    rest = sum(1 for r in rs if r["restore_ok"] == "true")
    macro("EfourHidden", f"{hidden}/{hid_n}", "inproc/v2/e4: reads hiding the post while >=1 tombstone holder remains (both kinds, r in {2,4})")
    macro("EfourBack", f"{back}/{back_n}", "inproc/v2/e4: reads showing the post once all 4 holders are gone")
    for kind, word in (("author", "Author"), ("committee", "Committee")):
        g4 = [r for r in rs if r["kind"] == kind and int(r["index_holders_gone"]) == 4]
        macro(f"EfourBack{word}", f"{sum(1 for r in g4 if r['visible_after_reindex'] == 'true')}/{len(g4)}", f"inproc/v2/e4 {kind}: reads showing the post with all 4 index holders gone")
    macro("EfourRestore", f"{rest}/{len(rs)}", "inproc/v2/e4: re-store of the removed certificate reported success (rows)")
    r0 = [r for r in rs if int(r["index_holders_gone"]) == 0]
    macro("EfourRestoreZero", f"{sum(1 for r in r0 if r['restore_ok'] == 'true')}/{len(r0)}", "inproc/v2/e4: re-store succeeded with no holder gone")

# ---------------------------------------------------------------- v2.1 additions
# Feed reads: each bench run ends with `reads` feed reads of the posts it made.
for prof, word in (("lan", "Lan"), ("wan", "Wan"), ("lossy", "Lossy")):
    runs = [r for m in (4, 7, 10) for r in e1runs(m, prof)]
    fr = [r for run in runs for r in jl(os.path.join(RUNS, run, "bench.jsonl")) if r.get("tag", "").startswith("feed-")]
    if fr:
        ms = [r["ms"] for r in fr]
        macro(f"EfeedMed{word}", fmt(st.median(ms)), f"tb/e1-m{{4,7,10}}-{prof}-r* median feed read ms ({len(ms)} reads)")
        macro(f"EfeedPninetyfive{word}", fmt(pct(ms, 95)), f"tb/e1-m{{4,7,10}}-{prof}-r* p95 feed read ms")
        macro(f"EfeedN{word}", str(len(ms)), f"tb/e1-m{{4,7,10}}-{prof}-r* feed reads")
        macro(f"EfeedSeen{word}", fmt(st.median(r["seen"] for r in fr)), f"tb/e1-m{{4,7,10}}-{prof}-r* median posts returned per feed read")
        if prof == "wan":
            ops = {}
            for run in runs:
                for e in jl(os.path.join(RUNS, run, "trace.jsonl")):
                    if e.get("tag", "").startswith("feed-") and not e.get("err"):
                        ops.setdefault(e["op"], []).append(e["ms"])
            macro("EfeedLookupWan", fmt(st.median(ops["lookup"])), "tb/e1-m*-wan-r* median DHT lookup ms inside feed reads")
            macro("EfeedGetWan", fmt(st.median(ops["get"])), "tb/e1-m*-wan-r* median certificate fetch ms inside feed reads (after lookup)")
            macro("EfeedIndexWan", fmt(st.median(ops["index_get"])), "tb/e1-m*-wan-r* median index read ms inside feed reads")
macro("EfeedParallel", "8", "core/libr/forum/forum.go parallelGets")

# Liveness: the first failed attempt with f+1 moderators stopped.
d3 = posts("e2a-m7-down3-v2")
if d3:
    macro("EtwaAFirstThree", fmt(d3[0]["ms"] / 1000, 1), "tb/e2a-m7-down3-v2 post-0 seconds (dial to a stopped moderator hit the 30 s timeout)")
    macro("EtwaASecondThree", fmt(d3[1]["ms"] / 1000, 1), "tb/e2a-m7-down3-v2 post-1 seconds")
    macro("EtwaALaterThree", fmt(st.median(p["ms"] for p in d3[2:])), "tb/e2a-m7-down3-v2 median ms of post-2..14")

# Churn: largest gap between the measured mean and the uniform-holder model over all steps.
if curve:
    mg = max(abs(st.mean(curve[k]) - (1 - math.comb(k, 4) / math.comb(16, 4))) for k in curve)
    macro("EtwbModelGap", fmt(100 * mg), "tb/e2b-churn-v2-s*: max |mean retrievable - (1 - C(k,4)/C(16,4))| over all steps k, points")

# E4 by reader count, with all four original index nodes gone.
if os.path.exists(p4):
    for rd, word in (("2", "Two"), ("4", "Four")):
        g = [r for r in rs if r["readers"] == rd and int(r["index_holders_gone"]) == 4]
        macro(f"EfourBackReaders{word}", f"{sum(1 for r in g if r['visible_after_reindex'] == 'true')}/{len(g)}", f"inproc/v2/e4: reads (r={rd}, both kinds) showing the post with all 4 index holders gone")

# Grind closed form. Peer-ID distances to a key are i.i.d. uniform, so the s closest of
# N honest + x ground IDs are all ground with probability C(x,s)/C(N+x,s) (exchangeability).
def grind_cdf(x, n, s=4):
    return math.prod((x - i) / (n + x - i) for i in range(s)) if x >= s else 0.0


def grind_q(n, q, s=4):
    lo, hi = s, 1
    while grind_cdf(hi, n, s) < q:
        hi *= 2
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (mid + 1, hi) if grind_cdf(mid, n, s) < q else (lo, mid)
    return lo


for n, word in ((16, "Sixteen"), (100, "Hundred"), (1000, "Thousand"), (10000, "TenK")):
    macro(f"EthreeModel{word}", fmt(grind_q(n, 0.5)), f"analysis: median x with C(x,4)/C({n}+x,4) = 1/2")
# Sampling interval of the measured medians under the model (inverse-CDF draws, fixed seed).
import random
_rng = random.Random(1)
for n, trials, word in ((16, 200, "Sixteen"), (100, 100, "Hundred"), (1000, 30, "Thousand"), (10000, 10, "TenK")):
    meds = []
    for _ in range(2000):
        xs = sorted(grind_q(n, _rng.random()) for _ in range(trials))
        meds.append((xs[(trials - 1) // 2] + xs[trials // 2]) / 2)
    meds.sort()
    macro(f"EthreeModelLo{word}", fmt(meds[100]), f"analysis: 5th pct of simulated sample median, N={n}, {trials} trials, 2000 reps")
    macro(f"EthreeModelHi{word}", fmt(meds[1899]), f"analysis: 95th pct of simulated sample median, N={n}, {trials} trials, 2000 reps")
c4 = 0.5 ** 0.25
macro("EthreeModelFactor", fmt(c4 / (1 - c4), 1), "analysis: large-N median keys / N = c/(1-c), c = 2^(-1/4)")
if e3:
    macro("EthreeModelSecTenK", fmt(grind_q(10000, 0.5) / rate, 1), "analysis: model median keys at N=1e4 / EthreeRate")
    macro("EthreeModelSecTenKNinety", fmt(grind_q(10000, 0.9) / rate, 0), "analysis: model p90 keys at N=1e4 / EthreeRate")
    day = grind_q(10000, 0.5 ** (1 / 96))  # each key tested against all 96 bucket keys: cost = max of 96 draws
    macro("EthreeModelDayKeys", fmt(day / 1e6, 1), "analysis: median of max over 96 bucket keys, N=1e4, million keys (F(x)^96 = 1/2)")
    macro("EthreeModelDayMin", fmt(day / rate / 60, 1), "analysis: EthreeModelDayKeys / EthreeRate, CPU-minutes")

# Veto amplification: honest false-rejection rate p (ASSUMPTION, illustrative 5%), f=2 (n=7, T=5).
p, f_ = 0.05, 2
n_ = 3 * f_ + 1
base = sum(math.comb(n_, j) * p ** j * (1 - p) ** (n_ - j) for j in range(f_ + 1, n_ + 1))
macro("EvetoP", "5", "ASSUMPTION: illustrative per-moderator false-rejection rate, %")
macro("EvetoBase", fmt(100 * base, 2), "analysis: P(>= f+1 of 3f+1 honest reject), f=2, p=5%, in %")
macro("EvetoAmp", fmt(100 * (1 - (1 - p) ** (2 * f_ + 1)), 0), "analysis: 1-(1-p)^(2f+1), f=2, p=5%, in %")

# ---------------------------------------------------------------- provenance and code size
state = open(os.path.join(RUNS, "code-state.txt")).read().split() if os.path.exists(os.path.join(RUNS, "code-state.txt")) else ["base", "unknown"]
macro("Commit", state[1], "experiments/results/code-state.txt (base commit; patch archived alongside)")


def loc(paths, test):
    total = 0
    for p in paths:
        for path in glob.glob(os.path.join(ROOT, p, "**", "*.go"), recursive=True):
            if path.endswith("_test.go") == test:
                total += sum(1 for _ in open(path))
    return total


core = ["core/libr/proto", "core/libr/p2p", "core/libr/wire", "core/libr/dbnode", "core/libr/moderator",
        "core/libr/forum", "core/libr/app", "core/libr/seeds", "core/libr/cmd", "core/db", "services/relay"]
macro("LocCore", fmt(round(loc(core, False), -2)), "wc -l of non-test .go in v2 protocol packages, core/db, services/relay (rounded to 100)")
macro("LocTest", fmt(round(loc(core, True), -2)), "wc -l of _test.go in the same packages (rounded to 100)")

with open(os.path.join(OUT, "results.tex"), "w") as f:
    f.write("% Generated by experiments/analyze.py. Do not edit by hand.\n")
    f.write("\n".join(macros) + "\n")
    # Any macro the text uses but no run produced renders visibly instead of breaking the build.
    for name in ["EoneQuorumFourWan", "EoneQuorumSevenWan", "EoneQuorumTenWan", "EoneLookupFourWan", "EoneQuorumShareFourWan", "EoneMedSevenWan", "EoneMedTenLossy",
             "EoneMedFourHet", "EoneMedTenHet", "EoneQuorumFourHet", "EoneQuorumTenHet", "EoneColdFourWan", "EoneRunLoFourWan", "EoneRunHiFourWan",
             "EoneMedDbThirty", "EoneMedDbFifty", "EoneLookupDbThirty", "EoneLookupDbFifty", "EtwbHeldThirteen", "EtwbGap", "EtwbHoldersMed",
             "EthreeLateMaxOk", "EthreeLateFail", "EthreeLateRuns", "EthreeScaleSixteen", "EthreeScaleHundred", "EthreeScaleThousand", "EthreeScaleTenK",
             "EthreeScaleNinetyTenK", "EthreeSecTenKNinety", "EfourHidden", "EfourBack", "EfourBackAuthor", "EfourBackCommittee", "EfourRestore", "EfourRestoreZero", "EtwbModelThirteen",
             "EoneMedFourWan", "EoneMedTenWan", "EoneMedFourLossy", "EoneMaxPninetyfiveWan", "EoneTenOverFour",
                 "EtwaAOkOne", "EtwaAOkTwo", "EtwaAOkThree", "EtwaAN", "EtwaAMedOne", "EtwaAMedTwo", "EtwaAMedThree",
                 "EtwbN", "EtwbFullUntil", "EtwbAtThirteen", "EthreeTriesMed", "EthreeRate", "EthreeSecTenK", "EthreeGetOk",
                 "EthreeRuns", "EfourTrials", "EfiveCertFour", "EfivePerVote", "EfiveBytesFour", "EfiveBytesTen", "Commit",
                 "LocCore", "LocTest"]:
        f.write(f"\\providecommand{{\\{name}}}{{\\textbf{{??}}}}\n")
for name in ("fig-latency.tex", "tab-phases.tex", "fig-churn.tex", "tab-eclipse.tex"):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        with open(p, "w") as f:
            f.write("% no data yet\n")
print(f"{len(macros)} macros -> {OUT}/results.tex")
