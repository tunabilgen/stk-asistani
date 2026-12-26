"""Paper analysis 5: is the wording gap only about the weapon? Large Western outlets, English headlines (from URLs) since 7 Oct 2023.

Same rules for the victim and the words as paper_words. Compared separately:
  gun    killed by gunfire or stabbing, no bombing words ("execute" does not select a headline here: it is one of the words being counted)      bomb   strikes, missiles, shells, drones
  site   hospital, school, refugee camp, shelter, medics, aid queue        aid_fire   people shot while waiting for aid
Headlines about courts and hate crimes in the US are left out ("murder" is a legal term there).
Usage: python -m src.paper_evidence -> reports/paper_evidence.json, reports/paper_word_headlines.csv (needs paper_words first)
"""
import json

import pandas as pd
from scipy.stats import fisher_exact

from src.config import PROCESSED, ROOT
from src.paper_code import wilson
from src.paper_words import MAINSTREAM, OCT7, TABLOID

GUN = r"\b(?:shot|shoots?|shootings?|gunned|gunfire|gunm[ae]n|open(?:s|ed)? fire|opens? fire|opening fire|stabb?\w*|snipers?|ramming)\b"
BOMB = r"\b(?:air ?strikes?|strikes?|bomb\w*|shell(?:s|ed|ing)|missiles?|rockets?|drones?|raids?)\b"
SITE = r"\b(?:hospitals?|schools?|aid (?:site|seekers?|convoy|queue|center|centre|distribution|trucks?|point|line)|seeking (?:aid|food)|waiting for (?:aid|food)|refugee camp|shelter|church|ambulances?|medics|paramedics)\b"
AID = r"\b(?:aid|food)\b"
COURT = r"illinois|landlord|czuba|chicago|vermont|death penalty|embassy|museum|washington|colorado|boulder|amess|jury|trial|court|hate crime"


def table(x, label):
    t = x.groupby("victim")["atrocity"].agg(["sum", "size"]).astype(int)
    rows = [{"sample": label, "victims": v, "headlines": int(n), "with_word": int(k), "share": round(k / n, 3), "ci": wilson(int(k), int(n))} for v, (k, n) in t.iterrows()]
    if {"Israelis", "Palestinians"} <= set(t.index):
        p = fisher_exact([[k, n - k] for k, n in t.loc[["Israelis", "Palestinians"]].values])[1]
        rows = [r | {"p_israelis_vs_palestinians": float(f"{p:.2g}")} for r in rows]
    return rows


if __name__ == "__main__":
    assert not pd.Series(["hamas executed six hostages"]).str.contains(GUN)[0]
    for t, g, b, s in (("many shot dead waiting for aid", 1, 0, 1), ("airstrike hits school", 0, 1, 1), ("gunman kills three", 1, 0, 0)):
        x = pd.Series([t])
        assert (x.str.contains(GUN)[0], x.str.contains(BOMB)[0], x.str.contains(SITE)[0]) == (bool(g), bool(b), bool(s)), t
    a = pd.read_parquet(PROCESSED / "paper/words.parquet")
    a = a[a["dom"].str.contains(MAINSTREAM) & ~a["key"].str.contains(COURT)].copy()
    a["gun"] = a["key"].str.contains(GUN) & ~a["key"].str.contains(BOMB)
    a["bomb"] = a["key"].str.contains(BOMB) & ~a["key"].str.contains(GUN)
    a["site"], a["aid_fire"] = a["key"].str.contains(SITE), a["key"].str.contains(GUN) & a["key"].str.contains(AID)
    a["oct7"] = a["key"].str.contains(OCT7)
    rows = []
    for l, x in (("all", a), ("since 2024, without headlines on 7 October", a[(a["added"] >= "20240101") & ~a["oct7"]]), ("without tabloids and Fox", a[~a["dom"].str.contains(TABLOID)])):
        rows += table(x, l)
        for k in ("gun", "bomb", "site", "aid_fire"):
            rows += table(x[x[k]], f"{l}: {k}")
    (ROOT / "reports/paper_evidence.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    a = a.sort_values(["victim", "added"]).rename(columns={"added": "day", "key": "headline_from_url", "atrocity": "word_found_by_code"})
    a[["day", "dom", "victim", "headline_from_url", "gun", "bomb", "site", "aid_fire", "oct7", "word_found_by_code", "url"]].to_csv(ROOT / "reports/paper_word_headlines.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(rows).to_string())
    print(a[a["aid_fire"]][["day", "dom", "victim", "headline_from_url"]].to_string())
