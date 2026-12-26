"""Paper analysis 1c: does the Reuters/AFP gap between Palestine and the Sudan war survive stricter choices?

Usage: python -m src.paper_robust  (after src.paper_sources) -> reports/paper_robustness.json
"""
import json

import numpy as np
import pandas as pd

from src.config import ROOT
from src.paper_code import wilson
from src.paper_match import numbers

REPS = 20000


def compare(d, name):
    """Headline shares, and the event-level gap with a permutation p (each event counts once)."""
    a, b = d[d["context"] == "Palestine"], d[d["context"] == "Sudan war"]
    va, vb = (x.groupby("id")["named"].mean().values for x in (a, b))
    z, gap, rng = np.concatenate([va, vb]), va.mean() - vb.mean(), np.random.default_rng(0)
    null = np.array([(lambda q: q[:len(va)].mean() - q[len(va):].mean())(rng.permutation(z)) for _ in range(REPS)])
    row = {"check": name}
    for k, x, v in (("palestine", a, va), ("sudan", b, vb)):
        row |= {f"{k}_n": len(x), f"{k}_named": round(x["named"].mean(), 3), f"{k}_ci": wilson(int(x["named"].sum()), len(x)),
                f"{k}_events": len(v), f"{k}_event_mean": round(v.mean(), 3)}
    return row | {"event_gap": round(gap, 3), "p": round((1 + (abs(null) >= abs(gap) - 1e-12).sum()) / (1 + REPS), 5)}


def main():
    d = pd.read_csv(ROOT / "reports/paper_agency_headlines.csv")
    d = d[d["context"].isin(["Palestine", "Sudan war"])].assign(named=lambda x: x["frame"] == "actor")
    toll = d["headline"].map(lambda t: bool(numbers(t)))  # a count in the headline: a report of deaths, not a reaction or feature
    late = d["date_start"] >= "2023-10-07"
    rows = [compare(x, n) for n, x in {
        "all": d, "UCDP-coded perpetrator only": d[d["evidence"] == "coded"], "headline gives a number": d[toll],
        "number + coded": d[toll & (d["evidence"] == "coded")], "since 7 Oct 2023": d[late], "since 2024": d[d["date_start"] >= "2024"],
        "since 2024 + number": d[toll & (d["date_start"] >= "2024")], "AFP only": d[d["agency"] == "AFP"], "Reuters only": d[d["agency"] == "Reuters"],
        "Israel against RSF": d[d["party"] != "SAF"]}.items()]
    year = d.groupby(["context", d["date_start"].str[:4]])["named"].agg(["size", "sum"]).reset_index().rename(columns={"date_start": "year"})
    (ROOT / "reports/paper_robustness.json").write_text(json.dumps({"checks": rows, "by_year": year.to_dict("records")}, indent=1), encoding="utf-8")
    print(pd.DataFrame(rows).T.to_string()); print(year.to_string())


if __name__ == "__main__":
    t = pd.DataFrame({"context": ["Palestine"] * 30 + ["Sudan war"] * 30, "id": range(60), "named": [True] * 30 + [False] * 30})
    assert compare(t, "x")["event_gap"] == 1 and compare(t, "x")["p"] < 0.001
    main()
