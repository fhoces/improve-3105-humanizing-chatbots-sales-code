"""One command for the whole chain.

    python3 code/run_all.py <inputs folder> [--out <folder>] [--set switch=json_value ...]

Reads the conversation log and the shipping labels named in code/settings.json,
builds the analysis sample and estimates both columns of Table 4.
Never run on the authors' data: tested on made-up files only (test/).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "out"))
    ap.add_argument("--settings", default=os.path.join(HERE, "settings.json"))
    ap.add_argument("--set", action="append", default=[], help="switch=json_value")
    a = ap.parse_args()
    if not os.path.isdir(a.inputs):
        chain.stop("inputs folder not found: " + a.inputs)
    over = {}
    for kv in a.set:
        k, v = kv.split("=", 1)
        try:
            over[k] = json.loads(v)
        except json.JSONDecodeError:
            over[k] = v
    s = chain.load_settings(a.settings, over)
    conv, labels = chain.read_inputs(a.inputs, s)
    reg, log = chain.build_sample(conv, labels, s)
    t4 = chain.table4(reg, s)
    os.makedirs(a.out, exist_ok=True)
    t4.to_csv(os.path.join(a.out, "table4.tsv"), sep="\t", index=False, float_format="%.10g")
    with open(os.path.join(a.out, "sample_log.tsv"), "w") as f:
        f.write("step\tcount\n")
        for step, n in log:
            f.write("%s\t%d\n" % (step, n))
    reg[["conversation", "user", "converted", "count", "cash_offer"]].to_csv(
        os.path.join(a.out, "analysis_sample.csv"), index=False, float_format="%.10g")
    raw = json.load(open(a.settings))
    with open(os.path.join(a.out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue used\tplace in the paper\n")
        for k, v in raw.items():
            if k.startswith("_") or k == "columns":
                continue
            f.write("%s\t%s\t%s\n" % (k, json.dumps(s[k]), v["place"]))
    m = t4[(t4.column == 1) & (t4.term == "3 Treatments")].iloc[0]
    n = int(t4[(t4.column == 1) & (t4.term == "Observations")].estimate.iloc[0])
    with open(os.path.join(a.out, "main.txt"), "w") as f:
        f.write("Table 4, column 1, 3 Treatments: %.6f (robust SE %.6f), N = %d\n" % (m.estimate, m.robust_se, n))
        f.write("Made-up input files give a number that means nothing about the study.\n")
    print(open(os.path.join(a.out, "main.txt")).read().strip())


if __name__ == "__main__":
    main()
