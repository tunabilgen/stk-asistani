"""Paper analysis, step 3: the three questions, on the headlines matched to UCDP events.

  1 naming      UCDP has a perpetrator: does the headline name it?
  2 same_event  the same event in Western, Turkish and Arab outlets
  3 drivers     logistic regression: what goes with leaving the perpetrator out (standard errors clustered by event)

Usage: python -m src.paper_analysis  -> reports/paper_results.json, reports/paper_headlines.csv
"""
import json
import re

import numpy as np
import pandas as pd
from scipy.stats import norm

from src.config import PROCESSED, ROOT
from src.paper_code import only_paramilitary, share, weapon
from src.paper_words import israelis_died

GROUPS = ["Western", "Turkish", "Arab"]
PLACE = {"Israel": "Palestine", "Sudan": "Sudan", "Ukraine": "Ukraine"}


def lang(t):
    return "ar" if re.search("[\u0600-\u06ff]", t) else "tr" if re.search(r"[ğşıİçöü]|\b(?:gazze|israil|rusya|ukrayna|öl|saldiri|olduruldu|ve|icin)\w*\b", t.lower()) else "en"


def load():
    m = pd.read_parquet(PROCESSED / "paper/matched.parquet")
    m = m[m["party"].notna() & m["frame"].notna() & (m["party"] != "PAL")].copy()
    m = m[~((m["party"] == "ISR") & m["text"].map(israelis_died))]
    m["conflict_area"] = m["country"].map(PLACE)
    m["lang"] = m["text"].map(lang)
    m["attack"] = m["source_headline"].fillna("").map(weapon)  # attack type from UCDP's sources, not from the headline under study
    m["key"] = m["text"].str.lower().str.replace(r"\W+|\d{5,}", " ", regex=True).str.strip()
    # one headline about one event counts once, however many sites carry it
    return m.drop_duplicates(["dom", "key"]).drop_duplicates(["event", "key"])


def logit(d, cols, y, cluster, ridge=1e-3):
    """Logistic regression by Newton steps, with cluster-robust (sandwich) standard errors."""
    X = np.column_stack([np.ones(len(d))] + [d[c].astype(float) for c in cols])
    yy, b = d[y].astype(float).values, np.zeros(X.shape[1])
    R = ridge * np.eye(len(b)); R[0, 0] = 0
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ b))
        H = X.T @ (X * (p * (1 - p))[:, None]) + R
        step = np.linalg.solve(H, X.T @ (yy - p) - R @ b)
        b += step
        if abs(step).max() < 1e-9:
            break
    p = 1 / (1 + np.exp(-X @ b))
    S = pd.DataFrame(X * (yy - p)[:, None]).groupby(d[cluster].values).sum().values
    G, Hi = len(S), np.linalg.inv(H)
    se = np.sqrt(np.diag(Hi @ (S.T @ S) @ Hi) * G / (G - 1))
    rows = [{"variable": c, "odds_ratio": round(float(np.exp(b[i])), 2), "ci": [round(float(np.exp(b[i] + z * se[i])), 2) for z in (-1.96, 1.96)],
             "p": round(float(2 * norm.sf(abs(b[i] / se[i]))), 4)} for i, c in enumerate(cols, 1)]
    return {"n": len(d), "events": G, "omitted_share": round(yy.mean(), 3), "rows": rows}


def same_event(m, reps=5000):
    """Events covered by two groups: difference in the share naming the perpetrator; p from shuffling groups inside events."""
    rng, out = np.random.default_rng(0), []
    for a, b in (("Western", "Turkish"), ("Western", "Arab"), ("Turkish", "Arab")):
        for area in ["all", *PLACE.values()]:
            x = m[m["family"].isin([a, b]) & ((area == "all") | (m["conflict_area"] == area))]
            x = x[x.groupby("event")["family"].transform("nunique") == 2]
            if x["event"].nunique() < 5:
                continue
            ev, y, isa = x["event"].factorize()[0], (x["frame"] == "actor").values.astype(float), (x["family"] == a).values
            k = ev.max() + 1

            def diff(f):
                return (np.bincount(ev, y * f, k) / np.bincount(ev, f, k) - np.bincount(ev, y * ~f, k) / np.bincount(ev, ~f, k)).mean()
            d0, idx = diff(isa), [np.flatnonzero(ev == i) for i in range(k)]
            null = []
            for _ in range(reps // 5 if len(x) > 1500 else reps):
                f = isa.copy()
                for i in idx:
                    f[i] = rng.permutation(f[i])
                null.append(diff(f))
            out.append({"a": a, "b": b, "area": area, "events": int(k), "n_a": int(isa.sum()), "n_b": int((~isa).sum()),
                        "a_named": round(float((np.bincount(ev, y * isa, k) / np.bincount(ev, isa, k)).mean()), 3),
                        "diff": round(float(d0), 3), "p": round(float((1 + sum(abs(np.array(null)) >= abs(d0) - 1e-12)) / (1 + len(null))), 4)})
    return out


def conflict_test(e, reps=20000):
    """Sudan against the others with one value per event, so an event with many headlines counts once."""
    v = e.assign(y=e["frame"] == "actor").groupby(["conflict_area", "event"])["y"].mean()
    rng, out = np.random.default_rng(0), []
    for o in ("Palestine", "Ukraine"):
        a, b = v["Sudan"].values, v[o].values
        z, d0 = np.concatenate([a, b]), a.mean() - b.mean()
        null = np.array([(lambda q: q[:len(a)].mean() - q[len(a):].mean())(rng.permutation(z)) for _ in range(reps)])
        out.append({"other": o, "sudan_events": len(a), "other_events": len(b), "sudan_named": round(a.mean(), 3), "other_named": round(b.mean(), 3),
                    "p": round((1 + (abs(null) >= abs(d0) - 1e-12).sum()) / (1 + reps), 5)})
    return out


def drivers(m):
    d = m.copy()
    d["omitted"] = d["frame"] != "actor"
    d["Sudan"], d["Ukraine"] = d["conflict_area"] == "Sudan", d["conflict_area"] == "Ukraine"
    for w in ("drone", "air/missile", "ground"):  # compared with artillery or not stated
        d[f"attack: {w}"] = d["attack"] == w
    d["deaths (per doubling)"] = np.log2(d["best"].clip(1))
    for f in ("Turkish", "Arab", "Israeli", "Iranian", "other"):
        d[f"outlet: {f}"] = d["family"] == f
    d["headline: Turkish"], d["headline: Arabic"] = d["lang"] == "tr", d["lang"] == "ar"
    d["days since event"] = (d["day"] - d["event_day"]).dt.days
    num = ("deaths (per doubling)", "days since event")
    every = list(d.columns[d.columns.get_loc("Sudan"):])

    def usable(x):  # a yes/no factor needs at least 4 headlines in all four cells, otherwise its estimate means nothing
        return [c for c in every if c in num or pd.crosstab(x[c].astype(bool), x["omitted"]).reindex([0, 1], fill_value=0).values.min() >= 4 and x[c].nunique() == 2]
    d1 = d[d["conflict_area"] != "Sudan"]  # too few Sudan headlines for a regression; Sudan is compared by event in conflict_test
    out = {"Palestine + Ukraine": logit(d1, usable(d1), "omitted", "event")}
    for area in PLACE.values():
        x = d[d["conflict_area"] == area]
        c = [k for k in usable(x) if area != "Ukraine" or not k.startswith("headline")]  # only 10 Turkish headlines on Ukraine
        if len(x) >= 60:
            out[area] = logit(x, c, "omitted", "event")
    return out


def main():
    m = load()
    e = m[m["level"] == "event"]
    s = lambda d, by: share(d, by).to_dict("records")
    res = {"period": [str(m["event_day"].min().date()), str(m["event_day"].max().date())],
           "headlines": {"event": len(e), "event_or_party": len(m), "events": int(e["event"].nunique()), "real_titles": round(float(e["from_title"].mean()), 3)},
           "1_by_conflict": s(e, ["conflict_area"]), "1_by_party": s(e, ["conflict_area", "party", "evidence"]),
           "1_three_plus_deaths": s(e[e["best"] >= 3], ["conflict_area"]), "1_wider_match": s(m, ["conflict_area"]),
           "1_real_titles_only": s(e[e["from_title"]], ["conflict_area"]), "1_english_only": s(e[e["lang"] == "en"], ["conflict_area"]),
           "1_paramilitary_as_type": s(e[e["conflict_area"] == "Sudan"].assign(frame=lambda x: x["frame"].mask([only_paramilitary(t, p) for t, p in zip(x["text"], x["party"])], "no_actor")), ["conflict_area", "party"]),
           "2_by_outlet": s(e[e["family"].isin(GROUPS)], ["conflict_area", "family"]), "2_same_event": same_event(e),
           "2_same_event_english": same_event(e[e["lang"] == "en"]), "2_language": s(e, ["conflict_area", "lang"]), "1_conflict_test": conflict_test(e), "3_drivers": drivers(e)}
    (ROOT / "reports/paper_results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    e.drop(columns=["key", "feed", "n_events"]).to_csv(ROOT / "reports/paper_headlines.csv", index=False, encoding="utf-8-sig")
    print(res["period"], res["headlines"])
    for k, v in res.items():
        if k[0] in "12":
            print("\n" + k); print(pd.DataFrame(v).to_string())
    for k, v in res["3_drivers"].items():
        print("\n3", k, {a: b for a, b in v.items() if a != "rows"}); print(pd.DataFrame(v["rows"]).to_string())


if __name__ == "__main__":
    # self-check of the regression on data with a known answer (odds ratio e = 2.72)
    r = np.random.default_rng(1); t = pd.DataFrame({"x": r.integers(0, 2, 20000), "g": np.arange(20000)})
    t["y"] = r.random(20000) < 1 / (1 + np.exp(1 - t["x"]))
    assert abs(logit(t, ["x"], "y", "g")["rows"][0]["odds_ratio"] - 2.72) < 0.2
    main()
