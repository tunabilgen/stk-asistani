"""Paper analysis 1e: is the Sudan pattern special? Reuters and AFP headlines cited by UCDP, 2022 - Nov 2026, more conflicts.

Only events where UCDP itself states the perpetrator (nothing inferred), so the rule is the same everywhere. Three levels:
  named      the group or army, by name or unmistakable synonym ("ADF", "Islamic State-linked", "RSF", "paramilitaries" in Sudan, "Israeli")
  type only  a kind of group: "rebels", "jihadists", "militia"
  none       nothing, or only "gunmen" / "armed men"
Conflicts need 20+ headlines. Ukraine (9) and Myanmar (2) do not have them: UCDP rarely cites Reuters or AFP there.

Usage: python -m src.paper_compare -> reports/paper_compare.json, reports/paper_compare_headlines.csv
"""
import json
import re

import numpy as np
import pandas as pd

from src.config import PROCESSED, ROOT
from src.paper_code import SPEAK, VICTIM, boot, is_death, low, names, only_paramilitary
from src.paper_sources import AGENCY

P = PROCESSED / "paper"
AREA = {"Israel": "Palestine", "Sudan": "Sudan war", "DR Congo (Zaire)": "DR Congo", "Nigeria": "Nigeria", "Burkina Faso": "Sahel", "Mali": "Sahel", "Niger": "Sahel", "Somalia": "Somalia"}
IS = r"\bislamic state\b|\bis(?:is|il)?[- ](?:linked|allied|backed|affiliated)|\bis(?:is|il)? (?:claims?|group)|\blinked to is\b"
GROUP = {"IS": IS + r"|\badf\b|allied democratic|\biswap\b|boko haram", "JAS": r"boko haram|" + IS + r"|\biswap\b", "JNIM": r"\bjnim\b|al[- ]?qa[ei]da",
         "Al-Shabaab": r"al[- ]?shabaa?b", "URDPC": r"codeco|urdpc", "CODECO-BTD": r"codeco", "AFC": r"\bm23\b|\bafc\b|rwanda-backed", "M23": r"\bm23\b|rwanda-backed",
         "Fulani": r"fulani|herders|herdsmen", "FLA": r"tuareg|\bfla\b", "VDP": r"wazalendo|\bvdp\b|pro-govt|pro-government", "Zaire self-defense group": r"\bzaire\b"}
STATE = {"DR Congo (Zaire)": r"congo\w*|drc|uganda\w*", "Nigeria": r"nigerian?|multinational force|lake chad force", "Burkina Faso": r"burkina|france|french", "Mali": r"mali(?:an)?|france|french|wagner|russian",
         "Niger": r"niger", "Somalia": r"somali\w*|u\.?s\.?|american", "Myanmar (Burma)": r"myanmar|burm\w+|junta|tatmadaw"}
# As for the army in Sudan: the state's forces name the state; a weapon alone ("airstrike kills five") does not, unless a country goes with it
FORCE = r"\b(?:junta|army|military|armed forces|security forces|police|troops|soldiers?|forces)\b"
STRIKE = r"(?:'?s| s)?(?: \w+)? (?:air ?strikes?|drone strikes?|strikes?|air raids?|bomb\w*|drones?)\b"
TYPE = r"(?<!anti-)\b(?:rebels?|militants?|jihadi\w*|islamists?|insurgents?|extremists?|militia\w*|terrorists?|separatists?|bandits?|paramilitar\w*|fighters)\b"
UNKNOWN = "XXX"


def killer(r):
    """Side that UCDP itself records as the only one killing."""
    a, b, civ = r["side_a"], r["side_b"], r["deaths_civilians"] + r["deaths_unknown"]
    if r["type_of_violence"] == 3:
        k = a
    elif civ or bool(r["deaths_a"]) == bool(r["deaths_b"]):
        return None
    else:
        k = a if r["deaths_b"] else b
    return None if str(k).startswith(UNKNOWN) else k


def level(t, k, country):
    t = " ".join(str(t).split())
    if country in ("Israel", "Sudan"):
        party = {"Government of Israel": "ISR", "Government of Sudan": "SAF", "RSF": "RSF", "SFA": "RSF"}[k]
        if names(t, party):
            return "named"
        state = party != "RSF"
    else:
        state, t0 = k.startswith("Government"), low(t)
        if state:
            c = STATE.get(k.removeprefix("Government of "), re.escape(k.removeprefix("Government of ").lower()))
            t0 = re.sub(r"\b(?:soldiers?|troops|police(?:men|man| officers?)?)(?: \w+){0,2}? (?:killed|dead|die[sd]?|killed by)\b", " ", t0)
            pat = rf"(?:{FORCE}|\b(?:{c}){STRIKE})"
            said = rf"\b(?:{c})\b(?: army| military| government| govt)?,? (?:says?|claims?|said)(?: to have| it| army)?(?: has)? kill"
            hit = re.search(said, t0) or re.search(pat, re.sub(r"\b(?:army|military|forces|police|troops)(?:" + SPEAK + ")", " ", t0))
        else:
            pat = f"(?:{GROUP.get(k, re.escape(k.lower()))})"
            hit = re.search(pat, re.sub(pat + "(?:" + VICTIM + ")", " ", t0))
        if hit:
            return "named"
    t0 = re.sub(r"\bkill(?:s|ed|ing)? (?:(?!(?:by|in|as|after|from|when|during)\b)[\w'.-]+ ){0,4}?" + TYPE, " ", low(t))  # "kills 20 fighters": they are the victims
    return "type only" if not state and re.search(TYPE, re.sub(TYPE + "(?:" + VICTIM + r"|\s+(?:killed|dead|die))", " ", t0)) else "none"


def load():
    g = pd.concat([pd.read_parquet(P / "ged16.parquet"), pd.read_parquet(P / "cand.parquet")]).drop_duplicates("id", keep="last").reset_index(drop=True)
    g = g[g["country"].isin(AREA) & (g["date_start"] >= "2022-01-01") & ((g["country"] != "Sudan") | (g["date_start"] >= "2023-04-15"))].copy()
    g["killer"] = [killer(r) for r in g.to_dict("records")]
    ok = {"Israel": ["Government of Israel"], "Sudan": ["Government of Sudan", "RSF", "SFA"]}
    g = g[g["killer"].notna() & np.array([c not in ok or k in ok[c] for c, k in zip(g["country"], g["killer"])])]
    o, h = g["source_office"].fillna("").str.split(";"), g["source_headline"].fillna("").str.split(";")
    x = g[[len(a) == len(b) for a, b in zip(o, h)]].assign(office=o, headline=h).explode(["office", "headline"]).reset_index(drop=True)
    x["headline"] = x["headline"].str.split().str.join(" ")
    x["agency"] = np.select([x["office"].str.strip().str.contains(p, case=False) for p in AGENCY.values()], list(AGENCY), "")
    x = x[(x["agency"] != "") & x["headline"].map(is_death)]
    # a headline that UCDP uses for events with different killers cannot be judged
    x = x[x.groupby("headline")["killer"].transform(lambda s: s.replace("SFA", "RSF").nunique()) == 1].drop_duplicates("headline")
    x["area"], x["level"] = x["country"].map(AREA), [level(h, k, c) for h, k, c in zip(x["headline"], x["killer"], x["country"])]
    x["killer_kind"] = np.where(x["killer"].str.startswith("Government"), "state", "armed group")
    x["one_sided"] = x["type_of_violence"] == 3
    return x


def table(x, label, reps=10000, hit=("named",)):
    rows, rng = [], np.random.default_rng(0)
    ev = x.assign(y=x["level"].isin(hit)).groupby(["area", "id"])["y"].mean()
    s = ev["Sudan war"].values
    for a, d in x.groupby("area"):
        k, v, p = int((d["level"] == "named").sum()), ev[a].values, None
        if a != "Sudan war" and len(v) >= 5 and len(s) >= 5:
            z, d0 = np.concatenate([s, v]), s.mean() - v.mean()
            null = np.array([(lambda q: q[:len(s)].mean() - q[len(s):].mean())(rng.permutation(z)) for _ in range(reps)])
            p = round((1 + (abs(null) >= abs(d0) - 1e-12).sum()) / (1 + reps), 4)
        rows.append({"sample": label, "conflict": a, "headlines": len(d), "events": len(v), "named": round(k / len(d), 3), "ci": boot(d["level"] == "named", d["id"]),
                     "type_only": round((d["level"] == "type only").mean(), 3), "none": round((d["level"] == "none").mean(), 3), "event_mean": round(v.mean(), 3), "p_vs_sudan": p})
    return rows


if __name__ == "__main__":
    C = "DR Congo (Zaire)"
    assert level("ADF rebels kill 14 civilians in eastern DR Congo", "IS", C) == "named" and level("Suspected Islamists kill 21 civilians in eastern Congo", "IS", C) == "type only"
    assert level("Islamic State claims responsibility for attack that killed 9", "IS", C) == "named" and level("20 dead in new DR Congo massacre", "IS", C) == "none"
    assert level("Gunmen kill 24 in central Nigeria", "Fulani", "Nigeria") == "none" and level("Suicide blast kills 20 anti-jihadist fighters in Nigeria", "JAS", "Nigeria") == "none"
    assert level("Niger says army killed 40 jihadists", "Government of Niger", "Niger") == "named" and level("Eight soldiers killed in jihadist-torn Burkina", "Government of Burkina Faso", "Burkina Faso") == "none"
    assert level("More than 50 killed in rebel attacks in DR Congo", "IS", C) == "type only" and level("Somali, US forces kill Islamist with $10 million bounty", "Government of Somalia", "Somalia") == "named"
    for c in ("Nigeria", "Mali", "Burkina Faso"):  # a weapon alone names nobody, as in Sudan and Palestine
        assert level("Airstrike kills five civilians", f"Government of {c}", c) == "none"
    assert level("Nigerian air strike kills 5", "Government of Nigeria", "Nigeria") == "named" and level("Army kills 5 villagers", "Government of Mali", "Mali") == "named"
    assert level("RSF attack kills 5", "SFA", "Sudan") == "named" and level("Drone strike kills 36 in Sudan", "RSF", "Sudan") == "none"
    x = load()
    civ = x[x["one_sided"]]
    rows = (table(x, "all") + table(civ, "civilians killed (one-sided)") + table(civ[civ["killer_kind"] == "armed group"], "civilians killed by armed groups")
            + table(civ[civ["date_start"] >= "2023-04-15"], "civilians killed, since 15 Apr 2023"))
    # "paramilitary" may be read as a type, like "rebels", and not as a name for the RSF
    strict = civ.copy()
    only = np.array([only_paramilitary(h, k) for h, k in zip(strict["headline"], strict["killer"])])
    strict.loc[only, "level"] = "type only"
    rows += table(strict, "one-sided, 'paramilitary' counted as a type")
    rows += table(strict, "one-sided, event mean and p for named OR type", hit=("named", "type only"))
    (ROOT / "reports/paper_compare.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    x[["id", "date_start", "country", "area", "killer", "one_sided", "best", "agency", "headline", "level"]].to_csv(ROOT / "reports/paper_compare_headlines.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(rows).to_string()); print(civ.groupby(["area", "killer"]).agg(n=("id", "size"), named=("level", lambda s: (s == "named").mean())).query("n>4").round(2).to_string())
