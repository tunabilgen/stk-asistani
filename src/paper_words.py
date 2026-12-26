"""Paper analysis 4: how are the dead described? Words and verbs by who was killed, English headlines (from URLs) since 7 Oct 2023.

Victims: Palestinians, Israelis, Sudanese (civilians), Ukrainians. The victim is read from the headline by rules (see VICTIM_RULES); unclear ones are left out.
  atrocity   massacre, murder, slaughter, butcher, execute, atrocity
  killed     an active killing verb (kill, shot dead ...)       died only   die, dead, death toll, with no killing verb
Usage: python -m src.paper_words -> reports/paper_words.json
"""
import json
import re

import pandas as pd

from src.config import PROCESSED, ROOT
from src.paper_code import KILL, low, names, wilson
from src.paper_match import off_target

P = PROCESSED / "paper"
ATROCITY = r"\b(?:massacre[sd]?|murder(?:s|ed|ing|ous)?|slaughter(?:s|ed|ing)?|butcher(?:s|ed|ing)?|execut(?:e|es|ed|ing|ion|ions)|atrocit(?:y|ies))\b"
K = r"(?:kill(?:s|ed|ing|ings)?|massacre[sd]?|murder(?:s|ed|ing)?|slaughter(?:s|ed)?|shot dead|dead|dies|died|die|executed|deaths?)"
PAL = r"(?:palestinians?|gazans?|(?:in|on|across|around|near|over|central|northern|southern) (?:the )?(?:gaza|west bank|rafah|khan younis|jenin|nablus|jabalia|deir al balah))"
ISR = r"(?:israelis?|israeli (?:soldiers?|troops|hostages?|civilians?|man|woman|teen\w*|children|family|settlers?|officers?|reservists?)|idf (?:soldiers?|troops|officers?|reservists?)|hostages?|(?:in|near) (?:tel aviv|jerusalem|israel)|nova|kibbutz|supernova|bibas)"
SUD = r"(?:sudanese|(?:in|on|across|near|over) (?:the )?(?:sudans?|darfurs?|khartoum|el fasher|al fashir|omdurman|kordofan|gezira|el geneina|\w+ darfur|sudan \w+))"
UKR = r"(?:ukrainians?|(?:in|on|across|near|over) (?:ukraines?|kyiv|kharkiv|odesa|odessa|zaporizhzhia|dnipro|kherson|sumy|lviv|kramatorsk))"
OCT7 = r"\b(?:oct(?:ober)? 7|7 oct(?:ober)?|october 7th)\b"
WHO = {"Palestinians": PAL, "Israelis": ISR, "Sudanese": SUD, "Ukrainians": UKR}
MAINSTREAM = (r"(?:^|\.)(?:cnn\.com|nytimes|washingtonpost|wsj\.com|usatoday|latimes|nbcnews|cbsnews|abcnews|foxnews|nypost|newsweek|time\.com|politico|apnews|reuters|npr\.org|"
              r"theguardian|independent\.co\.uk|dailymail|telegraph\.co\.uk|thetimes\.co|express\.co\.uk|mirror\.co\.uk|thesun\.co|news\.sky|lbc\.co|standard\.co\.uk|"
              r"france24|dw\.com|euronews|rte\.ie|abc\.net\.au|sbs\.com\.au|cbc\.ca|ctvnews|globalnews)")
TABLOID = r"(?:^|\.)(?:dailymail|nypost|foxnews|express\.co|thesun|mirror)"  # large general news outlets; party papers, aggregators and advocacy sites are out
KILLER = {"Palestinians": "ISR", "Israelis": "PAL", "Sudanese": None, "Ukrainians": "RUS"}


def victim(t):
    """Exactly one group sits next to a word for killing or dying, otherwise None."""
    t = re.sub(r"[^\w\s]", " ", low(t))
    got = set()
    for w, pat in WHO.items():
        if re.search(rf"\b{K}\b(?: \w+){{0,6}}? {pat}\b|\b{pat}(?: \w+){{0,3}}? {K}\b", t):
            got.add(w)
    if re.search(OCT7, t) and not re.search(r"\b(?:gaza|palestinian)", t):
        got.add("Israelis")
    # "Israeli strike kills 5 in Gaza": Israel is the killer; "Hamas kills Israeli": Palestinians are not the victims
    if got == {"Palestinians", "Israelis"} or got == {"Israelis"}:
        if re.search(r"\bisraelis? (?:air ?|drone )?(?:strikes?|forces?|army|military|fire|raids?|attacks?|shelling|bomb\w*|troops (?:kill|shoot)|soldiers? (?:kill|shoot)|settlers? (?:kill|shoot|attack)|airstrikes?|police)\b|\bisrael (?:kills?|killed|strikes?|bombs?)\b", t):
            got -= {"Israelis"}
            got |= {"Palestinians"} if re.search(PAL + r"|gaza|west bank", t) else set()
        elif len(got) == 2 and re.search(r"israeli (?:soldiers?|troops|hostages?|civilians?|man|woman)|idf (?:soldiers?|troops)", t):
            got = {"Israelis"}
    return got.pop() if len(got) == 1 else None


def load():
    a = pd.read_parquet(P / "long_articles.parquet", columns=["url", "dom", "family", "added", "slug", "countries"])
    a = a[a["added"] >= "20231007"].copy()
    a["key"] = a["slug"].str.replace(r"\b\w*\d{5,}\w*\b", " ", regex=True).str.split().str.join(" ").str.lower()
    a = a.drop_duplicates(["dom", "key"])
    a["victim"] = a["key"].map(victim)
    a = a[a["victim"].notna() & ~a["key"].str.contains("leban|hezbollah|syria|yemen|iran|vermont|moscow|south sudan")].copy()
    a["atrocity"] = a["key"].str.contains(ATROCITY)
    a["kill"] = a["key"].map(lambda t: bool(re.search(KILL, t)))
    a["named"] = [names(t, KILLER[v]) if KILLER[v] else names(t, "RSF") or names(t, "SAF") for t, v in zip(a["key"], a["victim"])]
    a["copies"] = a.groupby("key")["dom"].transform("nunique")
    return a


def table(a, label):
    rows = []
    for v, x in a.groupby("victim"):
        n = len(x)
        rows.append({"sample": label, "victims": v, "headlines": n, "atrocity_word": round(x["atrocity"].mean(), 3), "ci": wilson(int(x["atrocity"].sum()), n),
                     "died_only": round((~x["kill"]).mean(), 3), "killer_named": round(x["named"].mean(), 3)})
    return rows


if __name__ == "__main__":
    for t, v in (("Israeli strike kills 5 in Gaza", "Palestinians"), ("Hamas killed 3 Israelis", "Israelis"), ("Two Israeli soldiers killed in Gaza", "Israelis"), ("Palestinian teen shot dead in West Bank", "Palestinians"),
                 ("Drone strike kills 36 in Sudan", "Sudanese"), ("Survivors of October 7 massacre speak", "Israelis"), ("Israeli forces kill Palestinian in Jenin", "Palestinians"), ("Russian attack kills 4 in Kharkiv", "Ukrainians")):
        assert victim(t) == v, (t, victim(t))
    a = load()
    a.to_parquet(P / "words.parquet")
    west = a[a["dom"].str.contains(MAINSTREAM)]
    rows = table(a, "all outlets") + table(west, "Western mainstream") + table(a[a["family"] == "Arab"], "Arab outlets") + table(a[a["family"] == "Turkish"], "Turkish outlets") + table(a[a["family"] == "Israeli"], "Israeli outlets") + table(a.drop_duplicates("key"), "each story once")
    noct = west[(west["added"] >= "20240101") & ~west["key"].str.contains(OCT7)]
    rows += table(noct, "Western mainstream since 2024, without headlines on 7 October")
    for l, x in (("Western mainstream without tabloids and Fox", west), ("same, since 2024, without headlines on 7 October", noct)):
        rows += table(x[~x["dom"].str.contains(TABLOID)], l)
    for d, x in west.groupby("dom"):
        if (x["victim"].value_counts().reindex(["Palestinians", "Israelis"]).fillna(0) >= 40).all():
            rows += table(x[x["victim"].isin(["Palestinians", "Israelis"])], d)
    (ROOT / "reports/paper_words.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(pd.DataFrame(rows).to_string())
