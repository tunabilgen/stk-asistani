"""Paper analysis 1b: UCDP's own source headlines. The headline-event link is made by UCDP, so there is no matching error.

Main comparison: Reuters and AFP, the same newsrooms, on Gaza/West Bank and on Sudan, 2022 - Nov 2026.
Usage: python -m src.paper_sources -> reports/paper_ucdp_sources.json
"""
import json

import numpy as np
import pandas as pd

from src.config import PROCESSED, ROOT
from src.paper_analysis import logit
from src.paper_code import frame, perpetrator, share, weapon

P = PROCESSED / "paper"
AGENCY = {"Reuters": r"^reuters", "AFP": r"france[ -]presse|^afp"}


def load(since="2022-01-01"):
    g = pd.concat([pd.read_parquet(P / "ged16.parquet"), pd.read_parquet(P / "cand.parquet")]).drop_duplicates("id", keep="last").reset_index(drop=True)
    g = g[g["country"].isin(["Sudan", "Israel", "Ukraine"]) & (g["date_start"] >= since)].copy()
    who = [perpetrator(r) for r in g.to_dict("records")]
    g["party"], g["evidence"] = [w[0] for w in who], [w[1] for w in who]
    o, h = g["source_office"].fillna("").str.split(";"), g["source_headline"].fillna("").str.split(";")
    x = g[[len(a) == len(b) for a, b in zip(o, h)]].assign(office=o, headline=h).explode(["office", "headline"])
    x["office"], x["headline"] = x["office"].str.strip(), x["headline"].str.strip()
    return g, x


def main():
    g, x = load()
    k = x[x["party"].notna()].copy()
    k["frame"] = [frame(h, p) for h, p in zip(k["headline"], k["party"])]
    k = k[k["frame"].notna()]
    k["agency"] = None
    for a, pat in AGENCY.items():
        k.loc[k["office"].str.contains(pat, case=False), "agency"] = a
    w = k[k["agency"].notna()].drop_duplicates(["headline", "party"])  # one headline can source several events
    w["context"] = np.select([w["party"] == "ISR", w["party"].isin(["RSF", "SAF"]) & (w["date_start"] >= "2023-04-15"), w["party"].isin(["RSF", "SAF"])],
                             ["Palestine", "Sudan war", "Sudan before the war (protests)"], "other")
    d = w[w["context"] != "other"].copy()
    d["omitted"] = d["frame"] != "actor"
    d["Sudan war"], d["Sudan protests"] = d["context"] == "Sudan war", d["context"].str.startswith("Sudan before")
    d["deaths (per doubling)"], d["AFP (vs Reuters)"] = np.log2(d["best"].clip(1)), d["agency"] == "AFP"
    d["attack"] = d["source_headline"].fillna("").map(weapon)
    d["attack: air/missile/drone"], d["attack: ground"] = d["attack"].isin(["air/missile", "drone"]), d["attack"] == "ground"
    cols = ["Sudan war", "Sudan protests", "deaths (per doubling)", "AFP (vs Reuters)", "attack: air/missile/drone", "attack: ground"]
    reg = logit(d, cols, "omitted", "id")
    out = {"by_context": share(w[w["context"] != "other"], ["context"]).to_dict("records"),
           "by_context_party": share(w[w["context"] != "other"], ["context", "party"]).to_dict("records"),
           "drivers": reg["rows"], "drivers_n": [{k: v for k, v in reg.items() if k != "rows"}], "events_by_evidence": g.groupby(["country", "evidence"]).size().unstack(0).fillna(0).astype(int).to_dict(),
           "agency_by_party": share(w, ["party"]).to_dict("records"),
           "agency_by_party_coded_only": share(w[w["evidence"] == "coded"], ["party"]).to_dict("records"),
           "agency_split": share(w, ["agency", "party"]).to_dict("records")}
    (ROOT / "reports/paper_ucdp_sources.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    for n, t in out.items():
        print("\n" + n); print(pd.DataFrame(t).to_string())
    w[["id", "date_start", "country", "side_a", "side_b", "best", "party", "evidence", "context", "agency", "headline", "frame"]].to_csv(ROOT / "reports/paper_agency_headlines.csv", index=False, encoding="utf-8-sig")
    return w


if __name__ == "__main__":
    main()
