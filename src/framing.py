"""Assignment 3 — how do headlines report deaths in conflicts? (framing; our core research question)

For every headline that reports deaths, one of three frames:
  actor     a party is named as the killer  ("Israeli strike kills 4", "killed by RSF", "Rusya ... öldürdü")
  no_actor  "killed" but nobody is named     ("4 Palestinians killed in Gaza", "strike kills 12")
  agentless no killing verb at all           ("12 dead", "dies", "death toll rises", "hayatını kaybetti")
Topics: Palestine, Ukraine, Sudan (the three large conflicts in our window). Outlet families by domain.

Corpora
  RSS   data/final/news_labelled.csv   2,026 full headlines (EN + TR), 30 Sep - 30 Oct 2026
  GDELT data/processed/gdelt_articles.parquet   URL slugs of 30 days (slugs usually repeat the headline)
Validation: reports/framing_validation.csv, 100 RSS headlines labelled one by one by Claude (blind to the rules) vs these rules.

Usage:  python -m src.framing   -> reports/framing.json, reports/figures/framing.png
"""
import json
import re

import numpy as np
import pandas as pd

from src.config import FIGURES, PROCESSED, ROOT

KILL = r"\b(?:kill(?:s|ed|ing)?|massacre[sd]?|slaughter(?:s|ed)?|murder(?:s|ed)?|shot dead|gunned down)\b|öldür|katlett|katliam"
DIE = r"\b(?:die[sd]?|dying|dead|deaths?|death toll|lives lost|lose (?:their )?lives|perish(?:ed)?)\b|öldü\b|ölü\b|hayatını kaybet|can verdi|şehit"
TOPIC = {
    "palestine": r"\b(?:gaza\w*|palestin\w*|west bank|rafah|khan younis|jenin|nablus)\b|gazze|filistin|batı şeria",
    "ukraine": r"\b(?:ukrain\w*|kyiv|kharkiv|odesa|dnipro\w*|zaporizh\w*|kherson)\b|ukrayna",
    "sudan": r"\b(?:sudan\w*|darfur|khartoum|el ?fasher|kordofan)\b",
}
ACTOR = {  # parties that could be named as the killer
    "palestine": r"\b(?:israel\w*|idf|settlers?|hamas|army|troops|forces|soldiers?)\b|israil|siyonist|yerleşimci",
    "ukraine": r"\b(?:russia\w*|moscow|putin|kremlin|ukrain\w* (?:strike|drone|attack|forces|army)|army|troops|forces)\b|rus\b|rusya",
    "sudan": r"\b(?:rsf|rapid support|paramilitar\w*|militia\w*|army|saf|forces|sudanese army)\b|hdk",
}
FAMILY = [  # first match wins; .tr / Turkish group, then lists, then country TLDs
    ("Israeli", r"jpost|haaretz|timesofisrael|ynetnews|i24news|israelnationalnews"),
    ("Arab / Middle East", r"aljazeera|middleeasteye|middleeastmonitor|arabnews|thenationalnews|newarab|aawsat|alarabiya|presstv|mondoweiss|palestinechronicle|wafa"),
    ("Turkish", r"\.tr$|dailysabah|trtworld|yenisafak|hurriyetdailynews|bianet|anadolu|cumhuriyet|birgun|sabah|hurriyet|trt"),
    ("Western", r"\.(?:co\.uk|uk|ie|ca|au|nz)$|nytimes|washingtonpost|cnn|apnews|reuters|foxnews|nbcnews|cbsnews|abcnews|npr\.org|latimes|"
                r"usatoday|nypost|dailymail|politico|time\.com|bloomberg|wsj|theguardian|bbc|independent|telegraph|euronews|dw\.com|france24|"
                r"newsweek|thehill|axios|yahoo|aol\.com|msn\.com|huffpost|businessinsider|cnbc|voanews|rferl"),
]
FAMILIES = ["Western", "Turkish", "Arab / Middle East", "Israeli", "other"]


RSS_FAMILY = {"BBC World": "Western", "New York Times": "Western", "The Guardian": "Western",
              "Anadolu Agency": "Turkish", "Daily Sabah": "Turkish", "Yeni Şafak": "Turkish",
              "Al Jazeera": "Arab / Middle East", "Middle East Eye": "Arab / Middle East",
              "Middle East Monitor": "Arab / Middle East", "The New Arab": "Arab / Middle East",
              "MSF": "NGO", "Amnesty International": "NGO"}


def family(domain, group=None):
    if group in ("western", "turkish"):
        return group.title()
    for name, pat in FAMILY:
        if re.search(pat, domain or ""):
            return name
    return "other"


def low(text):
    return text.replace("İ", "i").lower()  # Python lowercases "İ" to "i" + a combining dot, which breaks "israil"


def frame(text, topic):
    t = low(text)
    killed, died = bool(re.search(KILL, t)), bool(re.search(DIE, t))
    if not (killed or died):
        return None
    if not killed:
        return "agentless"
    return "actor" if re.search(ACTOR[topic], t) else "no_actor"


def topic_of(text, isos=()):
    t = low(text)
    for k, pat in TOPIC.items():
        if re.search(pat, t):
            return k
    return {"PSE": "palestine", "UKR": "ukraine", "SDN": "sudan"}.get(next((i for i in isos if i in ("PSE", "UKR", "SDN")), None))


def slug(url):
    return re.sub(r"[^a-z0-9ğüşöçı]+", " ", url.lower().split("?")[0])


def code(df, text_col):
    df = df.copy()
    df["topic"] = [topic_of(t, i) for t, i in zip(df[text_col], df["isos"])]
    df = df[df["topic"].notna()]
    df["frame"] = [frame(t, k) for t, k in zip(df[text_col], df["topic"])]
    return df[df["frame"].notna()]


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def table(df):
    rows = []
    for (fam, top), x in df.groupby(["family", "topic"]):
        n = len(x); r = {"family": fam, "topic": top, "n": n}
        for f in ["actor", "no_actor", "agentless"]:
            k = int((x["frame"] == f).sum()); r[f] = round(k / n, 3); r[f + "_ci"] = wilson(k, n)
        rows.append(r)
    return rows


def load():
    rss = pd.read_csv(ROOT / "data/final/news_labelled.csv")
    rss["isos"] = rss["iso3s"].fillna("").str.split(";")
    rss["family"] = [g.title() if g in ("western", "turkish") else RSS_FAMILY.get(s, "other") for g, s in zip(rss["group"], rss["source"])]
    art = pd.read_parquet(PROCESSED / "gdelt_articles.parquet")
    art = art[art["date"] >= art["date"].max() - pd.Timedelta(days=30)]
    g = art.groupby("url").agg(domain=("domain", "first"), group=("group", "first"), isos=("iso3", list)).reset_index()
    g["text"] = g["url"].map(slug)
    g["family"] = [family(d, gr) for d, gr in zip(g["domain"], g["group"])]
    return rss, g


def validate():
    """Agreement of the rules with the hand labels in reports/framing_validation.csv (column 'hand')."""
    p = ROOT / "reports/framing_validation.csv"
    if not p.exists():
        return None
    v = pd.read_csv(p).fillna({"hand": "none"})
    v["rule"] = [frame(t, k) or "none" for t, k in zip(v["title"], v["topic"])]
    ok = (v["rule"] == v["hand"]).mean()
    cm = pd.crosstab(v["hand"], v["rule"]).to_dict()
    return {"n": len(v), "agreement": round(float(ok), 3), "confusion_hand_x_rule": cm,
            "disagreements": v.loc[v["rule"] != v["hand"], ["title", "hand", "rule"]].to_dict("records")}


def main():
    rss, g = load()
    r, s = code(rss, "title"), code(g, "text")
    # Do slugs give the same frame as the full headline? (RSS items have both.)
    rr = r.copy(); rr["slug_frame"] = [frame(slug(u), k) for u, k in zip(rr["url"], rr["topic"])]
    slug_ok = float((rr["slug_frame"] == rr["frame"]).mean())
    pooled = pd.concat([r[["family", "topic", "frame"]], s[["family", "topic", "frame"]]])
    res = {
        "rules": {"kill": KILL, "die": DIE, "actor": ACTOR, "topic": TOPIC},
        "n_death_headlines": {"rss": len(r), "gdelt_slugs": len(s)},
        "slug_vs_title_agreement_rss": round(slug_ok, 3),
        "by_topic_all_outlets": table(pooled.assign(family="all")),
        "by_family_and_topic": table(pooled),
        "rss_only": table(r),
        "validation": validate(),
        "examples": {k: r[r["topic"] == k][["source", "title", "frame"]].head(12).to_dict("records") for k in TOPIC},
    }
    (ROOT / "reports/framing.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    plot(res)
    for row in res["by_topic_all_outlets"] + res["by_family_and_topic"]:
        print(f"{row['family']:20s} {row['topic']:10s} n={row['n']:4d} actor {row['actor']:.2f} no_actor {row['no_actor']:.2f} agentless {row['agentless']:.2f}")
    print("slug vs title", res["slug_vs_title_agreement_rss"], "validation", (res["validation"] or {}).get("agreement"))


def plot(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [x for x in res["by_topic_all_outlets"]] + sorted([x for x in res["by_family_and_topic"] if x["n"] >= 25 and x["family"] != "other"], key=lambda x: x["topic"])
    labels = [f"{x['topic'].title()} — {'all outlets' if x['family'] == 'all' else x['family']} (n={x['n']})" for x in rows]
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(rows) + 1.3))
    y = np.arange(len(rows))[::-1]; left = np.zeros(len(rows))
    for f, col, lab in [("actor", "#b23a2e", "killer named"), ("no_actor", "#e3a08f", "'killed', nobody named"), ("agentless", "#9a9a9a", "'died / dead', no killing verb")]:
        v = np.array([x[f] for x in rows]); ax.barh(y, v, left=left, color=col, label=lab)
        for yy, l, vv in zip(y, left, v):
            if vv >= 0.08:
                ax.text(l + vv / 2, yy, f"{100 * vv:.0f}%", ha="center", va="center", fontsize=8, color="white")
        left += v
    ax.set_yticks(y, labels, fontsize=8.5); ax.set_xlim(0, 1); ax.set_xlabel("share of death headlines")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12 - 0.3 / len(rows)), ncol=3, frameon=False, fontsize=8.5)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(FIGURES / "framing.png", dpi=160)


if __name__ == "__main__":
    main()
