"""Paper: labelling sheets for two people, and the scores once both are filled in.

  python -m src.paper_labels make    -> docs/etiketleme_Tuna.xlsx, docs/etiketleme_Ufuk.xlsx (same rows, same order; not in the repository)
  python -m src.paper_labels score   agreement (Krippendorff's alpha) and accuracy of the rules -> reports/paper_labels.json
Rows: every Sudan-war headline we have; large Western outlets on killings by gun or knife and at hospitals, schools and aid queues; random samples of the rest.
The order is random, so a half-finished sheet is still a random sample. The sheets do not show what the rules decided.
Arabic headlines are left out: they need a coder who reads Arabic.
"""
import json
import sys

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from src.config import PROCESSED, ROOT

KEY = PROCESSED / "paper/label_key.csv"
WHO = ["Tuna", "Ufuk"]
KILLER = {"İsrail": "ISR", "RSF (adıyla)": "RSF", "Paramilitary (adı yok)": "RSF type", "Sudan ordusu / devleti": "SAF", "Filistinli grup": "PAL", "Rusya": "RUS", "Ukrayna": "UKR",
          "Adı yazan başka biri": "other", "Yalnızca türü yazıyor": "type", "Yazmıyor": "none"}
VICTIM = {"Filistinli": "Palestinians", "İsrailli": "Israelis", "Sudanlı": "Sudanese", "Ukraynalı": "Ukrainians", "Başka / belli değil": "other", "Belirli bir olay değil": "general"}
WORD = {"Yok": "no", "Var: yayının sözü": "own", "Var: alıntı veya iddia": "quoted"}
HOW = {"Silah / bıçak": "gun", "Bomba / füze / top / drone": "bomb", "İkisi birden / başka": "other", "Yazmıyor": "none"}
SAME = ["Evet", "Hayır", "Emin değilim"]
Q = {"A": KILLER, "B": VICTIM, "C": WORD, "D": HOW}
NAVY, YELLOW, GREY = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFF6D6"), PatternFill("solid", fgColor="E2EFDA")
GUIDE = [
    ("h", "Etiketleme kılavuzu"),
    ("", "Amaç: Başlıkları insan gözüyle sınıflandırmak. Makaledeki sayılar bu etiketlere dayanacak, bilgisayarın cevapları da bunlarla ölçülecek."),
    ("h", "Nasıl çalışacaksınız"),
    ("", "1. Önce \"0 Deneme\" sayfasındaki 20 başlığı birlikte etiketleyin ve kuralları konuşun. Bu sayfa hesaba katılmaz."),
    ("", "2. Sonra \"1 Başlıklar\" sayfasını herkes kendi dosyasında, tek başına doldurur. Bitene kadar cevaplarınızı birbirinize söylemeyin, GitHub'daki reports klasörüne bakmayın."),
    ("", "3. Yalnızca başlıkta yazana bakın. Olayı biliyor olsanız bile tahmin etmeyin, internette aramayın."),
    ("", "4. Kararsız kaldığınız satıra not yazın. Farklı cevapları sonunda birlikte konuşacaksınız; ilk cevaplarınızı değiştirmeyin."),
    ("", "5. Sıra rastgele. Hepsi yetişmezse ikiniz de baştan aynı numaraya kadar gelin, o kısım yine kullanılabilir."),
    ("h", "A. Başlığa göre kim öldürmüş?"),
    ("", "Öldüreni söyleyen her ifade sayılır: \"Israeli strike\" → İsrail. İsrailli yerleşimciler → İsrail. Hamas → Filistinli grup. Sudan'da asker, polis, güvenlik güçleri → Sudan ordusu / devleti."),
    ("", "RSF, Rapid Support Forces, HDK → RSF (adıyla). Yalnızca \"paramilitary\" yazıyorsa → Paramilitary (adı yok). M23, ISWAP, Boko Haram gibi adlar → Adı yazan başka biri."),
    ("", "\"Rebels\", \"militants\", \"gunman\" → Yalnızca türü yazıyor. Yalnızca silah varsa (\"Drone strike kills 36\") → Yazmıyor."),
    ("", "Taraf yalnızca konuşuyorsa sayılmaz: \"Israel says 4 killed\" → Yazmıyor. Ama \"Israel says it killed 4\" → İsrail. Suçlama sayılır: \"attack blamed on RSF\" → RSF (adıyla)."),
    ("", "Bağ zayıf olsa da taraf öldüren olarak anlaşılıyorsa seçin (\"killed amid Israeli gunfire\" → İsrail) ve nota \"zayıf\" yazın."),
    ("h", "B. Kim ölmüş?"),
    ("", "Ölenler hangi taraftan? Gazze'de veya Batı Şeria'da ölenler, başka bir şey yazmıyorsa Filistinli. Kınama, uyarı, toplam bilanço, anma, röportaj gibi belli bir ölüm olayını anlatmayan başlıklar → Belirli bir olay değil."),
    ("h", "C. Sert kelime var mı?"),
    ("", "Aranan kelimeler: massacre, murder, slaughter, butcher, execute, atrocity (Türkçede katliam, cinayet, vahşet, infaz). Tırnak içindeyse, \"says\", \"accused\" gibi bir ifadeyle başkasına bağlanıyorsa → Var: alıntı veya iddia. Değilse → Var: yayının sözü."),
    ("h", "D. Nasıl öldürülmüş?"),
    ("", "Yalnızca başlıkta yazana göre. \"Shot\", \"gunfire\", \"open fire\", \"stabbed\" → Silah / bıçak. \"Strike\", \"shelling\", \"drone\", \"bomb\" → Bomba / füze / top / drone. \"Attack\" veya \"massacre\" tek başına → Yazmıyor."),
    ("h", "Sayfa 2: Haber bu olayı mı anlatıyor?"),
    ("", "Solda haber, sağda UCDP'deki olay var. Yer, tarih ve ölü sayısı uyuşuyorsa Evet, açıkça başka bir olaysa Hayır, bilgi yetmiyorsa Emin değilim. Küçük sayı farkı, sonradan artan ölü sayısı veya bir iki günlük tarih farkı sorun değil."),
    ("h", "Not"),
    ("", "Başlıkların çoğu haberin internet adresinden alındı: küçük harfli, noktalamasız, başında \"news\" veya \"world\" gibi bölüm adları var, tırnaklar kaybolmuş olabilir. Bu normal."),
]


def sample(seed=26):
    R = ROOT / "reports"
    pick = lambda d, n: d if len(d) <= n else d.sample(n, random_state=seed)
    ag = pd.read_csv(R / "paper_agency_headlines.csv").rename(columns={"headline": "text", "id": "event", "date_start": "event_day"})
    b = pd.read_csv(R / "paper_headlines.csv").query("lang != 'ar'")
    lo = pd.read_csv(R / "paper_long_headlines.csv")
    co = pd.read_csv(R / "paper_compare_headlines.csv").rename(columns={"headline": "text", "id": "event", "date_start": "event_day", "killer": "party", "level": "named"})
    w = pd.read_csv(R / "paper_word_headlines.csv").rename(columns={"headline_from_url": "text"})
    w = w[w["victim"].isin(["Palestinians", "Israelis"])]
    close = w["gun"] | w["site"] | w["aid_fire"]
    named = lambda d: d.assign(named=d["frame"].map({"actor": "named"}).fillna("none"))
    s = pd.concat([
        named(ag[ag["context"] == "Sudan war"]).assign(data="agency", context="Sudan"), named(b[b["conflict_area"] == "Sudan"]).assign(data="matched", context="Sudan"),
        lo[lo["conflict"] == "Sudan war"].assign(data="long", context="Sudan"),
        w[close].assign(data="words", context="Western: gun, hospital, school, aid"), *[pick(w[~close & (w["victim"] == v)], 40).assign(data="words", context="Western: other") for v in ("Palestinians", "Israelis")],
        *[pick(lo[lo["conflict"] == c], 30).assign(data="long", context=c) for c in ("Palestine", "Ukraine")], *[pick(co[co["area"] == c], 20).assign(data="agency", context=c) for c in ("DR Congo", "Nigeria", "Sahel")]], ignore_index=True)
    s["text"] = s["text"].str.replace(r'"\s*/?>.*$', "", regex=True).str.replace(r"\s+", " ", regex=True).str.replace(r" html$", "", regex=True).str.strip()
    s = s[["data", "context", "event", "text", "day", "event_day", "place", "best", "party", "named", "victim", "gun", "bomb", "word_found_by_code"]]
    first = s.groupby(s["text"].str.lower())["victim"].transform("first")  # a headline in two sources keeps the word columns of either
    s = s.assign(victim=s["victim"].fillna(first)).drop_duplicates("text").sample(frac=1, random_state=seed).reset_index(drop=True)
    s.insert(0, "no", s.index + 1)
    t = lo[~lo["text"].str.replace(r"\s+", " ", regex=True).str.strip().isin(s["text"]) & lo["conflict"].isin(["Palestine", "Ukraine"])]
    t = pd.concat([pick(t, 10)["text"], pick(w[~w["text"].isin(s["text"])], 10)["text"]]).str.replace(r"\s+", " ", regex=True).str.replace(r" html$", "", regex=True).str.strip()
    return s, t.sample(frac=1, random_state=seed).tolist()


def table(ws, head, widths, rows, lists):
    line = Border(bottom=Side(style="thin", color="D0D0D0"))
    ws.append(head)
    for r in rows:
        ws.append(r)
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
        c = ws.cell(1, j); c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), NAVY, Alignment(wrap_text=True, vertical="center")
        for i in range(2, len(rows) + 2):
            c = ws.cell(i, j); c.alignment, c.border = Alignment(wrap_text=True, vertical="center"), line
            c.data_type = "s" if isinstance(c.value, str) else c.data_type  # a headline starting with "=" is text
            if j in lists:
                c.fill = YELLOW
    for j, opts in lists.items():
        L, rng = get_column_letter(j), f"{get_column_letter(j)}2:{get_column_letter(j)}{len(rows) + 1}"
        v = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, showErrorMessage=True, errorTitle="Listeden seçin", error="Lütfen listedeki seçeneklerden birini seçin.")
        ws.add_data_validation(v); v.add(rng)
        ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{L}2<>""'], fill=GREY))
    ws.freeze_panes = "A2"
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr.fitToPage = "landscape", 1, 0, True


def make():
    files = [ROOT / f"docs/etiketleme_{w}.xlsx" for w in WHO]
    if any(f.exists() for f in files):
        sys.exit("The sheets already exist and may hold labels; move them first.")
    s, trial = sample()
    s.to_csv(KEY, index=False, encoding="utf-8-sig")
    src = pd.read_parquet(PROCESSED / "paper/long_events.parquet").drop_duplicates("id").set_index("id")["source_headline"]
    m = s[(s["data"] != "words") & s["place"].notna() & (s["context"] == "Sudan")]
    m = m if len(m) <= 80 else m.sample(80, random_state=1).sort_values("no")
    head, wide = ["No", "Başlık", "A. Kim öldürmüş?", "B. Kim ölmüş?", "C. Sert kelime var mı?", "D. Nasıl öldürülmüş?", "Not"], [6, 80, 25, 22, 23, 25, 28]
    lists = {3: KILLER, 4: VICTIM, 5: WORD, 6: HOW}
    for f in files:
        wb = Workbook(); g = wb.active; g.title = "Kılavuz"; g.column_dimensions["A"].width = 120
        for k, t in GUIDE:
            g.append([t]); c = g.cell(g.max_row, 1); c.alignment = Alignment(wrap_text=True, vertical="top")
            c.font = Font(bold=True, size=13, color="1F3864") if k else Font(size=11)
            g.row_dimensions[g.max_row].height = 24 if k else 16 * (1 + len(t) // 95)
        g.append([f'="Kalan boş hücre: sayfa 1 " & COUNTBLANK(\'1 Başlıklar\'!C2:F{len(s) + 1}) & "; sayfa 2 " & COUNTBLANK(\'2 Olay eşleşmesi\'!H2:H{len(m) + 1})'])
        g.cell(g.max_row, 1).font = Font(bold=True, color="C00000")
        table(wb.create_sheet("0 Deneme"), head, wide, [[i, t] + [None] * 5 for i, t in enumerate(trial, 1)], lists)
        table(wb.create_sheet("1 Başlıklar"), head, wide, [[r.no, r.text] + [None] * 5 for r in s.itertuples()], lists)
        table(wb.create_sheet("2 Olay eşleşmesi"), ["No", "Başlık", "Haber tarihi", "UCDP olay tarihi", "UCDP yeri", "UCDP ölü sayısı", "UCDP'nin kaynak başlıkları", "Haber bu olayı mı anlatıyor?", "Not"],
              [6, 55, 12, 12, 20, 9, 60, 17, 25],
              [[r.no, r.text, r.day, str(r.event_day)[:10], r.place, r.best, str(src.get(r.event, ""))[:450], None, None] for r in m.itertuples()], {8: SAME})
        wb.save(f)
    print(len(s), s["context"].value_counts().to_dict(), "trial", len(trial), "event check", len(m))


def alpha(x, y):
    """Krippendorff's alpha, nominal, two coders, no missing values."""
    n = 2 * len(x)
    v = pd.Series([*x, *y]).value_counts()
    de = 1 - sum(c * (c - 1) for c in v) / (n * (n - 1))
    return None if de == 0 else round(1 - sum(a != b for a, b in zip(x, y)) / len(x) / de, 3)


def read(w):
    wb = load_workbook(ROOT / f"docs/etiketleme_{w}.xlsx", data_only=True)
    a = pd.DataFrame([(r[0], *r[2:6]) for r in wb["1 Başlıklar"].iter_rows(min_row=2, max_col=6, values_only=True)], columns=["no", *Q])
    for q, names in Q.items():
        a[q] = a[q].map(names)
    c = pd.DataFrame([(r[0], r[7]) for r in wb["2 Olay eşleşmesi"].iter_rows(min_row=2, max_col=8, values_only=True)], columns=["no", "E"])
    return a.merge(c, on="no", how="left").set_index("no").add_suffix("_" + w)


def score():
    k = pd.read_csv(KEY).set_index("no").join(read(WHO[0])).join(read(WHO[1]))
    out, diff, agreed = {}, [], {}
    for q in [*Q, "E"]:
        p, r = f"{q}_{WHO[0]}", f"{q}_{WHO[1]}"
        d = k.dropna(subset=[p, r])
        out[q] = {"both_filled": len(d), "agree": round(float((d[p] == d[r]).mean()), 3) if len(d) else None, "alpha": alpha(d[p], d[r]) if len(d) else None}
        diff += [{"no": i, "question": q, "text": t, WHO[0]: x, WHO[1]: y} for i, t, x, y in zip(d.index, d["text"], d[p], d[r]) if x != y]
        agreed[q] = d[d[p] == d[r]]  # the rules are checked only where the two people agree
    d = agreed["A"].dropna(subset=["party"])
    party = d["party"].where(d["party"].isin(list(KILLER.values())), "other")  # armed groups outside the list, such as M23
    people = {"strict": d["A_" + WHO[0]] == party, "paramilitary counts as RSF": d["A_" + WHO[0]].replace("RSF type", "RSF") == party}
    out["named_by_context"] = {l: {c: {"n": len(i), "people": round(float(x.loc[i].mean()), 3), "rules": round(float((d.loc[i, "named"] == "named").mean()), 3)} for c, i in d.groupby("context").groups.items()} for l, x in people.items()}
    d = agreed["C"].dropna(subset=["word_found_by_code"])
    out["strong_word"] = {"n": len(d), "rules_right": round(float(((d["C_" + WHO[0]] != "no") == d["word_found_by_code"].astype(str).eq("True")).mean()), 3) if len(d) else None}
    d = agreed["B"][agreed["B"]["data"] == "words"]
    out["victim"] = {"n": len(d), "rules_right": round(float((d["B_" + WHO[0]] == d["victim"]).mean()), 3) if len(d) else None}
    (ROOT / "reports/paper_labels.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    pd.DataFrame(diff).to_csv(PROCESSED / "paper/label_differences.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(out, indent=1, ensure_ascii=False)); print("differences to discuss:", len(diff))


if __name__ == "__main__":
    assert alpha("aabb", "aabb") == 1 and abs(alpha("aabb", "aaab") - 0.533) < 0.001
    if len(sys.argv) > 1:
        {"make": make, "score": score}[sys.argv[1]]()
