"""Assignment 3 — how sensitive is the crisis ranking to our own choices? (instructor feedback on Assignment 2)

Two rankings, each perturbed many times and compared with the default:
  Priority  the app's weighted score (same formula as computeScores in web/app.js, default NGO profile:
            food, health, shelter; Israel excluded by the profile). Perturbations: one weight at a time
            (0, half, double) and 2,000 random draws with every weight x U(0.5, 1.5).
  Silence   need x (1 - coverage ratio). Perturbations: the protracted-need recipe (its three component
            weights x U(0.5, 1.5)), leaving out each Western outlet, and each half of the 30-day window.
Measures: Spearman rho of the whole ranking vs default, overlap of the top 10, and for every default top-10
country its rank range (5th-95th percentile) and the share of draws in which it stays in the top 10.

Usage:  python -m src.sensitivity   -> reports/sensitivity.json, reports/figures/sensitivity_ranks.png
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.config import FIGURES, PROCESSED, ROOT

W0 = {"acute": 6, "prot": 6, "sector": 7, "aid": 5, "trend": 5, "neglect": 3, "forgot": 3}  # = DEFAULT_W in web/app.js
SECTORS = ["food", "health", "shelter"]
EXCLUDED = {"ISR"}
N_DRAWS, SEED = 2000, 11
rng = np.random.default_rng(SEED)


def priority(countries, w):
    """Port of computeScores() (priority lens) in web/app.js."""
    out = {}
    for c in countries:
        sc = c["score"]
        if c["iso3"] in EXCLUDED or (sc["protracted"] is None and not sc["acute"]):
            continue
        sec = [sc["sector"][k] for k in SECTORS if sc["sector"].get(k) is not None]
        sector_need = max(sec) if sec else (sc["protracted"] or 0) * 0.5
        parts = [(sc["acute"], w["acute"]), (sc["protracted"] or 0, w["prot"]), (sector_need, w["sector"]),
                 (sc["aid_gap"] or 0, w["aid"]), (0.5 if sc["neglect"] is None else sc["neglect"], w["neglect"])]
        s = sum(v * x for v, x in parts) / (sum(x for _, x in parts) or 1)
        s += (sc["escalation"] or 0) * 0.2 * w["trend"] / 10
        if c.get("forgotten"):
            s += 0.15 * w["forgot"] / 10
        out[c["iso3"]] = min(1, s)
    return pd.Series(out)


def silence(ds, cov, prot_w=(2.0, 1.0, 1.5)):
    """need_now x (1 - min(coverage ratio, 1)), as in src/build_dashboard.py."""
    civ, con, hun = ds["n_civilian_harm"], ds["n_conflict"], ds["n_hunger"]
    comp = pd.concat([civ, con, hun], axis=1)
    wts = pd.Series(prot_w, index=comp.columns)
    mean = (comp * wts).sum(axis=1) / comp.notna().mul(wts).sum(axis=1)
    prot = (0.5 * pd.concat([civ, hun], axis=1).max(axis=1).clip(lower=0) + 0.5 * mean).where(comp.notna().any(axis=1))
    need = pd.concat([prot, ds["n_conflict_recent"]], axis=1).max(axis=1).fillna(0)
    cov = cov.reindex(ds.index).fillna(0).where(~ds.index.isin(["USA", "GBR"])).fillna(0)
    ratio = (cov / cov.sum()) / (need / need.sum())
    return need * (1 - ratio.clip(upper=1).fillna(1))


def compare(base, alt, k=10):
    both = base.index.intersection(alt.index)
    top = lambda s: set(s.nlargest(k).index)
    return float(spearmanr(base[both], alt[both])[0]), len(top(base) & top(alt))


def ranks(s):
    return s.rank(ascending=False, method="min")


def summarise(base, draws, names, k=10):
    rk = pd.DataFrame([ranks(d) for d in draws])
    rho, ov = zip(*(compare(base, d, k) for d in draws))
    top = base.nlargest(k).index
    return {"draws": len(draws),
            "spearman_median": round(float(np.median(rho)), 3), "spearman_min": round(float(np.min(rho)), 3),
            "top10_overlap_median": int(np.median(ov)), "top10_overlap_min": int(np.min(ov)),
            "default_top10": [{"iso3": i, "name": names.get(i, i), "rank": int(ranks(base)[i]),
                               "rank_p5": int(rk[i].quantile(0.05)), "rank_p95": int(rk[i].quantile(0.95)),
                               "share_in_top10": round(float((rk[i] <= k).mean()), 3)} for i in top]}, rk


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = json.loads((ROOT / "web/data/dashboard.json").read_text(encoding="utf-8"))
    names = {c["iso3"]: c["name"] for c in d["countries"]}
    res = {"note": "Default NGO profile (food, health, shelter; Israel excluded). Seed %d." % SEED}

    # ---- priority lens ----
    base = priority(d["countries"], W0)
    oat = {}
    for k in W0:
        for label, f in (("zero", 0), ("half", 0.5), ("double", 2)):
            w = {**W0, k: min(10, W0[k] * f)}
            oat[f"{k}:{label}"] = dict(zip(["spearman", "top10_overlap"], compare(base, priority(d["countries"], w))))
    res["priority_one_at_a_time"] = {k: {"spearman": round(v["spearman"], 3), "top10_overlap": v["top10_overlap"]}
                                     for k, v in oat.items()}
    draws = [priority(d["countries"], {k: v * rng.uniform(0.5, 1.5) for k, v in W0.items()}) for _ in range(N_DRAWS)]
    res["priority_random_weights"], rk_p = summarise(base, draws, names)

    # ---- silence lens ----
    ds = pd.read_csv(ROOT / "data/final/country_crisis_dataset.csv").set_index("iso3")
    art = pd.read_parquet(PROCESSED / "gdelt_articles.parquet")
    west = art[(art["group"] == "western") & ~art["iso3"].isin(["USA", "GBR"])]
    cov0 = west.groupby("iso3")["url"].nunique()
    s0 = silence(ds, cov0)
    res["silence_check_vs_app"] = round(float(spearmanr(s0, ds["silence"].fillna(0))[0]), 3)
    s_draws = [silence(ds, cov0, tuple(np.array([2.0, 1.0, 1.5]) * rng.uniform(0.5, 1.5, 3))) for _ in range(N_DRAWS)]
    res["silence_need_recipe"], rk_s = summarise(s0, s_draws, names)
    loo = {}
    for dom in sorted(west["domain"].unique()):
        alt = silence(ds, west[west["domain"] != dom].groupby("iso3")["url"].nunique())
        loo[dom] = dict(zip(["spearman", "top10_overlap"], compare(s0, alt)))
    res["silence_leave_one_outlet_out"] = {
        "outlets": len(loo), "spearman_min": round(min(v["spearman"] for v in loo.values()), 3),
        "top10_overlap_min": min(v["top10_overlap"] for v in loo.values()),
        "most_influential": sorted(loo, key=lambda k: loo[k]["spearman"])[:3]}
    end = west["date"].max()  # GDELT carries a few stray old dates; split the 30-day window itself
    mid = end - pd.Timedelta(days=15)
    west = west[west["date"] > end - pd.Timedelta(days=30)]
    halves = {}
    for label, part in (("first_15_days", west[west["date"] <= mid]), ("last_15_days", west[west["date"] > mid])):
        sp, ov = compare(s0, silence(ds, part.groupby("iso3")["url"].nunique()))
        halves[label] = {"spearman": round(sp, 3), "top10_overlap": ov}
    res["silence_time_halves"] = halves

    (ROOT / "reports/sensitivity.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
    for ax, (title, base_s, rk) in zip(axes, (("Priority ranking: every weight x 0.5–1.5", base, rk_p),
                                              ("Silence ranking: need recipe x 0.5–1.5", s0, rk_s))):
        top = list(base_s.nlargest(10).index)[::-1]
        y = np.arange(len(top))
        lo, hi = [rk[i].quantile(0.05) for i in top], [rk[i].quantile(0.95) for i in top]
        ax.hlines(y, lo, hi, color="#A8352A", lw=6, alpha=0.45)
        ax.plot([ranks(base_s)[i] for i in top], y, "o", color="#1F1D1B")
        ax.set_yticks(y, [names.get(i, i) for i in top]); ax.set_xlim(0.5, max(25, max(hi) + 1)); ax.invert_xaxis()
        ax.axvline(10.5, color="#999", ls="--", lw=0.8)
        ax.set_xlabel("rank (dot = default, bar = 5th–95th percentile of %d draws)" % N_DRAWS)
        ax.set_title(title, loc="left", fontsize=11); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(FIGURES / "sensitivity_ranks.png", dpi=160); plt.close(fig)
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
