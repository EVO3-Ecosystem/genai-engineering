"""Compute reports/metrics.json from the committed Oyez data (and CourtListener data if present)."""

import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def compute(root=ROOT):
    data = os.path.join(root, "data")
    df = pd.read_csv(os.path.join(data, "scotus_cases.csv"))
    with open(os.path.join(data, "case_metadata.json")) as f:
        meta = json.load(f)

    margin = df.majority_votes.astype(int).astype(str) + "-" + df.minority_votes.astype(int).astype(str)
    days = (pd.to_datetime(df.date_decided) - pd.to_datetime(df.date_argued)).dt.days.dropna()
    op_cols = [c for c in df.columns if c.startswith("opinion_")]
    ops = df[op_cols].stack().value_counts()
    vote_cols = [c for c in df.columns if c.startswith("vote_")]
    pair = {}
    for i, a in enumerate(vote_cols):
        for b in vote_cols[i + 1:]:
            both = df[[a, b]].dropna()
            if len(both):
                pair[(a[5:], b[5:])] = float((both[a] == both[b]).mean())
    hi = max(pair.items(), key=lambda kv: kv[1])
    lo = min(pair.items(), key=lambda kv: kv[1])
    metrics = {
        "n_records": len(df),
        "source": meta["api"],
        "endpoint": meta["url"],
        "fetched_at_utc": meta["fetch_date"],
        "oyez": {
            "source": meta["api"],
            "endpoint": meta["url"],
            "fetched_at": meta["fetch_date"],
            "term": meta["term"],
            "n_cases": len(df),
            "n_justices": len(meta["justices_observed"]),
            "unanimous_9_0": int((margin == "9-0").sum()),
            "split_5_4": int((margin == "5-4").sum()),
            "no_recorded_majority_0_0": int((margin == "0-0").sum()),
            "margin_counts": {k: int(v) for k, v in margin.value_counts().items()},
            "median_days_argued_to_decided": float(days.median()),
            "n_cases_with_argument_date": len(days),
            "justice_case_opinion_observations": int(ops.sum()),
            "opinion_type_counts": {k: int(v) for k, v in ops.items()},
            "highest_pair_agreement": {"pair": list(hi[0]), "rate": round(hi[1], 3)},
            "lowest_pair_agreement": {"pair": list(lo[0]), "rate": round(lo[1], 3)},
        }
    }
    cl_meta = os.path.join(data, "courtlistener_metadata.json")
    if os.path.exists(cl_meta):
        with open(cl_meta) as f:
            metrics["courtlistener"] = json.load(f)
    else:
        metrics["courtlistener"] = {"status": "pending first CI refresh; no data committed"}
        metrics["pending_ci_refresh"] = (
            "CourtListener opinions are fetched by the scheduled refresh workflow "
            "(needs COURTLISTENER_API_TOKEN); none committed yet."
        )
    return metrics


if __name__ == "__main__":
    out = os.path.join(ROOT, "reports", "metrics.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(compute(), f, indent=2)
    print(f"wrote {out}", file=sys.stderr)
