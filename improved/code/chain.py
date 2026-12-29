"""Chain from the chatbot's conversation records to Table 4 of the working paper
(Schanke, Burtch and Ray, MSI working paper 20-134, 2020).

Written from the paper by the census project. Never run on the authors' data.
Every open choice is a switch in settings.json, with its place in the paper.
"""
import json
import os
import sys

import numpy as np
import pandas as pd


def stop(msg):
    sys.stderr.write("STOP: " + msg + "\n")
    sys.exit(2)


def load_settings(path, overrides=None):
    with open(path) as f:
        raw = json.load(f)
    s = {k: v["value"] for k, v in raw.items() if not k.startswith("_")}
    for k, v in (overrides or {}).items():
        if k not in s:
            stop("unknown switch " + k)
        s[k] = v
    return s


def read_inputs(folder, s):
    cm = s["columns"]
    out = {}
    for part in ("conversations", "labels"):
        p = os.path.join(folder, cm[part]["file"])
        if not os.path.exists(p):
            stop("missing input file " + cm[part]["file"] + " in the inputs folder")
        df = pd.read_csv(p, dtype=str, keep_default_na=False, na_values=[""])
        need = [v for k, v in cm[part].items() if k != "file"]
        miss = [c for c in need if c not in df.columns]
        if miss:
            stop(part + ": missing columns " + ", ".join(miss))
        ren = {v: k for k, v in cm[part].items() if k != "file"}
        out[part] = df[need].rename(columns=ren)
    return out["conversations"], out["labels"]


def to_local(ts, s):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if t.isna().any():
        stop("unreadable time stamps: %d" % int(t.isna().sum()))
    return t.dt.tz_convert(s["time_zone"]).dt.tz_localize(None)


def build_sample(conv, labels, s):
    """Return the analysis table (one row per subject) and a log of counts."""
    log = []
    conv = conv.copy()
    log.append(("conversations in the log", len(conv)))
    if conv["conversation"].duplicated().any():
        stop("conversation id repeated in the conversation log: %d rows" % int(conv["conversation"].duplicated().sum()))
    conv["start_local"] = to_local(conv["start"], s)
    if s["first_conversation_only"] and not s["window_before_first"]:
        # first conversation ever, then the window: a user whose first conversation fell before the window drops out
        first = conv.sort_values(["user", "start_local", "conversation"], kind="mergesort").drop_duplicates("user", keep="first")
        conv = conv[conv["conversation"].isin(set(first["conversation"]))]
        log.append(("first conversation ever of each user (window_before_first = false)", len(conv)))
    lo = pd.Timestamp(s["window_start"])
    hi = pd.Timestamp(s["window_end"])
    inwin = (conv["start_local"] >= lo) & (conv["start_local"] <= hi)
    conv = conv[inwin]
    log.append(("conversations in the window (%s, %s)" % (s["window_start"][:10], s["window_end"][:10]), len(conv)))
    log.append(("distinct users in the window", conv["user"].nunique()))

    # offer, uncentred deviation from the retailer's baseline (page 14)
    conv["offer_dev"] = pd.to_numeric(conv["offer_per_item"], errors="coerce") - float(s["baseline_offer"])
    all_conv_mean = conv["offer_dev"].mean()

    if s["first_conversation_only"]:
        conv = conv.sort_values(["user", "start_local", "conversation"], kind="mergesort")
        conv = conv.drop_duplicates("user", keep="first")
    log.append(("subjects kept (first conversation of each user)", len(conv)))

    # conversion: a shipping label issued (page 18). Collapse reprints to one flag.
    if s["conversion_scope"] == "kept_conversation":
        lab = labels[["conversation"]].drop_duplicates()
        lab["converted"] = 1
        conv = conv.merge(lab, on="conversation", how="left", validate="one_to_one")
    elif s["conversion_scope"] == "any_conversation_of_user":
        lab = labels[["user"]].drop_duplicates()
        lab["converted"] = 1
        conv = conv.merge(lab, on="user", how="left", validate="many_to_one")
    else:
        stop("unknown conversion_scope")
    conv["converted"] = conv["converted"].fillna(0).astype(int)

    flags = ["social_presence", "delay", "humor"]
    for f in flags:
        v = pd.to_numeric(conv[f], errors="coerce")
        if v.isna().any():
            stop("blank or unreadable %s flag in %d kept conversations" % (f, int(v.isna().sum())))
        if not v.isin([0, 1]).all():
            stop("%s flag not 0/1" % f)
        conv[f] = v.astype(int)
    conv["count"] = conv[flags].sum(axis=1)

    nblank = int(conv["offer_dev"].isna().sum())
    log.append(("kept subjects with no recorded offer", nblank))
    if nblank and s["missing_offer"] == "stop":
        stop("%d kept subjects have no recorded offer" % nblank)
    reg = conv[conv["offer_dev"].notna()].copy()
    log.append(("subjects in the regression (N)", len(reg)))

    if s["centre_on"] == "regression_sample":
        reg["cash_offer"] = reg["offer_dev"] - reg["offer_dev"].mean()
    elif s["centre_on"] == "all_conversations":
        reg["cash_offer"] = reg["offer_dev"] - all_conv_mean
    elif s["centre_on"] == "none":
        reg["cash_offer"] = reg["offer_dev"]
    else:
        stop("unknown centre_on")
    for k in (1, 2, 3):
        reg["t%d" % k] = (reg["count"] == k).astype(float)
    return reg, log


def ols_robust(y, X, se_type):
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    if se_type == "HC3":
        h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
        w = e ** 2 / (1 - h) ** 2
    else:
        w = e ** 2
    V = XtX_inv @ (X.T * w) @ X @ XtX_inv
    if se_type == "HC1":
        V = V * n / (n - k)
    elif se_type not in ("HC0", "HC3"):
        stop("unknown se_type")
    r2 = 1 - (e @ e) / (((y - y.mean()) ** 2).sum())
    R = np.eye(k)[1:]  # all slopes, constant in column 0
    rb = R @ b
    RVR = R @ V @ R.T
    if np.linalg.matrix_rank(RVR) < k - 1:
        # a group with no conversion makes the robust covariance singular; Stata would drop
        # constraints. We report no F rather than a number from a singular matrix.
        sys.stderr.write("NOTE: robust covariance of the slopes is singular; F not reported\n")
        F = float("nan")
    else:
        F = float(rb @ np.linalg.inv(RVR) @ rb) / (k - 1)
    return b, np.sqrt(np.diag(V)), r2, F, (k - 1, n - k)


def table4(reg, s):
    y = reg["converted"].to_numpy(float)
    one = np.ones(len(reg))
    cols1 = ["t1", "t2", "t3", "cash_offer"]
    X1 = np.column_stack([one] + [reg[c].to_numpy(float) for c in cols1])
    names1 = ["Intercept", "1 Treatment", "2 Treatments", "3 Treatments", "Cash Offer"]
    for k in (1, 2, 3):
        reg["t%d_x_offer" % k] = reg["t%d" % k] * reg["cash_offer"]
    cols2 = cols1 + ["t1_x_offer", "t2_x_offer", "t3_x_offer"]
    X2 = np.column_stack([one] + [reg[c].to_numpy(float) for c in cols2])
    names2 = names1 + ["1 Treatment x Cash Offer", "2 Treatments x Cash Offer", "3 Treatments x Cash Offer"]
    rows = []
    for col, X, names in ((1, X1, names1), (2, X2, names2)):
        b, se, r2, F, df = ols_robust(y, X, s["se_type"])
        for nm, bb, ss in zip(names, b, se):
            rows.append((col, nm, bb, ss))
        rows.append((col, "R2", r2, np.nan))
        rows.append((col, "F", F, np.nan))
        rows.append((col, "F df1", df[0], np.nan))
        rows.append((col, "F df2", df[1], np.nan))
        rows.append((col, "Observations", len(y), np.nan))
    return pd.DataFrame(rows, columns=["column", "term", "estimate", "robust_se"])
