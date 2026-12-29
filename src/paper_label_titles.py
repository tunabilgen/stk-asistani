"""Paper: real page titles for the headlines in the labelling sheets, because words taken from a URL are hard to read.

One request per article, one after another within a site. A site is skipped when its robots.txt bars the page or says that automated use is not allowed; the BBC is never asked.
A title is kept only if it shares enough words with the URL, so error pages, home pages and rewritten live pages fall away.
Usage: python -m src.paper_label_titles -> data/processed/paper/label_titles.parquet (run paper_labels make afterwards)
"""
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests

from src.config import PROCESSED, USER_AGENT
from src.paper_match import BARRED, title

OUT = PROCESSED / "paper/label_titles.parquet"
BANNED = r"text and data|data[- ]?min|scrap(?:e|ing)\b|without (?:prior|express|written)|not permitted|prohibit"


def words(t):
    return {w for w in re.findall(r"[a-zçğıöşü]{4,}", str(t).lower()) if w not in {"news", "world", "article", "story", "html", "middle", "east", "international"}}


def same(t, slug):
    a, b = words(t), words(slug)
    return bool(a and b) and len(a & b) >= 2 and len(a & b) / min(len(a), len(b)) >= 0.5


def clean(t):
    """Drop the site name after the last separator."""
    return re.sub(r"\s+(?:[|\u2013\u2014-]|::)\s+[^|\u2013\u2014]{2,40}$", "", t).strip() if len(t) > 45 else t


def site(job):
    dom, urls, end = job
    out = []
    p = urlparse(urls[0])
    try:
        r = requests.get(f"{p.scheme}://{p.netloc}/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=(5, 8))
        rules = "\n".join(x for x in r.text.splitlines() if x.lstrip().startswith("#"))
        if r.status_code in (401, 403) or r.status_code >= 500 or re.search(BANNED, rules, re.I):
            return [(u, None, "site says no") for u in urls]
        rp = RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except requests.RequestException:
        return [(u, None, "no robots answer") for u in urls]
    for u in urls:
        if time.time() > end:
            break
        out.append(title((u, None)) if rp.can_fetch(USER_AGENT, u) else (u, None, "robots"))
    return out


if __name__ == "__main__":
    assert same("Israeli troops kill 7-month-old baby in West Bank", "news israeli troops kill 7 month old baby in west bank") and not same("Page not available", "israeli troops kill baby")
    assert clean("Gaza officials say 32 killed after troops fired at aid crowd | CBC News") == "Gaza officials say 32 killed after troops fired at aid crowd"
    from src.paper_labels import sample
    u = sample()[["url"]].dropna().drop_duplicates()
    have = pd.read_parquet(OUT) if OUT.exists() else pd.DataFrame(columns=["url", "title", "status"])
    u = u[~u["url"].isin(have["url"])]
    u["dom"] = u["url"].map(lambda x: (urlparse(x).hostname or "").removeprefix("www."))
    u = u[~u["dom"].str.contains(BARRED)]
    end = time.time() + int(sys.argv[1] if len(sys.argv) > 1 else 60)
    with ThreadPoolExecutor(24) as ex:
        got = [x for r in ex.map(site, sorted(((d, list(x["url"]), end) for d, x in u.groupby("dom")), key=lambda j: -len(j[1]))) for x in r]
    d = pd.concat([have, pd.DataFrame(got, columns=["url", "title", "status"])], ignore_index=True)
    d.to_parquet(OUT)
    print(len(u), "asked", len(got), "done", d["status"].value_counts().head(12).to_dict())
