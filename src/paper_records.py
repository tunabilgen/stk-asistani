"""Paper analysis 1d: in how many deadly events can the perpetrator be identified at all? The same method for every conflict.

  stated     UCDP itself says who killed: one-sided violence with a named actor, or a battle where only one side has deaths
  reported   not stated, but UCDP's own source headlines name exactly one warring party as the killer
  inferred   not stated, but we took the only plausible party from geography (Israel in Gaza and the West Bank, Russia in Ukraine).
             Sudan has no such rule, because the army and the RSF both kill civilians in the same places.
Comparable across conflicts: stated, and stated + reported. "With inference" is shown only to explain our earlier 98% vs 36%.

Usage: python -m src.paper_records -> reports/paper_records.json
"""
import json

import pandas as pd

from src.config import PROCESSED, ROOT
from src.paper_code import frame, is_death, perpetrator, wilson

P = PROCESSED / "paper"
SIDES = {"Israel": ("ISR", "PAL"), "Sudan": ("RSF", "SAF"), "Ukraine": ("RUS", "UKR")}
NAME = {"Israel": "Palestine", "Sudan": "Sudan", "Ukraine": "Ukraine"}


def reported(country, headlines):
    said = {p for h in str(headlines).split(";") for p in SIDES[country] if frame(h, p) == "actor"}
    return len(said) == 1


def load():
    g = pd.concat([pd.read_parquet(P / "ged16.parquet"), pd.read_parquet(P / "cand.parquet")]).drop_duplicates("id", keep="last")
    g["d"], g["e"] = pd.to_datetime(g["date_start"]), pd.to_datetime(g["date_end"])
    # as in the matching step: deaths, a known place, at most three days
    g = g[g["country"].isin(SIDES) & (g["d"] >= "2023-04-15") & (g["best"] > 0) & (g["where_prec"] <= 4) & ((g["e"] - g["d"]).dt.days <= 2)].copy()
    ev = [perpetrator(r)[1] for r in g.to_dict("records")]
    g["stated"], g["inferred"] = [x == "coded" for x in ev], [x == "inferred" for x in ev]
    g["reported"] = [reported(c, h) for c, h in zip(g["country"], g["source_headline"])]
    g["has_death_headline"] = [any(is_death(h) for h in str(t).split(";")) for t in g["source_headline"]]
    # Ukraine: lists of dead soldiers are not news events
    return g[(g["country"] != "Ukraine") | (g["deaths_civilians"] + g["deaths_unknown"] > 0)]


def table(g, label):
    rows = []
    for c, x in g.groupby("country"):
        both, civ = x["stated"] | x["reported"], x[(x["type_of_violence"] == 1) & (x["deaths_civilians"] + x["deaths_unknown"] > 0)]
        k = x[x["has_death_headline"]]
        rows.append({"sample": label, "conflict": NAME[c], "events": len(x), "stated": round(x["stated"].mean(), 3), "stated_ci": wilson(int(x["stated"].sum()), len(x)),
                     "stated_or_reported": round(both.mean(), 3), "stated_or_reported_ci": wilson(int(both.sum()), len(x)),
                     "with_inference": round((both | x["inferred"]).mean(), 3),
                     "events_with_death_headline": len(k), "same_only_those": round((k["stated"] | k["reported"]).mean(), 3),
                     "civilians_in_fighting": len(civ), "of_these_reported": round(civ["reported"].mean(), 3) if len(civ) else None,
                     "sources_per_event": round(x["number_of_sources"].clip(lower=0).mean(), 1)})
    return rows


if __name__ == "__main__":
    assert reported("Sudan", "RSF attack kills 5 in El Fasher; 5 dead in El Fasher") and not reported("Sudan", "RSF kills 5; Army strike kills 5")
    assert reported("Israel", "Israeli strike kills 4 in Gaza") and not reported("Israel", "Four killed in Gaza")
    g = load()
    late = g[(g["d"] >= "2026-08-29") & (g["d"] <= "2026-11-30")]
    rows = table(late, "Sep-Nov 2026") + table(g, "since 15 Apr 2023") + table(g[g["d"] >= "2023-10-07"], "since 7 Oct 2023") + table(g[g["best"] >= 5], "since 15 Apr 2023, 5+ deaths")
    (ROOT / "reports/paper_records.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(pd.DataFrame(rows).T.to_string())
