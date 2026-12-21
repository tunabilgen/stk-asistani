"""Assignment 3 — persona (scenario) tests of the ranking. Not user tests: we play four typical users ourselves.

Each persona = the settings that user would choose in the app (sectors, weights, excluded countries, lens).
We record the top 10 and check it against what a humanitarian expert would expect (OCHA GHO 2026 lists the
largest crises by people in need). Findings go to docs/persona_tests.md and docs/error_bias_log.md.

Usage:  python -m src.personas   -> reports/personas.json
"""
import json

import pandas as pd

import src.sensitivity as S
from src.config import ROOT

PERSONAS = {
    "small Turkish NGO (food + shelter, Israel excluded by its policy)": dict(sectors=["food", "shelter"], w={}, excl=["ISR"]),
    "international NGO (health, WASH, nutrition)": dict(sectors=["health", "wash", "nutrition"], w={}, excl=[]),
    "donor (aid gap and neglect weights at maximum)": dict(sectors=["food", "health", "shelter"],
                                                         w={"aid": 10, "neglect": 10, "forgot": 10}, excl=[]),
    "journalist (silence lens: what is under-reported?)": dict(lens="silence"),
}
# Large crises by people in need that an expert would expect near the top (OCHA Global Humanitarian Overview).
EXPECTED = ["SDN", "PSE", "YEM", "COD", "AFG", "MMR", "SYR", "UKR", "SSD", "HTI", "ETH", "SOM"]


def main():
    d = json.loads((ROOT / "web/data/dashboard.json").read_text(encoding="utf-8"))
    names = {c["iso3"]: c["name"] for c in d["countries"]}
    ds = pd.read_csv(ROOT / "data/final/country_crisis_dataset.csv").set_index("iso3")
    out = {}
    for name, p in PERSONAS.items():
        if p.get("lens") == "silence":
            s = ds["silence"].fillna(0)
        else:
            S.SECTORS, S.EXCLUDED = p["sectors"], set(p["excl"])
            s = S.priority(d["countries"], {**S.W0, **p["w"]})
        rank = s.rank(ascending=False, method="min")
        out[name] = {"top10": [names.get(i, i) for i in s.nlargest(10).index],
                     "expected_crises_rank": {names.get(i, i): int(rank[i]) if i in rank else None for i in EXPECTED}}
        print(name, out[name]["top10"])
    a, b = (set(out[k]["top10"]) for k in list(PERSONAS)[:2])
    out["_check"] = {"top10_shared_by_food_vs_health_persona": len(a & b)}
    (ROOT / "reports/personas.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
