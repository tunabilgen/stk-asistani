"""Paper analysis, step 1c: English headlines (from URLs) since 15 April 2023, matched to UCDP events with the rules of paper_match.

Sudan, Palestine, Ukraine, DR Congo and Myanmar. Palestine and Ukraine have far more news, so a random 6,000 death headlines each are matched.
The headline text comes from the URL only, no page is opened; outlets whose URLs carry no words (BBC, CNN video, AP ...) are therefore missing.
Usage: python -m src.paper_long prepare; python -m src.paper_long match <country> (one per country, can run side by side)
       python -m src.paper_long result -> reports/paper_long.json, reports/paper_long_headlines.csv
"""
import json
import re
import sys
import zipfile
from urllib.parse import unquote, urlparse

import numpy as np
import pandas as pd

from src.config import PROCESSED, ROOT
from src.framing import slug
from src.paper_code import is_death, perpetrator, wilson
from src.paper_compare import killer, level
from src.paper_match import DATE, family, match, off_target, reported
from src.paper_words import victim

P = PROCESSED / "paper"
FIPS = {"SU": "Sudan", "GZ": "Israel", "WE": "Israel", "IS": "Israel", "UP": "Ukraine", "CG": "DR Congo (Zaire)", "BM": "Myanmar (Burma)"}
CAP = 6000
ISRAEL_KILLS = (r"\bisraelis? (?:\w+ ){0,2}?(?:kills?|killed (?:\d+|\w+ (?:palest|journ|child|people))|strikes?|airstrikes?|bombings?|shelling|massacres?|missiles?|hit|drones?|raids?|attacks? (?:on|in) gaza|operation|fire)\b"
                r"|\bidf (?:\w+ )?(?:kills?|killed|eliminates?|airstrikes?)\b|killed (?:by|in) (?:an )?israeli\b(?! (?:music|festival|town|kibbutz))")


def israelis_died(t):
    """The dead are Israelis or victims of 7 October: such a headline cannot belong to an event in which Israel killed Palestinians."""
    return victim(t) == "Israelis" and not re.search(ISRAEL_KILLS, re.sub(r"\W+", " ", t.lower()))


def prepare():
    d = pd.concat([pd.read_parquet(f) for f in sorted((P / "gdelt_daily").glob("*.parquet"))], ignore_index=True)
    u = d.drop_duplicates("url")[["url"]].copy()
    u["dom"] = [(urlparse(x).hostname or "").removeprefix("www.") for x in u["url"]]
    u["slug"] = pd.Series([slug(unquote(x.split("//", 1)[-1].partition("/")[2])).strip() for x in u["url"]], index=u.index).str.replace(DATE, " ", regex=True).str.strip()
    u = u[u["slug"].map(is_death)]
    d = d[d["url"].isin(u["url"])]
    d["lat"], d["lon"] = pd.to_numeric(d["lat"], errors="coerce"), pd.to_numeric(d["lon"], errors="coerce")
    a = d.groupby("url").agg(added=("added", "min"), feed=("feed", "first"), countries=("fips", lambda s: sorted({FIPS[x] for x in s}))).reset_index()
    pts = d[d["geo_type"].isin(["3", "4"])].groupby("url")[["lat", "lon"]].apply(lambda x: sorted(set(map(tuple, x.round(3).values.tolist()))))
    a["pts"] = [pts.get(x, []) for x in a["url"]]
    a = a.merge(u, on="url")
    fam = {x: family(x) for x in a["dom"].unique()}
    a["family"], a["title"] = a["dom"].map(fam), None
    a.to_parquet(P / "long_articles.parquet")
    z = zipfile.ZipFile(P / "ged261.zip")
    g = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
    e = pd.concat([g[(g["date_start"] >= "2023-04-12") & g["country"].isin(set(FIPS.values()))], pd.read_parquet(P / "cand_full.parquet").drop(columns=["d", "e"]).query("country in @FIPS.values()")])
    e = e.drop_duplicates("id", keep="last").drop(columns=["geom_wkt"], errors="ignore").astype({"source_article": str, "source_original": str, "gwnoa": str, "gwnob": str, "v": str, "active_year": str, "code_status": str}, errors="ignore")
    keep = ["id", "country", "type_of_violence", "side_a", "side_b", "source_headline", "where_prec", "where_coordinates", "latitude", "longitude", "date_start", "date_end",
            "deaths_a", "deaths_b", "deaths_civilians", "deaths_unknown", "best", "low", "high"]
    e = e[keep].reset_index(drop=True)
    e["date_start"], e["date_end"] = e["date_start"].astype(str), e["date_end"].astype(str)
    e.to_parquet(P / "long_events.parquet")
    print("death headlines", a["countries"].explode().value_counts().to_dict(), "events", e["country"].value_counts().to_dict())


def events(country):
    e = pd.read_parquet(P / "long_events.parquet")
    e = e[(e["country"] == country) & (e["best"] > 0) & (e["where_prec"] <= 4)].copy()
    e["d"], e["e"] = pd.to_datetime(e["date_start"].str[:10]), pd.to_datetime(e["date_end"].str[:10])
    e = e[(e["e"] - e["d"]).dt.days <= 2].reset_index(drop=True)
    r = e.to_dict("records")
    if country in ("Sudan", "Israel", "Ukraine"):
        who = [perpetrator(x) for x in r]
        rep = [reported(x | {"evidence": w[1]}) for x, w in zip(r, who)]
        e["evidence"] = ["reported" if x else w[1] for x, w in zip(rep, who)]
        e["party"] = [x or w[0] for x, w in zip(rep, who)]
    else:
        e["party"] = [killer(x) for x in r]
        e["evidence"] = np.where(e["party"].notna(), "coded", "unclear")
    if country == "Ukraine":
        e = e[e["deaths_civilians"] + e["deaths_unknown"] > 0].reset_index(drop=True)
    e["low"], e["high"] = np.maximum(e["low"], e["best"] / 2), np.minimum(e["high"].clip(lower=e["best"]), e["best"] * 2)
    e["place"] = e["where_coordinates"].str.lower().str.replace(r"\b(?:town|city|village|state|raion|oblast|locality|refugee camp|direction|province|governorate|the|al-)\b|al-", " ", regex=True).str.strip()
    return e


def run(country):
    a = pd.read_parquet(P / "long_articles.parquet")
    a = a[a["countries"].map(lambda c: country in list(c))]
    a = a[~a["slug"].map(off_target)]
    if len(a) > CAP:
        a = a.sample(CAP, random_state=0)
    a["countries"], a["pts"] = [[country]] * len(a), [[tuple(p) for p in x] for x in a["pts"]]
    match(a, events(country), f"long_{country.split()[0]}.parquet")


def result():
    m = pd.concat([pd.read_parquet(P / f"long_{c.split()[0]}.parquet") for c in dict.fromkeys(FIPS.values())], ignore_index=True)
    m = m[(m["level"] == "event") & m["party"].notna() & (m["party"] != "PAL")].copy()
    m = m[~((m["party"] == "ISR") & m["text"].map(israelis_died))]
    m["key"] = m["text"].str.lower().str.replace(r"\W+|\d{5,}", " ", regex=True).str.strip()
    m["copies"] = m.groupby(["event", "key"])["dom"].transform("nunique")
    m = m.drop_duplicates(["event", "key"])  # one wire story on fifty sites counts once
    m["named"] = [(f if f else level(t, p, c)) for f, t, p, c in zip(m["frame"], m["text"], m["party"], m["country"])]
    m["named"] = m["named"].replace({"actor": "named", "no_actor": "none", "agentless": "none"})
    m["conflict"] = m["country"].map({"Israel": "Palestine", "Sudan": "Sudan war", "DR Congo (Zaire)": "DR Congo", "Myanmar (Burma)": "Myanmar"}).fillna(m["country"])
    m["year"] = m["event_day"].dt.year
    rows = []
    for by in (["conflict"], ["conflict", "party"], ["conflict", "evidence"], ["conflict", "year"], ["conflict", "party", "family"]):
        for k, x in m.groupby(by):
            n, h = len(x), int((x["named"] == "named").sum())
            rows.append({"by": "+".join(by), **dict(zip(by, k)), "headlines": n, "events": int(x["event"].nunique()), "named": round(h / n, 3), "ci": wilson(h, n),
                         "type_only": round((x["named"] == "type only").mean(), 3), "event_mean": round((x["named"] == "named").groupby(x["event"]).mean().mean(), 3)})
    (ROOT / "reports/paper_long.json").write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
    m[["url", "dom", "family", "day", "text", "event", "event_day", "country", "place", "best", "violence", "conflict", "party", "evidence", "copies", "named"]].to_csv(ROOT / "reports/paper_long_headlines.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(rows).query("headlines > 7").to_string())


if __name__ == "__main__":
    assert israelis_died("two israeli embassy staff killed in washington dc shooting") and not israelis_died("israeli missile strike kills three people in occupied west bank")
    {"prepare": prepare, "match": lambda: run(sys.argv[2]), "result": result}[sys.argv[1]]()
