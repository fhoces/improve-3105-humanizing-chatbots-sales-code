"""Made-up input files shaped like the records the paper describes (pages 13 to 18).

    python3 test/make_fake.py <out folder> [--seed N] [--users N] [--blank-flag]

Writes conversations.csv (one row per conversation, in time order, times in UTC),
labels.csv (one row per shipping label printed; reprints repeat a conversation) and
key.csv, the generator's own answer: for each subject that must enter the regression,
the kept conversation, its conversion flag, its treatment count and its offer deviation.
The key is built from the generator's construction, not by the chain's code.

No printed value of the paper (counts, shares, coefficients) is used. The feature draw
probability (one half) and the conversion rule are the generator's own. The offer
perturbation follows the design stated on page 14 (normal, mean 0, variance 0.5, added
to a $3.50 per-item baseline).
"""
import argparse
import os

import numpy as np
import pandas as pd

CT = "America/Chicago"


def ts_utc(local):
    return pd.Timestamp(local).tz_localize(CT).tz_convert("UTC")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--users", type=int, default=400)
    ap.add_argument("--blank-flag", action="store_true", help="blank one kept flag (the chain must stop)")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)

    start = ts_utc("2018-11-16 00:00")
    span = (ts_utc("2018-12-31 23:59") - start).total_seconds()
    conv, labels, key = [], [], []
    used = set()

    def new_id(width):
        while True:
            x = "".join(rng.choice(list("0123456789"), width))
            if x[0] != "0" and x not in used:
                used.add(x)
                return x

    def offer():
        return round(3.50 + rng.normal(0, np.sqrt(0.5)), 2)

    def outcome(count, dev):
        # the generator's own rule, unrelated to the paper's estimates
        p = min(max(0.07 + 0.05 * count + 0.04 * dev, 0.0), 0.9)
        return rng.random() < p

    def add_conv(user, t, flags, off, converted, items_blank=False):
        cid = new_id(12)
        items = "" if items_blank else str(int(rng.integers(1, 31)))
        if converted and items == "":
            items = str(int(rng.integers(1, 31)))
        conv.append(dict(user_id=user, conversation_id=cid, started_at=t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                         social_presence=flags[0], delay=flags[1], humor=flags[2],
                         offer_per_item="" if off is None else "%.2f" % off, n_items=items))
        if converted:
            t_lab = t + pd.Timedelta(minutes=int(rng.integers(4, 40)))
            labels.append(dict(user_id=user, conversation_id=cid, issued_at=t_lab.strftime("%Y-%m-%dT%H:%M:%SZ")))
            if rng.random() < 0.3:  # a reprint of the same label
                t2 = t_lab + pd.Timedelta(hours=int(rng.integers(1, 48)))
                labels.append(dict(user_id=user, conversation_id=cid, issued_at=t2.strftime("%Y-%m-%dT%H:%M:%SZ")))
        return cid

    def flags_draw():
        return tuple(int(x) for x in (rng.random(3) < 0.5))

    for i in range(a.users):
        user = new_id(16)
        flags = flags_draw()
        t0 = start + pd.Timedelta(seconds=float(rng.uniform(0, span * 0.97)))
        off0 = offer()
        dev0 = off0 - 3.50
        conv0 = outcome(sum(flags), dev0)
        blank_items = (not conv0) and rng.random() < 0.3
        cid = add_conv(user, t0, flags, off0, conv0, blank_items)
        key.append(dict(conversation=cid, user=user, converted=int(conv0), count=sum(flags), offer_dev=dev0))
        # returning customers: later conversations, same features, a new offer
        if rng.random() < 0.15:
            for j in range(int(rng.integers(1, 3))):
                t = t0 + pd.Timedelta(hours=float(rng.uniform(2, 24 * 20)))
                # a later conversation converts more often, so keeping it would show
                add_conv(user, t, flags, offer(), rng.random() < 0.5)

    # planted cases near the rules (each tests one rule)
    # 1. before the window in Central time, inside it in UTC: must be left out
    u = new_id(16)
    add_conv(u, ts_utc("2018-11-15 22:30"), (1, 1, 1), offer(), True)
    # 2. late on 31 December in Central time (1 January in UTC): must be kept
    u = new_id(16)
    f = (1, 1, 1)
    o = offer()
    cid = add_conv(u, ts_utc("2018-12-31 21:15"), f, o, False)
    key.append(dict(conversation=cid, user=u, converted=0, count=3, offer_dev=o - 3.50))
    # 3. a test conversation before the window, then a real one inside: the inside one is kept
    u = new_id(16)
    add_conv(u, ts_utc("2018-11-15 20:00"), (0, 0, 0), offer(), False)
    o = offer()
    cid = add_conv(u, ts_utc("2018-11-20 13:05"), (0, 1, 1), o, True)
    key.append(dict(conversation=cid, user=u, converted=1, count=2, offer_dev=o - 3.50))
    # 4. returning customers who convert only in a later conversation: their subject row is not a conversion
    for k in range(6):
        u = new_id(16)
        f = flags_draw()
        o = offer()
        t0 = start + pd.Timedelta(days=int(rng.integers(1, 40)), hours=int(rng.integers(0, 23)))
        cid = add_conv(u, t0, f, o, False)
        key.append(dict(conversation=cid, user=u, converted=0, count=sum(f), offer_dev=o - 3.50))
        add_conv(u, t0 + pd.Timedelta(days=1, minutes=17), f, offer(), True)
    # 5. a subject with no recorded offer: kept as a subject, out of the regression (323 against 324)
    u = new_id(16)
    add_conv(u, ts_utc("2018-12-02 10:40"), (1, 0, 1), None, False, True)
    # 6. a conversation after the window: left out
    u = new_id(16)
    add_conv(u, ts_utc("2019-01-01 00:20"), (0, 0, 1), offer(), True)
    # 7. optional blank flag in a kept conversation
    if a.blank_flag:
        conv[0]["delay"] = ""

    cdf = pd.DataFrame(conv).sort_values("started_at", kind="mergesort")
    ldf = pd.DataFrame(labels).sort_values("issued_at", kind="mergesort")
    cdf.to_csv(os.path.join(a.out, "conversations.csv"), index=False)
    ldf.to_csv(os.path.join(a.out, "labels.csv"), index=False)
    pd.DataFrame(key).to_csv(os.path.join(a.out, "key.csv"), index=False, float_format="%.10g")
    print("made-up files: %d conversations, %d label rows, %d subjects in the key" % (len(cdf), len(ldf), len(key)))


if __name__ == "__main__":
    main()
