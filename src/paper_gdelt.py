"""Paper analysis, step 1: violence news from GDELT with place and time, for matching to UCDP events.

Every 15-minute GDELT file (English feed + machine-translated feed, which carries Turkish and Arabic
outlets) from 1 Sep to 5 Dec 2026. Keeps only rows about violence (CAMEO root 18, 19, 20).
One parquet per day, so an interrupted run resumes.

Usage:  python -m src.paper_gdelt [first_day last_day]   -> data/processed/paper/gdelt/YYYYMMDD.parquet
"""
import io
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from src.config import PROCESSED, USER_AGENT

OUT = PROCESSED / "paper" / "gdelt"
BASE = "https://data.gdeltproject.org/gdeltv2/{}.{}.CSV.zip"
COLS = {1: "event_date", 6: "actor1", 16: "actor2", 26: "cameo", 28: "root", 31: "mentions", 51: "geo_type",
        52: "place", 53: "fips", 54: "adm1", 56: "lat", 57: "lon", 60: "url"}


def fetch(job):
    """Rows of one file; None if the file does not exist; raises after three failed tries."""
    stamp, feed = job
    for attempt in range(3):
        try:
            r = requests.get(BASE.format(stamp, feed), headers={"User-Agent": USER_AGENT}, timeout=40)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            d = pd.read_csv(z.open(z.namelist()[0]), sep="\t", header=None, usecols=list(COLS), dtype=str,
                            quoting=3, on_bad_lines="skip").rename(columns=COLS)
            return d[d["root"].isin(["18", "19", "20"])].assign(added=stamp, feed="en" if feed == "export" else "tr")
        except Exception:
            if attempt == 2:
                return "failed"
            time.sleep(2)


def day(d):
    p = OUT / f"{d:%Y%m%d}.parquet"
    if p.exists():
        return
    jobs = [(t.strftime("%Y%m%d%H%M%S"), f) for t in pd.date_range(d, periods=96, freq="15min")
            for f in ("export", "translation.export")]
    with ThreadPoolExecutor(10) as ex:
        parts = list(ex.map(fetch, jobs))
    good = [x for x in parts if isinstance(x, pd.DataFrame)]
    failed = sum(isinstance(x, str) for x in parts)
    if good:
        pd.concat(good, ignore_index=True).to_parquet(p)
    print(f"{d:%Y-%m-%d} files {len(good)}/192 failed {failed} rows {sum(map(len, good))}", flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a, b = sys.argv[1:3] if len(sys.argv) > 2 else ("2026-09-01", "2026-12-05")
    for d in pd.date_range(a, b):
        day(d)
