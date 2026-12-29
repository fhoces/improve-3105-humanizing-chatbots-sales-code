"""Tests of the chain on made-up files, and the planted errors that must fail them.

    python3 test/run_tests.py [--planted]

Writes out/checks.txt (and test/RESULTS.txt with --planted).
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOL = 0.000005
SEEDS = (11, 12, 13)

# planted errors: (name, file, old text, new text)
PLANTED = [
    ("P1 keep last conversation", "chain.py", 'conv = conv.drop_duplicates("user", keep="first")', 'conv = conv.drop_duplicates("user", keep="last")'),
    ("P2 repeated conversations kept", "chain.py", 'if s["first_conversation_only"]:', "if False:"),
    ("P3 window in UTC", "chain.py", 'tz_convert(s["time_zone"])', 'tz_convert("UTC")'),
    ("P4 labels joined on user id", "chain.py",
     'lab = labels[["conversation"]].drop_duplicates()\n        lab["converted"] = 1\n        conv = conv.merge(lab, on="conversation", how="left", validate="one_to_one")',
     'lab = labels[["user"]].drop_duplicates()\n        lab["converted"] = 1\n        conv = conv.merge(lab, on="user", how="left")'),
    ("P5 label reprints not collapsed", "chain.py",
     'lab = labels[["conversation"]].drop_duplicates()\n        lab["converted"] = 1\n        conv = conv.merge(lab, on="conversation", how="left", validate="one_to_one")',
     'lab = labels[["conversation"]].copy()\n        lab["converted"] = 1\n        conv = conv.merge(lab, on="conversation", how="left")'),
    ("P6 blank offer filled with 0", "chain.py",
     'conv["offer_dev"] = pd.to_numeric(conv["offer_per_item"], errors="coerce") - float(s["baseline_offer"])',
     'conv["offer_dev"] = pd.to_numeric(conv["offer_per_item"], errors="coerce").fillna(float(s["baseline_offer"])) - float(s["baseline_offer"])'),
    ("P7 3 Treatments coded as count >= 2", "chain.py",
     'reg["t%d" % k] = (reg["count"] == k).astype(float)',
     'reg["t%d" % k] = ((reg["count"] >= 2) if k == 3 else (reg["count"] == k)).astype(float)'),
    ("P8 offer centred over all conversations", "chain.py",
     'reg["cash_offer"] = reg["offer_dev"] - reg["offer_dev"].mean()',
     'reg["cash_offer"] = reg["offer_dev"] - all_conv_mean'),
    ("P9 HC0 in place of HC1", "settings.json", '"value": "HC1"', '"value": "HC0"'),
    # added by the second check: both passed every check before the edge rows were added
    ("C1 time zone Eastern in place of Central", "settings.json", '"value": "America/Chicago"', '"value": "America/New_York"'),
    ("C2 labels kept only if issued inside the window", "chain.py",
     'lab = labels[["conversation"]].drop_duplicates()',
     'lab = labels[to_local(labels["issued"], s) <= pd.Timestamp(s["window_end"])][["conversation"]].drop_duplicates()'),
]


def run_chain(code_dir, inputs, out, extra=()):
    cmd = [sys.executable, os.path.join(code_dir, "run_all.py"), inputs, "--out", out] + list(extra)
    return subprocess.run(cmd, capture_output=True, text=True)


def independent(key):
    """Our second computation, from the generator's key with statsmodels."""
    k = key.copy()
    k["co"] = k["offer_dev"] - k["offer_dev"].mean()
    X = pd.DataFrame({"const": np.ones(len(k))})
    for c in (1, 2, 3):
        X["t%d" % c] = (k["count"] == c).astype(float)
    X["co"] = k["co"]
    res = {}
    r1 = sm.OLS(k["converted"].astype(float), X).fit(cov_type="HC1")
    X2 = X.copy()
    for c in (1, 2, 3):
        X2["t%dco" % c] = X["t%d" % c] * X["co"]
    r2 = sm.OLS(k["converted"].astype(float), X2).fit(cov_type="HC1")
    names = ["Intercept", "1 Treatment", "2 Treatments", "3 Treatments", "Cash Offer",
             "1 Treatment x Cash Offer", "2 Treatments x Cash Offer", "3 Treatments x Cash Offer"]
    for col, r in ((1, r1), (2, r2)):
        for nm, b, se in zip(names, r.params, r.bse):
            res[(col, nm)] = (b, se)
        q = len(r.params) - 1
        R = np.eye(len(r.params))[1:]
        res[(col, "R2")] = (r.rsquared, np.nan)
        res[(col, "F")] = (float(np.squeeze(r.f_test(R).fvalue)), np.nan)
        res[(col, "F df2")] = (r.df_resid, np.nan)
        res[(col, "Observations")] = (r.nobs, np.nan)
    return res


def add_edge_rows(inp):
    """Added by the second check: rows one half hour from each end of the window in Central time, and a label
    issued after the window for a conversation inside it. A one-hour error of time zone (Eastern in place of
    Central) or a filter of labels by their time of issue passed every other check."""
    ct = lambda s: pd.Timestamp(s).tz_localize("America/Chicago").tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    conv = pd.read_csv(os.path.join(inp, "conversations.csv"), dtype=str, keep_default_na=False)
    lab = pd.read_csv(os.path.join(inp, "labels.csv"), dtype=str, keep_default_na=False)
    key = pd.read_csv(os.path.join(inp, "key.csv"), dtype={"conversation": str, "user": str})
    rows = [  # user, conversation, local start, flags, offer, label issued (local) or None, kept
        ("9100000000000001", "910000000001", "2018-11-15 23:30", (1, 0, 0), 3.60, "2018-11-15 23:50", False),
        ("9100000000000002", "910000000002", "2018-11-16 00:30", (1, 1, 0), 3.90, None, True),
        ("9100000000000003", "910000000003", "2018-12-31 23:30", (0, 1, 0), 3.20, "2019-01-01 00:10", True),
        ("9100000000000004", "910000000004", "2019-01-01 00:30", (0, 0, 1), 3.40, "2019-01-01 00:50", False),
    ]
    for u, c, t, f, o, li, kept in rows:
        conv.loc[len(conv)] = [u, c, ct(t), str(f[0]), str(f[1]), str(f[2]), "%.2f" % o, "5"]
        if li:
            lab.loc[len(lab)] = [u, c, ct(li)]
        if kept:
            key.loc[len(key)] = [c, u, int(li is not None), sum(f), o - 3.50]
    conv.sort_values("started_at", kind="mergesort").to_csv(os.path.join(inp, "conversations.csv"), index=False)
    lab.sort_values("issued_at", kind="mergesort").to_csv(os.path.join(inp, "labels.csv"), index=False)
    key.to_csv(os.path.join(inp, "key.csv"), index=False, float_format="%.10g")


def checks_for(code_dir, seed, tmp, edge=False):
    """Return a list of (check, ours, expected, passed)."""
    inp = os.path.join(tmp, "in%d%s" % (seed, "e" if edge else ""))
    out = os.path.join(tmp, "out%d%s" % (seed, "e" if edge else ""))
    subprocess.run([sys.executable, os.path.join(HERE, "make_fake.py"), inp, "--seed", str(seed)],
                   check=True, capture_output=True)
    if edge:
        add_edge_rows(inp)
    key = pd.read_csv(os.path.join(inp, "key.csv"), dtype={"conversation": str, "user": str})
    r = run_chain(code_dir, inp, out)
    if r.returncode != 0:
        return [("seed %d chain runs" % seed, "stopped", "runs", False)]
    samp = pd.read_csv(os.path.join(out, "analysis_sample.csv"), dtype={"conversation": str, "user": str})
    t4 = pd.read_csv(os.path.join(out, "table4.tsv"), sep="\t")
    rows = []
    rows.append(("seed %d N" % seed, len(samp), len(key), len(samp) == len(key)))
    rows.append(("seed %d kept conversation ids" % seed, "same" if set(samp.conversation) == set(key.conversation) else "differ",
                 "same", set(samp.conversation) == set(key.conversation)))
    m = samp.merge(key, on="conversation", how="inner", suffixes=("", "_key"))
    ok = len(m) == len(key) and (m.converted == m.converted_key).all()
    rows.append(("seed %d conversions" % seed, int(samp.converted.sum()), int(key.converted.sum()), bool(ok)))
    ok = len(m) == len(key) and (m["count"] == m["count_key"]).all()
    rows.append(("seed %d treatment counts" % seed, "same" if ok else "differ", "same", bool(ok)))
    ind = independent(key)
    for (col, nm), (b, se) in ind.items():
        sel = t4[(t4.column == col) & (t4.term == nm)]
        if nm == "F df2":
            sel = t4[(t4.column == col) & (t4.term == "F df2")]
        ours = sel.estimate.iloc[0]
        rows.append(("seed %d col %d %s" % (seed, col, nm), "%.8f" % ours, "%.8f" % b, abs(ours - b) < TOL))
        if not np.isnan(se):
            o = sel.robust_se.iloc[0]
            rows.append(("seed %d col %d %s SE" % (seed, col, nm), "%.8f" % o, "%.8f" % se, abs(o - se) < TOL))
    return rows


def stop_checks(code_dir, tmp):
    rows = []
    inp = os.path.join(tmp, "blankflag")
    subprocess.run([sys.executable, os.path.join(HERE, "make_fake.py"), inp, "--blank-flag"], check=True, capture_output=True)
    r = run_chain(code_dir, inp, os.path.join(tmp, "o1"))
    rows.append(("blank feature flag stops the run", r.returncode, 2, r.returncode == 2 and "STOP" in r.stderr))
    inp2 = os.path.join(tmp, "in11")
    r = run_chain(code_dir, inp2, os.path.join(tmp, "o2"), ["--set", "missing_offer=\"stop\""])
    rows.append(("missing_offer=stop stops on the blank offer", r.returncode, 2, r.returncode == 2 and "STOP" in r.stderr))
    empty = os.path.join(tmp, "empty")
    os.makedirs(empty, exist_ok=True)
    r = run_chain(code_dir, empty, os.path.join(tmp, "o3"))
    rows.append(("missing input file stops the run", r.returncode, 2, r.returncode == 2 and "missing input" in r.stderr))
    return rows


def all_checks(code_dir):
    tmp = tempfile.mkdtemp(prefix="t3105-")
    try:
        rows = []
        for sd in SEEDS:
            rows += checks_for(code_dir, sd, tmp)
        rows += [("edge rows, " + r[0],) + tuple(r[1:]) for r in checks_for(code_dir, SEEDS[0], tmp, edge=True)]
        rows += stop_checks(code_dir, tmp)
        return rows
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def paper_consistency():
    """Arithmetic on printed values only (test/targets.tsv), no data."""
    t = pd.read_csv(os.path.join(HERE, "targets.tsv"), sep="\t").set_index("name")["value"]
    rows = []
    s = t["mean_social_presence"] + t["mean_delay"] + t["mean_humor"]
    rows.append(("paper: feature means sum to treatment count mean", "%.2f" % s, "%.2f" % t["mean_treatment_count"],
                 round(s, 2) == t["mean_treatment_count"]))
    n = int(t["N_table4"])
    c = round(t["mean_conversion"] * n)
    rows.append(("paper: conversion mean is a whole count of N (Table 3)", "%d of %d = %.4f" % (c, n, c / n),
                 "%.4f" % t["mean_conversion"], round(c / n, 4) == t["mean_conversion"]))
    rows.append(("paper: F df2 equals N - k with N of Table 4 (side point)", n - 5, int(t["F_df2_col1"]),
                 n - 5 == int(t["F_df2_col1"])))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--planted", action="store_true")
    a = ap.parse_args()
    code = os.path.join(ROOT, "code")
    rows = all_checks(code)
    pc = paper_consistency()
    with open(os.path.join(ROOT, "out", "checks.txt"), "w") as f:
        f.write("Checks on made-up files (seeds %s). Ours against the generator's key and an independent statsmodels fit.\n" % (SEEDS,))
        for r in rows:
            f.write("%s\t%s\t%s\t%s\n" % (r[0], r[1], r[2], "passed" if r[3] else "FAILED"))
        f.write("\nArithmetic on printed values of the paper (no data; the third is expected to fail, see the report)\n")
        for r in pc:
            f.write("%s\t%s\t%s\t%s\n" % (r[0], r[1], r[2], "passed" if r[3] else "FAILED"))
    nfail = sum(not r[3] for r in rows)
    print("chain checks: %d of %d passed" % (len(rows) - nfail, len(rows)))
    print("paper arithmetic:", ["passed" if r[3] else "FAILED" for r in pc])
    if not a.planted:
        return
    lines = ["Planted errors: each is applied to a copy of code/ and must fail at least one check."]
    for name, fn, old, new in PLANTED:
        tmp = tempfile.mkdtemp(prefix="p3105-")
        try:
            cdir = os.path.join(tmp, "code")
            shutil.copytree(code, cdir)
            p = os.path.join(cdir, fn)
            txt = open(p).read()
            if txt.count(old) != 1:
                lines.append("%s\tNOT APPLIED (text not found once)" % name)
                continue
            open(p, "w").write(txt.replace(old, new))
            rr = all_checks(cdir)
            bad = [r[0] for r in rr if not r[3]]
            lines.append("%s\t%s\t%d checks failed; first: %s" % (name, "caught" if bad else "NOT CAUGHT", len(bad),
                                                               bad[0] if bad else "-"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    open(os.path.join(HERE, "RESULTS.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
