"""Paper analysis, step 2: real headlines for the GDELT violence news, matched to UCDP events.

  python -m src.paper_match titles   fetch page titles (resumes; one site is never hit by more than 2 requests at once)
  python -m src.paper_match match    -> data/processed/paper/matched.parquet

A headline is matched to a UCDP event when all of these hold:
  date    the article appeared 0-3 days after the event started (events longer than 3 days are left out)
  place   GDELT puts the article within 25 km of the event, or the title contains the UCDP place name
          (or: 10+ dead, no usable place, and only one event in the country fits the number)
  number  a number of dead in the title lies between UCDP's low and high estimate          -> level "event"
Without the number the event stays open; if every candidate event has the same perpetrator   -> level "party"
"""
import html
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlparse

import numpy as np
import pandas as pd
import requests

from src.config import PROCESSED, USER_AGENT
from src.framing import FAMILY, slug
from src.paper_code import ACTOR, frame, is_death, low, perpetrator, weapon

P = PROCESSED / "paper"
FIPS = {"SU": "Sudan", "GZ": "Israel", "WE": "Israel", "IS": "Israel", "UP": "Ukraine"}  # UCDP files Gaza under Israel
IRAN = r"presstv|tasnim|farsnews|irna\.ir|mehrnews|tehrantimes|hispantv"
# Arabic-language and other Arab outlets that the project's older list does not have
ARAB = (r"\.(?:sa|ae|eg|ps|sd|sy|iq|jo|lb|qa|ly|ye|kw|om|bh|dz|ma|tn)$|shorouk|alquds|palinfo|dostor|vetogate|assabeel|bokra|elwatannews|sudanile|"
        r"sudantribune|dabanga|darfur24|almasryalyoum|alfajertv|jo24|alhourriah|arabi21|addustour|alghad|aljadeed|akhbar|arabic\.|alanba|"
        r"omandaily|imemc|naharnet|yalibnan|albiladpress|alriyadh|okaz|asharq|alhurra|skynewsarabia|sarayanews|saidaonline|emaratalyoum|qudsnet|shfanews|"
        r"albawaba|gulfnews|khaleejtimes|ahram|egypttoday|altaghyeer|alrakoba|elbalad|youm7|masrawy|almayadeen|alalam|al-monitor|manar")
TURK = r"haber|turkiye|anlatilaninotesi|evrensel|yeniasya|yeniakit|milligazete|sozcu|odatv|turkishminute|turkiyetoday|gazeteduvar|sondakika|mynet"
NOT_TURK = r"\.az$|azeri"


def family(dom):
    if "alquds" in dom:  # alquds.co.uk is an Arab daily printed in London
        return "Arab"
    if re.search(IRAN, dom):
        return "Iranian"
    old = next((n for n, p in FAMILY if re.search(p, dom)), "other")
    if old in ("Israeli", "Turkish") or (old != "other" and not re.search(r"arabic\.|^arabic", dom)):
        return "Arab" if old.startswith("Arab") else old
    if re.search(ARAB, dom):
        return "Arab"
    return "Turkish" if re.search(TURK, dom) and not re.search(NOT_TURK, dom) else "other"


DATE = r"\b20[12]\d(?: ?[01]?\d(?: ?[0-3]?\d)?)?\b|\b[0-3]?\d [01]?\d 20[12]\d\b|\b\d{5,}\b"
ABOUT = {"Sudan": r"sudan|darfur|kordofan|khartoum|fasher|abyei|\brsf\b|سودان|دارفور|كردفان|خرطوم|hartum",
         "Israel": r"gaza|palestin|west bank|israel|\bidf\b|hamas|غز|ضفة|فلسطين|احتلال|إسرائيل|gazze|filistin|batı şeria|israil",
         "Ukraine": r"ukrain|kyiv|kiev|russia|أوكراني|روسي|ukrayna|rusya|\brus\b",
         "DR Congo (Zaire)": r"congo|\bdrc\b|\bkivu\b|ituri|\bm23\b|\badf\b|\bgoma\b", "Myanmar (Burma)": r"myanmar|burm|junta|rohingya|rakhine|sagaing"}


BARRED = r"(?:^|\.)bbc\."  # the BBC's terms do not allow automated collection, so its pages are neither fetched nor used


def articles():
    """One row per URL: first seen, family, countries, and the city-level places GDELT found."""
    cache = P / "articles.parquet"  # delete it if the GDELT files change
    if cache.exists():
        a = pd.read_parquet(cache)
        return a[~a["dom"].str.contains(BARRED)].reset_index(drop=True)
    use = ["url", "added", "feed", "fips", "geo_type", "lat", "lon"]
    d = pd.concat([pd.read_parquet(f, columns=use, filters=[("fips", "in", list(FIPS))]) for f in sorted((P / "gdelt").glob("*.parquet"))], ignore_index=True)
    d["lat"], d["lon"] = pd.to_numeric(d["lat"], errors="coerce"), pd.to_numeric(d["lon"], errors="coerce")
    d["city"] = d["geo_type"].isin(["3", "4"])
    g = d.groupby("url")
    a = g.agg(added=("added", "min"), feed=("feed", "first"), countries=("fips", lambda s: sorted({FIPS[x] for x in s}))).reset_index()
    pts = d[d["city"]].groupby("url")[["lat", "lon"]].apply(lambda x: sorted(set(map(tuple, x.round(3).values.tolist()))))
    a["pts"] = [pts.get(u, []) for u in a["url"]]
    a["dom"] = [(urlparse(u).hostname or "").removeprefix("www.") for u in a["url"]]
    a["family"] = a["dom"].map(family)
    a["slug"] = [slug(unquote(u.split("//", 1)[-1].partition("/")[2])).strip() for u in a["url"]]
    a["slug"] = a["slug"].str.replace(DATE, " ", regex=True).str.strip()  # dates in URLs are not death counts
    a.to_parquet(cache)
    return a[~a["dom"].str.contains(BARRED)].reset_index(drop=True)


BAD = re.compile(r"just a moment|verifying|access denied|attention required|are you a robot|please hold|403|404|not found|error|bot verification|security check|subscribe to read", re.I)
_lock = threading.Lock()


def title(job):
    u, _ = job
    try:
        with requests.get(u, headers={"User-Agent": USER_AGENT}, timeout=(5, 8), stream=True) as r:
            if r.status_code != 200:
                return u, None, str(r.status_code)
            raw, end = b"", time.time() + 15
            for c in r.iter_content(32768):
                raw += c
                if len(raw) > 400_000 or b"</head>" in raw.lower() or time.time() > end:
                    break
            enc = re.search(rb'charset=["\']?([\w-]+)', raw[:4000])
            t = raw.decode(enc[1].decode() if enc else "utf-8", "ignore")
    except Exception as e:
        return u, None, type(e).__name__
    m = (re.search(r'<meta[^>]*(?:property|name)=["\']og:title["\'][^>]*content=(["\'])(.*?)\1', t, re.S | re.I)
         or re.search(r'<meta[^>]*content=(["\'])(.*?)\1[^>]*(?:property|name)=["\']og:title', t, re.S | re.I)
         or re.search(r"<title[^>]*()>(.*?)</title>", t, re.S | re.I))
    x = re.sub(r"\s+", " ", html.unescape(m[2])).strip() if m else ""
    return (u, None, "no title") if len(x) < 12 or BAD.search(x) else (u, x[:300], "ok")


def wanted(a):
    """Outlets of the compared groups whose URL reports deaths, or whose URL says too little to tell."""
    words = a["slug"].str.findall(r"[a-zğüşöçı]{3,}").str.len()
    return a[a["family"].isin(["Western", "Turkish", "Arab", "Israeli", "Iranian"]) & (a["slug"].map(is_death) | (words < 5) | (a["family"] == "Turkish"))  # Turkish URLs drop the accents, so rules miss them
             | (a["family"] == "other") & a["countries"].map(lambda c: "Sudan" in c) & a["slug"].map(is_death)]


def titles(minutes=30):
    f = P / "titles.parquet"
    have = pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=["url", "title", "status"])
    w = wanted(articles())
    w = w[~w["url"].isin(have["url"])]
    queues = [q[["url", "dom"]].values.tolist() for _, x in w.groupby("dom") for q in (x.iloc[::2], x.iloc[1::2]) if len(q)]
    queues.sort(key=len, reverse=True)
    print("to fetch", len(w), "already", len(have), flush=True)
    end, out = time.time() + minutes * 60, []

    def save():
        pd.concat([have, pd.DataFrame(out, columns=["url", "title", "status"])], ignore_index=True).to_parquet(f)
        print(len(out), f"ok {np.mean([o[2] == 'ok' for o in out]):.0%}", flush=True)

    def work(q):  # one site's half: requests go one after another
        for j in q:
            if time.time() > end:
                return
            x = title(j)
            with _lock:
                out.append(x)
                if len(out) % 500 == 0:
                    save()

    with ThreadPoolExecutor(48) as ex:
        list(ex.map(work, queues))
    save()


WORDS = {**{w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)},
         **{w: i for i, w in enumerate("bir iki üç dört beş altı yedi sekiz dokuz on".split(), 1)}, "dozens": 24, "dozen": 12,
         "شهيدان": 2, "شهيدين": 2, "قتيلان": 2, "قتيلين": 2, "ثلاثة": 3, "أربعة": 4, "خمسة": 5, "ستة": 6, "سبعة": 7, "ثمانية": 8, "تسعة": 9, "عشرة": 10}
UNIT = (r"(?:\s*(?:year|yaş|-year|%|percent|million|billion|bin\b|milyon|km|days?|hours?|weeks?|months?|gün|saat|ay\b|yıl|عام|يوم|ساعة|سنة|ألف|مليون|"
        r"injured|wounded|yaralı|جريح|إصابة|مصاب))")


def numbers(t):
    """Counts in a title that may be deaths; ages, dates, wounded and large units are skipped."""
    t = low(t).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")).replace(",", "")
    n = {int(x) for x in re.findall(r"(?<![\d.:/-])(\d{1,4})(?![\d.:/]|" + UNIT + ")", t)}
    n |= {v for w, v in WORDS.items() if re.search(rf"(?<!\w){w}(?!\w)(?!{UNIT})", t)}
    return {x for x in n if x and not 2015 <= x <= 2030}


OFF = (r"\b(?:in|inside|hits?|on) russia\b|russia(?:'s)? (?:belgorod|kursk|bryansk|rostov)|belgorod|crimea|moscow (?:region|oblast)|rusya'?da\b"  # Ukraine's attacks in Russia
       r"|death toll (?:since|in gaza (?:rises|climbs|passes|tops|hits|nears))|since october 7|\d{2}[ ,.]?\d{3}|\d+ bin\b|ألف|حصيلة"  # running totals of the whole war
       r"|israeli (?:soldiers?|troops|settlers?|civilians?|hostages?|man|woman|teen\w*|officers?|reservists?) (?:\w+ ){0,3}(?:killed|dead|dies|died|shot)"
       r"|(?:kills?|killed|killing) (?:\w+ ){0,3}israeli (?:soldiers?|troops|settlers?|civilians?)|israil askeri öl|(?:idf|israeli) (?:soldiers?|troops) (?:killed|dead|die)"
       r"|petersburg|leningrad|libya|ukrain\w* (?:drones?|strikes?|attacks?|missiles?) (?:\w+ )?(?:kill|on|hit)|russian (?:soldiers?|troops|military) (?:\w+ )?(?:killed|deaths|losses)|ukrayna'?n[ıi]n .*saldır"
       r"|convict|vermont|sentenced|court\b(?!house)|trial|heavy rain|\brains?\b|flood|storm|winter|freez|hypothermia|cold\b|collapses? on|embankment|malnutrition|starv|hunger|famine|disease|cholera|poll\b|funeral|anniversary"
       r"|son 24 saat|24 ساعة|past (?:24|48) hours")


def off_target(t):
    """Not one event inside the three territories with the expected victims; article ids in URLs do not count."""
    if re.search(r"leban|hezbollah|لبنان|lübnan|syria|yemen|two soldiers killed", low(t)) and not re.search(r"gaza|west bank|غزة|gazze|sudan", low(t)):
        return True
    return bool(re.search(OFF, re.sub(r"\b\d{5,}\b", " ", low(t))))


def reported(r):
    """Sudan, civilians killed in army-RSF fighting: the one side that UCDP's own source headlines name as the killer."""
    if r["country"] != "Sudan" or r["evidence"] != "civilians in two-sided fighting":
        return None
    said = {p for h in str(r["source_headline"]).split(";") for p in ("RSF", "SAF") if frame(h, p) == "actor"}
    return said.pop() if len(said) == 1 else None


def place_name(s):
    """UCDP place without words such as "town". "Gaza town" stays "gaza city": the word "Gaza" alone usually means the whole Strip."""
    x = s.str.lower().str.replace(r"\b(?:town|city|village|state|raion|oblast|locality|refugee camp|direction|province|governorate|the|al-)\b|al-", " ", regex=True).str.strip()
    return x.replace("gaza", "gaza city")


def events():
    e = pd.read_parquet(P / "cand_full.parquet")
    e = e[e["country"].isin(set(FIPS.values())) & (e["d"] >= "2026-08-29") & (e["d"] <= "2026-11-30") & (e["best"] > 0) & (e["where_prec"] <= 4)]
    e = e[(e["e"] - e["d"]).dt.days <= 2].reset_index(drop=True)
    who = [perpetrator(r) for r in e.to_dict("records")]
    e["party"], e["evidence"] = [w[0] for w in who], [w[1] for w in who]
    rep = [reported(r) for r in e.to_dict("records")]
    e["evidence"] = ["reported" if x else y for x, y in zip(rep, e["evidence"])]
    e["party"] = [x or (y if isinstance(y, str) else None) for x, y in zip(rep, e["party"])]
    # Ukraine: soldiers' death lists are not news events, so only events with civilian or unidentified dead stay
    e = e[(e["country"] != "Ukraine") | (e["deaths_civilians"] + e["deaths_unknown"] > 0)].reset_index(drop=True)
    # UCDP's low-high range can be very wide (1-10 dead), so a headline must also be within half and double the best estimate
    e["low"], e["high"] = np.maximum(e["low"], e["best"] / 2), np.minimum(e["high"].clip(lower=e["best"]), e["best"] * 2)
    e["place"] = place_name(e["where_coordinates"])
    return e


def km(lat, lon, la, lo):
    return 111.2 * np.hypot(la - lat, (lo - lon) * np.cos(np.radians(lat)))


def match(a=None, e=None, out_file="matched.parquet"):
    """Defaults: the three-month data. paper_long passes its own articles and events."""
    if a is None:
        a = articles().merge(pd.read_parquet(P / "titles.parquet"), on="url", how="left")
    a["text"] = a["title"].fillna(a["slug"])
    a["from_title"] = a["title"].notna()
    a = a[a["text"].map(is_death) & ~a["text"].map(off_target)].copy()
    a["day"] = pd.to_datetime(a["added"].str[:8])
    a["nums"] = a["text"].map(numbers)
    e, out, near_day = events() if e is None else e, [], {}
    for r in a.itertuples():
        k = (*r.countries, r.day)
        if k not in near_day:
            near_day[k] = e[e["country"].isin(r.countries) & (e["d"] <= r.day) & (e["d"] >= r.day - pd.Timedelta(days=3))]
        c = near_day[k]
        if c.empty:
            continue
        near = np.full(len(c), 999.0)
        for la, lo in r.pts:
            near = np.minimum(near, km(c["latitude"].values, c["longitude"].values, la, lo))
        t = low(r.text)
        named = np.array([len(p) > 3 and p in t for p in c["place"]])
        about = np.array([bool(re.search(ABOUT[x], t)) for x in c["country"]])
        near = np.where(about | named, near, 9999.0)
        near = np.where(named, 0.0, near)
        c = c.assign(km=near, lag=(r.day - c["d"]).dt.days)
        big = c[[any(n >= 10 and lo <= n <= hi for n in r.nums) for lo, hi in zip(c["low"], c["high"])]] if r.nums else c.iloc[:0]
        c, big = c[c["km"] <= 25], big[big["km"] < 9999]
        if c.empty and len(big) == 1:
            c = big  # no city in the headline, but only one event in the country fits this large toll
        if c.empty:
            continue
        hit = c[[any(lo <= n <= hi for n in r.nums) for lo, hi in zip(c["low"], c["high"])]] if r.nums else c.iloc[:0]
        level, pool = ("event", hit) if len(hit) else ("party", c)
        parties = set(pool["party"].fillna("?"))
        b = pool.sort_values(["lag", "km", "best"], ascending=[True, True, False]).iloc[0]
        out.append({"url": r.url, "dom": r.dom, "family": r.family, "feed": r.feed, "day": r.day, "text": r.text, "from_title": r.from_title,
                    "level": level, "n_events": len(pool), "event": b["id"], "event_day": b["d"], "country": b["country"], "place": b["where_coordinates"],
                    "km": round(b["km"], 1), "best": b["best"], "violence": b["type_of_violence"], "conflict": b["side_a"] + " | " + b["side_b"],
                    "civ_share": (b["deaths_civilians"] + b["deaths_unknown"]) / b["best"], "max_num": max(r.nums, default=0),
                    "party": parties.pop() if len(parties) == 1 else "?", "evidence": b["evidence"], "source_headline": b["source_headline"]})
    m = pd.DataFrame(out)
    m["party"] = m["party"].replace("?", None)
    m["frame"] = [frame(t, p) if isinstance(p, str) and p in ACTOR else None for t, p in zip(m["text"], m["party"])]
    m["weapon"] = m["text"].map(weapon)
    m.to_parquet(P / out_file)
    print("death headlines", len(a), "matched", len(m), m["level"].value_counts().to_dict())
    print(pd.crosstab([m["country"], m["level"]], m["family"]))
    print(pd.crosstab([m["country"], m["level"]], m["evidence"]))
    return m


if __name__ == "__main__":
    assert numbers("Russian strike kills 12, 14 injured in Kyiv") == {12}
    assert list(place_name(pd.Series(["Gaza town", "Rafah town", "Kyiv city"]))) == ["gaza city", "rafah", "kyiv"]
    assert numbers("8-year-old boy among five killed") == {5}
    assert numbers("6 شهداء و20 إصابة") == {6}
    assert off_target("Ukrainian drones kill 2 in Russia") and off_target("Gazze'de can kaybı 73 bin 658'e yükseldi")
    assert off_target("Israeli strike on Lebanon kills one") and not off_target("Israeli strikes kill 3 in Gaza, 2 in Lebanon")
    assert off_target("Vermont man convicted of attempted murder of three Palestinian students") and off_target("Two IDF soldiers killed in West Bank attack")
    assert not off_target("Israeli strike kills 4 in Gaza 143522372") and not off_target("Russian strikes kill 12 in Kyiv")
    assert family("aljazeera.net") == "Arab" and family("haberler.com") == "Turkish" and family("bbc.com") == "Western"
    {"titles": titles, "match": match}[sys.argv[1]]() if len(sys.argv) > 1 else print("ok")
