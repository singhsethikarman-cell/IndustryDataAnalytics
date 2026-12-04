"""The numbers behind the dashboard: on-target share, efficiency by 10-minute block, ridge model, machine influence, actions.
Same method as the browser pages, so the results match."""
import numpy as np

from .data import KEEP, NODES, NODE_NAME, classify, pretty

BLOCK = 600          # rows in one efficiency block (10 minutes at 1 Hz)
LAMBDA = 1000.0      # ridge strength


def out_name(st, k):
    return "Stage%d.Output.Measurement%d.U.Actual" % (st, k)


def sp_name(st, k):
    return "Stage%d.Output.Measurement%d.U.Setpoint" % (st, k)


def target(D, st, k):
    """The setpoint is read from the first row, like the browser pages do."""
    return float(D.cols[sp_name(st, k)][0])


def measure_stats(D, tol):
    """For each of the 6 outputs: target, average, and the share of time within +/- tol of target."""
    res = {1: [], 2: []}
    for st in (1, 2):
        for j, k in enumerate(KEEP[st]):
            a, sp = D.cols[out_name(st, k)][D.valid], target(D, st, k)
            within = np.abs(a - sp) <= tol * abs(sp)
            res[st].append(dict(k=k, j=j, sp=sp, mean=float(a.mean()), within=float(within.mean())))
    return res


# ---------- ridge model ----------
def _feats_stage1(cl):
    return [c["name"] for c in cl if c["kind"] in ("raw", "controlled", "uncontrolled", "ambient") and c["node"] in ("m1", "m2", "m3", "cb", "amb")]


def _feats_stage2(cl):
    return [c["name"] for c in cl if (c["kind"] in ("raw", "controlled", "uncontrolled") and c["node"] in ("m4", "m5")) or (c["kind"] == "output" and c["stage"] == 1)]


def fit_stage(D, feat_names, target_names, lam=LAMBDA):
    """Ridge regression. Trains on 3 of every 4 ten-minute blocks and tests on the 4th (a blocked split, not random rows)."""
    idx = np.nonzero(D.valid)[0]
    is_test = (idx // BLOCK) % 4 == 3
    tr, te = idx[~is_test], idx[is_test]
    X = np.column_stack([D.cols[f] for f in feat_names])
    mu, sd = X[tr].mean(0), X[tr].std(0)
    keep = sd > 1e-3 * np.maximum(np.abs(mu), 1e-9) + 1e-9      # drop columns that never move
    clip = lambda r: np.clip((X[r][:, keep] - mu[keep]) / sd[keep], -5, 5)
    Ztr, Zte = clip(tr), clip(te)
    p = int(keep.sum())
    G = Ztr.T @ Ztr + lam * np.eye(p)
    L = np.linalg.cholesky(G)
    res = []
    for tn in target_names:
        y = D.cols[tn]
        ym = y[tr].mean()
        b = Ztr.T @ (y[tr] - ym)
        w = np.linalg.solve(L.T, np.linalg.solve(L, b))
        pred = ym + Zte @ w
        t = y[te]
        res.append(dict(w=w, ym=float(ym), r2=float(1 - ((t - pred) ** 2).sum() / ((t - ym) ** 2).sum()),
                        mae=float(np.abs(t - pred).mean()), base=float(np.abs(t - ym).mean())))
    kept = [f for f, k in zip(feat_names, keep) if k]
    return dict(kept_names=kept, kept=p, total=len(feat_names), n_train=len(tr), n_test=len(te), res=res)


def influence(fit, cl):
    """Which machine's readings carry the most weight in the outputs that are predictable (weighted by R-squared)."""
    by = {c["name"]: c for c in cl}
    g, v = {}, {}
    for t in fit["res"]:
        wt = max(t["r2"], 0.0)
        for nm, w in zip(fit["kept_names"], t["w"]):
            c = by[nm]
            grp = "s1" if c["kind"] == "output" else c["node"]
            g[grp] = g.get(grp, 0) + wt * abs(w)
            v[nm] = v.get(nm, 0) + wt * abs(w)
    tot = sum(g.values()) or 1.0
    g = {k: float(x / tot) for k, x in g.items()}
    top = [k for k, _ in sorted(v.items(), key=lambda e: -e[1])[:5]]
    return dict(groups=g, top=top)


def analyze(D, tol=0.10):
    """Run everything once: classify columns, fit both stage models, work out influence."""
    cl = classify(D.names)
    f1 = fit_stage(D, _feats_stage1(cl), [out_name(1, k) for k in KEEP[1]])
    f2 = fit_stage(D, _feats_stage2(cl), [out_name(2, k) for k in KEEP[2]])
    return dict(cl=cl, fit={1: f1, 2: f2}, inf={1: influence(f1, cl), 2: influence(f2, cl)})


# ---------- efficiency ----------
def eff_stats(D, A, st, k, tol):
    """Efficiency numbers for one output: share on target, average miss, every 10-minute block, best and worst block."""
    a, sp = D.cols[out_name(st, k)], target(D, st, k)
    blocks, on, n, ae = [], 0, 0, 0.0
    for s in range(0, D.n, BLOCK):
        seg, ok = a[s:s + BLOCK], D.valid[s:s + BLOCK]
        c = int(ok.sum())
        if not c:
            continue
        d = np.abs(seg[ok] - sp)
        w = int((d <= tol * abs(sp)).sum())
        ae += float(d.sum()); on += w; n += c
        if c >= BLOCK / 2:
            blocks.append(dict(start=s // 60, share=w / c))
    order = sorted(blocks, key=lambda b: b["share"])
    rs = A["fit"][st]["res"][KEEP[st].index(k)]
    return dict(stage=st, k=k, tol=tol, sp=sp, share=on / n, miss=ae / n / abs(sp), blocks=blocks,
                best=order[-1], worst=order[0], r2=rs["r2"], cut=1 - rs["mae"] / rs["base"],
                flat=max(b["share"] for b in blocks) < 0.1)


def level_series(D, st, k, step=60):
    """1-minute averages of one output, used when it is almost never on target (bars would all be zero)."""
    a, ok = D.cols[out_name(st, k)], D.valid
    m = D.n // step
    xs, ys = [], []
    for i in range(m):
        o = ok[i * step:(i + 1) * step]
        if o.any():
            xs.append(i); ys.append(float(a[i * step:(i + 1) * step][o].mean()))
    return dict(x=xs, y=ys)


def column_series(D, name, step=60):
    """Any column, averaged over `step` seconds, for a line chart."""
    a = D.cols[name]
    m = D.n // step
    return [float(v) for v in a[:m * step].reshape(m, step).mean(1)]


# ---------- what to do ----------
def pc(x, d=0):
    return ("%." + str(d) + "f%%") % (x * 100)


def actions(D, A, tol):
    """Issues and what to do about them, with the numbers behind each. Sorted by size of the gap."""
    ms = measure_stats(D, tol)
    s1, s2 = ms[1], ms[2]
    avg = lambda a: sum(x["within"] for x in a) / len(a)
    out = []
    worst = min(s1, key=lambda m: m["within"])
    r2 = A["fit"][1]["res"][worst["j"]]["r2"]
    def owner(nm):
        c = next(c for c in A["cl"] if c["name"] == nm)
        return NODE_NAME[c["node"]].lower()
    drv = ", ".join("%s (%s)" % (pretty(n), owner(n)) for n in A["inf"][1]["top"][:2])
    out.append(dict(issue="An output is far from its target",
        evidence="Measurement %d is within %s of its target only %s of the time (average %.1f, target %.1f)." % (worst["k"], pc(tol), pc(worst["within"]), worst["mean"], worst["sp"]),
        action=("Hold the machine readings that move it most steadier: %s." % drv) if r2 > 0.2 else
               "The machine data does not explain it (R² %.2f). Check the sensor calibration and add sensors earlier in the line." % r2,
        gap=1 - worst["within"]))
    a1, a2 = avg(s1), avg(s2)
    same = abs(a1 - a2) < 0.03
    out.append(dict(issue="Stage 1 and Stage 2 are about equally off target" if same else "Stage 2 is further off target than Stage 1" if a2 < a1 else "Stage 2 stays closer to target than Stage 1",
        evidence="Average time on target (3 measurements each): Stage 1 %s, Stage 2 %s." % (pc(a1), pc(a2)),
        action="Work on both stages. Start with Machines 1 to 3, since Stage 2 starts from the Stage 1 output." if same else
               "Look at Machines 4 and 5 first. Stage 1 errors carry through to them." if a2 < a1 else
               "Leave Machines 4 and 5 alone and put the effort into Stage 1.",
        gap=0.05 if same else max(0.0, a1 - a2)))
    top = max(((g, v) for g, v in A["inf"][1]["groups"].items() if g != "amb"), key=lambda e: e[1])
    tn = NODE_NAME[top[0]]
    out.append(dict(issue="One machine matters most in Stage 1",
        evidence="%s holds %s of the weight in the model that predicts the Stage 1 outputs." % (tn, pc(top[1])),
        action="Keep %s steadier. That helps Stage 1 the most." % tn, gap=top[1]))
    allm = [(1, m) for m in s1] + [(2, m) for m in s2]
    off = [x for x in allm if x[1]["within"] < 0.2]
    out.append(dict(issue="Outputs that almost never hit target",
        evidence="%d of the 6 are on target less than 20%% of the time: %s." % (len(off), ", ".join("Stage %d measurement %d (average %.1f, target %.1f)" % (st, m["k"], m["mean"], m["sp"]) for st, m in off)),
        action="Check the target values and the sensors first. If those are fine, the machine settings need to change.", gap=len(off) / 6))
    out.append(dict(issue="Missing readings",
        evidence="%s of %s seconds (%s) have a target of zero, so we left them out of every number." % (format(D.dropouts, ","), format(D.n, ","), pc(D.dropouts / D.n, 1)),
        action="Fix the data capture so these seconds get recorded.", gap=D.dropouts / D.n))
    return sorted(out, key=lambda a: -a["gap"])


# ---------- one call that gives the dashboard everything ----------
def summary(D, A, tol):
    ms = measure_stats(D, tol)
    avg = lambda a: sum(x["within"] for x in a) / len(a)
    best = max(((KEEP[1][j], r["r2"]) for j, r in enumerate(A["fit"][1]["res"])), key=lambda e: e[1])
    g1 = A["inf"][1]["groups"]
    top = max(((g, v) for g, v in g1.items() if g != "amb"), key=lambda e: e[1])
    stage = lambda st: dict(kept=A["fit"][st]["kept"], total=A["fit"][st]["total"], n_train=A["fit"][st]["n_train"], n_test=A["fit"][st]["n_test"],
                            r2=[r["r2"] for r in A["fit"][st]["res"]], influence=A["inf"][st]["groups"],
                            top=[dict(name=n, pretty=pretty(n)) for n in A["inf"][st]["top"]])
    return dict(
        tol=tol,
        data=dict(rows=D.n, columns=len(D.names), dropouts=D.dropouts, used=D.n - D.dropouts, first=D.first, last=D.last),
        kpi=dict(stage1=avg(ms[1]), stage2=avg(ms[2]), best_r2=best[1], best_k=best[0], top_machine=NODE_NAME[top[0]], top_share=top[1]),
        measures=ms, model={1: stage(1), 2: stage(2)}, nodes=[dict(id=n["id"], name=n["name"], stage=n["stage"]) for n in NODES])
