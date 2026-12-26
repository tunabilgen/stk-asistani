"""Paper analysis, step 1b: English violence news since the start of the Sudan war, from GDELT's daily files (one per day).

Same filter as paper_gdelt (CAMEO root 18, 19, 20) but only the English feed, for Sudan, Israel/Palestine, Ukraine, Myanmar and DR Congo.
One parquet per day, so an interrupted run resumes.
Usage:  python -m src.paper_gdelt_daily [first_day last_day]   -> data/processed/paper/gdelt_daily/YYYYMMDD.parquet
"""
import io
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from src.config import PROCESSED, USER_AGENT

OUT = PROCESSED / "paper" / "gdelt_daily"
COLS = {28: "root", 49: "geo_type", 50: "place", 51: "fips", 53: "lat", 54: "lon", 57: "url"}
FIPS = {"SU", "GZ", "WE", "IS", "UP", "BM", "CG"}


def day(d):
    p = OUT / f"{d:%Y%m%d}.parquet"
    if p.exists():
        return "have"
    for attempt in range(3):
        try:
            r = requests.get(f"https://data.gdeltproject.org/events/{d:%Y%m%d}.export.CSV.zip", headers={"User-Agent": USER_AGENT}, timeout=90)
            if r.status_code == 404:
                return f"missing {d:%Y-%m-%d}"
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            x = pd.read_csv(z.open(z.namelist()[0]), sep="\t", header=None, usecols=list(COLS), dtype=str, quoting=3, on_bad_lines="skip").rename(columns=COLS)
            x = x[x["root"].isin(["18", "19", "20"]) & x["fips"].isin(FIPS)].drop_duplicates()
            x.assign(added=f"{d:%Y%m%d}", feed="en").to_parquet(p)
            return "ok"
        except Exception as e:
            err = type(e).__name__
            time.sleep(3)
    return f"failed {d:%Y-%m-%d} {err}"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a, b = sys.argv[1:3] if len(sys.argv) > 2 else ("2023-04-15", "2026-12-05")
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(day, pd.date_range(a, b)))
    print(pd.Series([r.split()[0] for r in res]).value_counts().to_dict(), [r for r in res if " " in r])
