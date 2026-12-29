"""Paper analysis: shared coding rules. Who killed (from UCDP) and does a headline name that party? EN / TR / AR.

Perpetrator of a UCDP event, with the evidence behind it:
  coded     one-sided violence with a named actor, or a battle event where only one side has deaths
  inferred  civilian / unknown deaths in a battle event, where geography leaves one party: Gaza and the West Bank
            under attack from Israel, Ukrainian territory under attack from Russia. UCDP does not state this itself.
  none      Sudan civilians killed in army-RSF fighting, both sides with deaths, or an actor UCDP codes as unknown (XXX)
Sudan's RSF appears as "SFA" (Sudan Founding Alliance) in recent UCDP releases.
"""
import re

import numpy as np
import pandas as pd

RUS, UKR, ISR = "Government of Russia (Soviet Union)", "Government of Ukraine", "Government of Israel"
PARTY = {RUS: "RUS", UKR: "UKR", ISR: "ISR", "RSF": "RSF", "SFA": "RSF", "Government of Sudan": "SAF",
         "Hamas": "PAL", "PIJ": "PAL"}
# Civilians or unidentified dead inside Israel (UCDP adm_1 is an Israeli district): the inference "only Israel can have killed them" fails there,
# e.g. 494422 is 163 dead on 7 October 2023. All such events in GED 26.1 and the 2026 candidates; check again when the data are updated.
IN_ISRAEL = {457526, 477057, 477087, 494211, 494422, 496802, 504042, 504491, 533878, 544444, 555844, 564098, 569422, 583851}

# ---------- headline vocabulary ----------
KILL = (r"\b(?:kill(?:s|ed|ing|ings)?|massacre[sd]?|slaughter(?:s|ed)?|murder(?:s|ed)?|shot dead|gunned down|execut(?:es|ed|ing)|slain)\b"
        r"|öldür|katlet|katliam|قتل|يقتل|تقتل|مقتل|مجزرة|مجازر|اغتيال|اغتال|إعدام")
DIE = (r"\b(?:die[sd]?|dying|dead|deadly|deaths?|death toll|lives lost|claims? (?:the )?li(?:fe|ves)|perish(?:ed)?|fatal(?:ities|ly)?|martyr(?:s|ed)?|bodies)\b"
       r"|öldü\b|ölü\b|ölüm|hayatını kaybet|can verdi|şehit|can kayb|شهيد|شهداء|شهيدين|استشهاد|استشهد|يستشهد|وفاة|ضحايا|ضحية|مصرع|قتلى|قتيل|جثث|جثامين")
ACTOR = {
    "ISR": r"\b(?:israel\w*|idf|settlers?|zionis\w*|occupation(?:'s)?|netanyahu)\b|israil|siyonist|yerleşimci|işgalci|işgal güç|إسرائيل|اسرائيل|الاحتلال|احتلال|صهيون|مستوطن",
    "RUS": r"\b(?:russia\w*|moscow|kremlin|putin|invaders|occupiers|enemy)\b|rusya|\brus\b|\bruslar|روسي|روسيا|موسكو",
    "UKR": r"\bukrain\w*(?:'s)? (?:\w+ )?(?:strikes?|drones?|attacks?|shelling|forces|army|missiles?|troops)\b|\b(?:kyiv|kiev)(?:'s)? (?:strikes?|attacks?|drones?)\b"
           r"|ukrayna(?:'n[ıi]n)? (?:saldır|iha|drone|insansız|ordu)|(?:هجوم|قصف|مسيّ?رات?|ضربات?) أوكراني",
    "RSF": r"\b(?:rsf(?:'s)?|rapid support|paramilitar\w*|janjaweed|sfa|founding alliance|tasee?s|hemedti)\b|\bhdk\b|hızlı destek|الدعم السريع|الجنجويد|جنجويد|تأسيس|حميدتي",
    "SAF": r"(?<!against )(?<!anti-)(?<!against the )\b(?:army|military(?! (?:hospital|school|base|rule|coup|takeover|government))|saf|armed forces|security forces|police|troops|soldiers|government (?:air ?)?(?:strikes?|forces)|warplanes?|burhan|sudanese (?:drones?|air) ?(?:attacks?|strikes?))\b|\bordu\w*|الجيش|القوات المسلحة|الطيران الحربي",
    "PAL": r"\b(?:hamas|palestinian (?:gunm[ae]n|militants?|attackers?|assailants?)|islamic jihad|al-qassam)\b|hamas|حماس|القسام",
}
# "Israel says", "army denies": the party speaks or answers, which does not name it as the killer
SPEAK = (r"['\"]?\s+(?:(?:says?|said|claims?|confirms?|announces?)(?! (?:it |they(?:'ve)? |its \w+ |to )?(?:has |have |had )?kill)|accuses?|denies|denied|reports?|vows?|condemns?|urges?|calls|demands?|rejects?|mourns?)\b")
# "RSF media official killed in airstrike": the party is the victim
VICTIM = r"\s+(?:[\w-]+ ){0,2}?(?:officials?|fighters?|soldiers?|commanders?|leaders?|members?|spokes\w+|operatives?|militants?) (?:\w+ )?(?:killed|dead|dies|died|shot dead)\b"
# A country that appears only as the place, the target, the name of the war or the nationality of the dead is not named as the killer
_ACT = (r"(?:'s| s\b|(?: (?!hamas|palest)\w+){0,2} (?:air|(?:direct )?hit|(?:air)?strikes?|attacks?|raids?|bomb\w*|shell\w*|missiles?|rockets?|drones?|fire|gunfire|war|assault|offensive|operation|forces?|army|military|troops|soldiers?|police|tanks?|"
        r"settlers?|genocid\w*|massacres?|siege|kill\w*|invasion|incursion|aggression|onslaught|snipers?|jets?|warplanes?|occupation)\b)")
_C, _X = r"(?:israel|russia)", r"(?:hamas|gaza|palestin\w*|ukrain\w*)"
_WAR = r"(?:war|conflict|crisis|ceasefire|truce|live|latest|news|updates?)\b"
CONTEXT = "|".join([
    rf"\b(?:israeli?|russian?|russo)[- –]+(?:and )?{_X}[- ]+(?:\w+ )?{_WAR}", rf"\b{_X}[- –]+(?:and )?(?:israeli?|russian?)[- ]+{_WAR}", r"\bisrael news\b",
    rf"\b(?:war|conflict|fighting) (?:between|with) {_C}\b",
    rf"\b(?:attacks?|assaults?|(?:air)?strikes?|raids?|rockets?|missiles?|fire[sd]?|barrage|ambush|war|massacre) (?:on|at|into|against|targeting) (?:the |an? |southern |northern |central |western )?{_C}(?:n|ns|i|is)?\b",
    rf"\b(?:in|inside|into|near|across|around|within|outside|to|southern|northern|central) {_C}\b(?!{_ACT})",
    r"\b(?:israeli|russian)(?: \w+)? (?:border|frontier)\b(?! (?:police|guards?|forces?|officers?))", r"\bisraeli (?:bus|embassy|town|city|village|kibbutz\w*|music festival|hostages?|captives?|civilians?)\b",
    r"\bisraelis\b(?: \w+){0,2}? (?:killed|dead|die[sd]?|shot|murdered|wounded)\b",
    rf"\b(?:kill(?:s|ed|ing)?|murder(?:s|ed)?|shot|shoots?|wound(?:s|ed)?) (?:(?!(?:by|in|as|after|from|when|during)\b)\w+ ){{0,3}}?israelis?\b(?!{_ACT})",
    r"\bisrail'?(?:e|de|deki)\b", r"\b(?:israil|rusya)[- –]+(?:hamas|filistin|ukrayna) (?:savaş|çatışma)\w*", r"(?:على|في|داخل) (?:إسرائيل|اسرائيل)(?!ي)"])
# "Israeli military says", "Israel's defence minister": the office of the speaker; "recovers": Israel brings back the dead
ROLE = r"(?:(?:'?s| s)? (?:army|military|defen[cs]e|forces?|ministry|minister|pm|police|officials?|government|media|prime|foreign|authorities|ambassador|envoy|spokes\w+)){0,3}"
RECOVER = r"\s+(?:recovers?|recovered|retrieves?|retrieved|identif(?:y|ies|ied)|receives?|received)\b"
WEAPON = (r"\b(?:air ?strikes?|strikes?|drones?|shelling|shells?|bomb(?:s|ing|ings|ed|ardment)?|missiles?|rockets?|attack(?:s|ed)?|raids?|gunfire|shooting|fire)\b"
          r"|saldırı|bombard|hava harekat|füze|\biha\b|dron|kurşun|قصف|غارة|غارات|مسير|هجوم|صاروخ|نيران|رصاص")
DRONE = r"\bdrones?\b|\buavs?\b|\bshaheds?\b|\biha\b|\bdron|insansız|مسير|مسيّر|درون"
AIR = r"\b(?:air ?strikes?|air raids?|warplanes?|air ?raids?|missiles?|rockets?|glide bombs?|air bombs?|aerial)\b|hava saldırı|füze|غارة|غارات|صاروخ|صواريخ|طيران"
ARTILLERY = r"\b(?:shell(?:s|ed|ing)?|artillery|mortars?)\b|topçu|havan|قصف مدفعي|مدفعية|قذائف"
GROUND = r"\b(?:shot|shooting|gunfire|gunm[ae]n|open(?:s|ed)? fire|execut\w+|stab\w*|raid(?:s|ed)?|storm(?:s|ed)?|massacre[sd]?|troops|soldiers?)\b|kurşun|baskın|asker|رصاص|إعدام|اقتحام"


def low(t):
    return str(t).replace("İ", "i").replace("I", "ı" if re.search("[ğşİı]", str(t)) else "i").lower().replace("’", "'")


def is_death(t):
    t = low(t)
    return bool(re.search(KILL, t) or re.search(DIE, t))


def names(t, party):
    """True if the headline names this party, other than only as a speaker."""
    t = low(t)
    pat = f"(?:{ACTOR[party]})"
    t = re.sub(pat + ROLE + "(?:" + SPEAK + "|" + RECOVER + ")", " ", t)
    return bool(re.search(pat, re.sub(CONTEXT, " ", re.sub(pat + VICTIM, " ", t))))


def only_paramilitary(t, party):
    """The RSF is named only as "paramilitaries", which many readers will take as a type and not as a name."""
    return party in ("RSF", "SFA") and names(t, "RSF") and not names(re.sub(r"\bparamilitar\w*", " ", low(t)), "RSF")


def frame(t, party):
    """actor = the UCDP perpetrator is named; no_actor = 'killed' but not by whom; agentless = no killing verb."""
    if not is_death(t):
        return None
    if names(t, party):
        return "actor"
    return "no_actor" if re.search(KILL, low(t)) else "agentless"


def weapon(t):
    """Attack type as given in the text; the order matters (a 'drone strike' is a drone attack)."""
    t = low(t)
    for k, pat in (("drone", DRONE), ("air/missile", AIR), ("artillery", ARTILLERY), ("ground", GROUND)):
        if re.search(pat, t):
            return k
    return "not stated"


def perpetrator(r):
    """(party, evidence) for one UCDP row, or (None, reason)."""
    a, b, t = r["side_a"], r["side_b"], r["type_of_violence"]
    if str(a).startswith("XXX"):
        return None, "unknown to UCDP"
    if t == 3:
        return (PARTY[a], "coded") if a in PARTY else (None, "other actor")
    if t != 1 or a not in PARTY:
        return None, "other actor"
    da, db, dc = r["deaths_a"], r["deaths_b"], r["deaths_civilians"] + r["deaths_unknown"]
    if da and db:
        return None, "both sides killed"
    if a == ISR and b in ("Hamas", "PIJ") and not da and r["country"] == "Israel":
        if dc and r.get("id") in IN_ISRAEL:
            return None, "unclear"
        return "ISR", "coded" if db and not dc else "inferred"
    if a == RUS and b == UKR:
        if r["country"] != "Ukraine":
            return ("UKR", "coded") if da and not dc else (None, "unclear")
        if not da and (db or dc):
            return "RUS", "coded" if db and not dc else "inferred"
        return ("UKR", "coded") if da and not dc else (None, "unclear")
    if dc:
        return None, "civilians in two-sided fighting"
    if db and b in PARTY and not da:
        return PARTY[a], "coded"
    if da and b in PARTY and not db:
        return PARTY[b], "coded"
    return None, "unclear"


def wilson(k, n, z=1.96):
    if not n:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return round(max(c - h, 0.0), 3), round(min(c + h, 1.0), 3)


def boot(y, event, reps=4000):
    """95% interval of a share by resampling whole events, because the headlines of one event are not independent.
    All or none named: resampling cannot vary, so the Wilson interval for the number of events."""
    y = pd.Series(np.asarray(y, dtype=float)).groupby(np.asarray(event)).agg(["sum", "size"]).values
    k, n = y.sum(axis=0)
    if k in (0, n):
        return wilson(len(y) if k else 0, len(y))
    w = np.random.default_rng(0).multinomial(len(y), np.full(len(y), 1 / len(y)), reps) @ y
    return tuple(round(float(q), 3) for q in np.quantile(w[:, 0] / w[:, 1], [0.025, 0.975]))


def share(df, by):
    """Share of headlines that name the perpetrator, per group, with a 95% interval that resamples events."""
    rows = []
    for k, x in df.groupby(by):
        n, a = len(x), int((x["frame"] == "actor").sum())
        rows.append({**dict(zip(by, k if isinstance(k, tuple) else (k,))), "n": n, "named": round(a / n, 3), "ci": boot(x["frame"] == "actor", x["event" if "event" in x else "id"]),
                     "killed_no_actor": round((x["frame"] == "no_actor").mean(), 3), "agentless": round((x["frame"] == "agentless").mean(), 3)})
    return pd.DataFrame(rows)


if __name__ == "__main__":  # self-check
    ev = dict(side_a=ISR, side_b="Hamas", type_of_violence=1, deaths_a=0, deaths_b=0, deaths_civilians=0, deaths_unknown=163, country="Israel")
    assert perpetrator(ev | {"id": 494422})[0] is None and perpetrator(ev | {"id": 1}) == ("ISR", "inferred")
    assert frame("Israeli strike kills 4 in Gaza", "ISR") == "actor"
    assert frame("Israel says 4 killed in Gaza", "ISR") == "no_actor"
    assert frame("Drone strike kills 36 in Sudan", "RSF") == "no_actor"
    assert frame("Five killed in RSF drone strikes on North Darfur", "RSF") == "actor"
    assert frame("100 dead in El Fasher", "RSF") == "agentless"
    assert frame("İsrail Gazze'de 5 kişiyi öldürdü", "ISR") == "actor"
    assert frame("6 شهداء في غارات للاحتلال على غزة", "ISR") == "actor"
    assert frame("مقتل 5 في هجوم بمسيرة على الأبيض", "RSF") == "no_actor"
    assert frame("New aid convoy enters Gaza", "ISR") is None
    assert frame("One killed in Sudan protest against military: medics", "SAF") == "no_actor"
    assert frame("Protester shot dead by security forces in Omdurman", "SAF") == "actor"
    assert frame("RSF media official killed in airstrike on Kordofan border", "RSF") == "no_actor"
    assert frame("Alliance 'Tasees' Claims 21 Civilians Killed in West Kordofan Airstrikes", "RSF") == "no_actor"
    assert frame("Sudanese drone attack killed over 150 people in Abyei market", "SAF") == "actor"
    assert frame("Israel says it killed two Hamas members in Gaza", "ISR") == "actor"
    assert frame("Sudan's army says they've killed RSF Darfur commander", "SAF") == "actor"
    for t in ("Hamas attack on Israel kills 5", "Israel-Hamas war: 5 killed", "Five killed near the Israeli border", "israel recovers bodies of two hostages", "Three Israelis killed in West Bank",
              "Israeli military says 4 killed in Gaza", "news israel news three dead in gaza", "Gunmen kill two Israelis"):
        assert frame(t, "ISR") != "actor", t
    for t in ("Israeli military says it killed 4 in Gaza", "israel s attack on gaza kills 9", "five killed in israel s strike on gaza", "Israel-Hamas war: Israeli strike kills 5", "Israeli border police kill teen in Jenin",
              "3 palestinians killed israeli army raid", "Nine killed in Israel West Bank raid", "israeli army claims it killed five palestinians", "two staff killed israeli direct hit gaza", "5 killed in israel s ongoing ceasefire violations", "israel rescues 4 hostages in attacks that kill 200"):
        assert frame(t, "ISR") == "actor", t
    assert frame("Four dead in Kyiv, Russia-Ukraine war", "RUS") != "actor" and frame("Russian attack kills 4 in Kyiv", "RUS") == "actor"
    assert only_paramilitary("Sudan paramilitaries kill 5", "RSF") and not only_paramilitary("Paramilitary RSF kills 5", "RSF") and not only_paramilitary("5 killed", "RSF")
    lo, hi = boot([1, 1, 1, 0, 0, 1] * 20, sorted(list(range(12)) * 10)); assert lo < 0.667 < hi
    assert boot([1] * 50, list(range(5)) * 10) == wilson(5, 5)
    assert weapon("Drone strike kills 36") == "drone"
    base = dict(country="Sudan", side_a="Government of Sudan", side_b="SFA", type_of_violence=1, deaths_a=0, deaths_b=0, deaths_civilians=5, deaths_unknown=0)
    assert perpetrator(base)[0] is None
    assert perpetrator({**base, "side_a": "SFA", "side_b": "Civilians", "type_of_violence": 3}) == ("RSF", "coded")
    print("ok")
