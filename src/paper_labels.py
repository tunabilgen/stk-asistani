"""Paper: labelling sheets for two people, and the scores once both are filled in.

  python -m src.paper_labels make    -> docs/etiketleme_Tuna.xlsx, docs/etiketleme_Ufuk.xlsx (same rows, same order)
  python -m src.paper_labels score   agreement (Krippendorff's alpha) and accuracy of the rules -> reports/paper_labels.json
The sheets do not show what the rules decided. Arabic headlines are left out: they need a coder who reads Arabic.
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
PARTY = {"İsrail": "ISR", "Rusya": "RUS", "Ukrayna": "UKR", "RSF (HDK)": "RSF", "Sudan ordusu / devleti": "SAF", "Filistinli grup": "PAL", "Başka biri": "other", "Yazmıyor": "none"}
KIND = ["Belirli olay", "Genel / tepki"]
SAME = ["Evet", "Hayır", "Emin değilim"]
NAVY, YELLOW, GREY = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFF6D6"), PatternFill("solid", fgColor="E2EFDA")
GUIDE = [
    ("h", "Etiketleme kılavuzu"),
    ("", "Amaç: Bilgisayarın kurallarla verdiği cevaplar doğru mu? Bunu iki kişinin birbirinden bağımsız etiketleriyle ölçeceğiz."),
    ("h", "Kurallar"),
    ("", "1. Herkes kendi dosyasını doldurur. Bitirene kadar cevaplarınızı birbirinize söylemeyin ve bilgisayarın sonuçlarına bakmayın."),
    ("", "2. Yalnızca başlıkta yazana bakın. Olayı biliyor olsanız bile tahmin etmeyin, internette aramayın."),
    ("", "3. Önce \"1 Başlıklar\" sayfasını bitirin, sonra \"2 Olay eşleşmesi\" sayfasına geçin. Sarı hücreleri listeden seçerek doldurun."),
    ("", "4. Kararsız kaldığınız satıra not yazın. Bitince farklı cevap verdiğiniz satırları birlikte konuşacaksınız; ilk cevaplarınızı değiştirmeyin."),
    ("h", "Sayfa 1, soru A: Başlığa göre kim öldürmüş?"),
    ("", "Öldüreni söyleyen her ifade sayılır: \"Israeli strike\" → İsrail. \"Paramilitary attack\" (Sudan) → RSF (HDK). Sudan'da asker, polis, güvenlik güçleri → Sudan ordusu / devleti. İsrailli yerleşimciler → İsrail. Hamas veya Filistinli saldırgan → Filistinli grup."),
    ("", "Yalnızca silah yazıyorsa fail yazmıyor demektir: \"Drone strike kills 36\" → Yazmıyor."),
    ("", "Taraf yalnızca konuşuyorsa sayılmaz: \"Israel says 4 killed\" → Yazmıyor. Ama \"Israel says it killed 4\" → İsrail."),
    ("", "Taraf ölen kişiyse sayılmaz: \"RSF commander killed in airstrike\" → Yazmıyor."),
    ("", "Suçlama da sayılır: \"attack blamed on RSF\" → RSF (HDK). Kimliği belirsiz \"gunman\" → Başka biri."),
    ("", "Başlıkta iki ayrı olay varsa, ölüm sayısı ilk verilen olaya göre seçin ve not yazın."),
    ("h", "Sayfa 1, soru B: Başlık ne anlatıyor?"),
    ("", "Belirli olay: belli bir saldırı ya da belli ölümler. Örnek: \"Attack on village kills 20\"."),
    ("", "Genel / tepki: kınama, uyarı, savaşın toplam bilançosu, röportaj. Örnek: \"Minister calls for end to killings\"."),
    ("h", "Sayfa 2, soru C: Haber bu olayı mı anlatıyor?"),
    ("", "Solda haberin başlığı ve tarihi, sağda UCDP'deki olay var. Yer, tarih ve ölü sayısı uyuşuyorsa Evet. Açıkça başka bir olaysa Hayır. Bilgi yetmiyorsa Emin değilim. Küçük sayı farkı, sonradan artan ölü sayısı ya da bir iki günlük tarih farkı sorun değil."),
    ("h", "Not"),
    ("", "Bazı başlıklar haberin internet adresinden alındı; küçük harfli ve noktalama işaretsiz görünürler. Bu normal."),
]


def sample(seed=26):
    a = pd.read_csv(ROOT / "reports/paper_agency_headlines.csv").assign(data="A")
    a = a[a["context"] != "other"].rename(columns={"headline": "text", "id": "event"})
    b = pd.read_csv(ROOT / "reports/paper_headlines.csv").assign(data="B")
    b = b[b["lang"] != "ar"]
    pick = lambda d, n: d if len(d) <= n else d.sample(n, random_state=seed)
    s = pd.concat([pick(a[a["context"] == c], n) for c, n in (("Sudan war", 99), ("Palestine", 45), ("Sudan before the war (protests)", 20))]
                  + [pick(b[b["conflict_area"] == c].assign(context=c + " B"), n) for c, n in (("Sudan", 99), ("Palestine", 30), ("Ukraine", 30))])
    s = s[["data", "context", "event", "text", "from_title", "day", "event_day", "place", "best", "source_headline", "party", "frame"]].sample(frac=1, random_state=seed).reset_index(drop=True)
    s["text"] = s["text"].str.replace(r'"\s*/?>.*$|\s+', lambda m: "" if m[0][0] == '"' else " ", regex=True).str.strip()
    s.insert(0, "no", s.index + 1)
    return s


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
    s = sample()
    s.to_csv(KEY, index=False, encoding="utf-8-sig")
    b = s[s["data"] == "B"]
    for f in files:
        wb = Workbook(); g = wb.active; g.title = "Kılavuz"; g.column_dimensions["A"].width = 120
        for k, t in GUIDE:
            g.append([t]); c = g.cell(g.max_row, 1); c.alignment = Alignment(wrap_text=True, vertical="top")
            c.font = Font(bold=True, size=13, color="1F3864") if k else Font(size=11)
            g.row_dimensions[g.max_row].height = 24 if k else 16 * (1 + len(t) // 95)
        g.append([f'="Kalan: sayfa 1, soru A " & COUNTBLANK(\'1 Başlıklar\'!C2:C{len(s) + 1}) & ", soru B " & COUNTBLANK(\'1 Başlıklar\'!D2:D{len(s) + 1}) & "; sayfa 2, soru C " & COUNTBLANK(\'2 Olay eşleşmesi\'!H2:H{len(b) + 1})'])
        g.cell(g.max_row, 1).font = Font(bold=True, color="C00000")
        table(wb.create_sheet("1 Başlıklar"), ["No", "Başlık", "A. Başlığa göre kim öldürmüş?", "B. Başlık ne anlatıyor?", "Not"], [6, 85, 26, 18, 30],
              [[r.no, r.text, None, None, None] for r in s.itertuples()], {3: PARTY, 4: KIND})
        table(wb.create_sheet("2 Olay eşleşmesi"), ["No", "Başlık", "Haber tarihi", "UCDP olay tarihi", "UCDP yeri", "UCDP ölü sayısı", "UCDP'nin kaynak başlıkları", "C. Haber bu olayı mı anlatıyor?", "Not"],
              [6, 55, 12, 12, 20, 9, 60, 17, 25],
              [[r.no, r.text, r.day, r.event_day, r.place, r.best, str(r.source_headline)[:450], None, None] for r in b.itertuples()], {8: SAME})
        wb.save(f)
    print(len(s), s["context"].value_counts().to_dict())


def alpha(x, y):
    """Krippendorff's alpha, nominal, two coders, no missing values."""
    n = 2 * len(x)
    v = pd.Series([*x, *y]).value_counts()
    de = 1 - sum(c * (c - 1) for c in v) / (n * (n - 1))
    return None if de == 0 else round(1 - sum(a != b for a, b in zip(x, y)) / len(x) / de, 3)


def read(w):
    f = ROOT / f"docs/etiketleme_{w}.xlsx"
    wb = load_workbook(f, data_only=True)
    a = pd.DataFrame(list(wb["1 Başlıklar"].iter_rows(min_row=2, max_col=4, values_only=True)), columns=["no", "text", "A", "B"]).drop(columns="text")
    c = pd.DataFrame([(r[0], r[7]) for r in wb["2 Olay eşleşmesi"].iter_rows(min_row=2, max_col=8, values_only=True)], columns=["no", "C"])
    return a.merge(c, on="no", how="left").set_index("no").add_suffix("_" + w)


def score():
    k = pd.read_csv(KEY).set_index("no").join(read(WHO[0])).join(read(WHO[1]))
    out, diff = {}, []
    for q in "ABC":
        x = k if q != "C" else k[k["data"] == "B"]
        p, r = f"{q}_{WHO[0]}", f"{q}_{WHO[1]}"
        d = x.dropna(subset=[p, r])
        out[q] = {"both_filled": len(d), "of": len(x), "agree": round(float((d[p] == d[r]).mean()), 3), "alpha": alpha(d[p], d[r])} if len(d) else {"both_filled": 0, "of": len(x)}
        diff += [{"no": i, "question": q, "text": t.text, WHO[0]: getattr(t, p), WHO[1]: getattr(t, r)} for i, t in zip(d.index, d.itertuples()) if getattr(t, p) != getattr(t, r)]
    d = k.dropna(subset=[f"A_{w}" for w in WHO])
    named = [d[f"A_{w}"].map(PARTY) == d["party"] for w in WHO]  # the headline names the party UCDP holds responsible
    both, rule = named[0] == named[1], d["frame"] == "actor"
    if len(d):
        out["named"] = {"alpha": alpha(named[0], named[1]), "rules_right_where_people_agree": round(float((rule == named[0])[both].mean()), 3),
                        "by_context": {c: {"n": len(i), "people": round(float(named[0].loc[i].mean()), 3), "rules": round(float(rule.loc[i].mean()), 3)} for c, i in d[both].groupby("context").groups.items()}}
    (ROOT / "reports/paper_labels.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    pd.DataFrame(diff).to_csv(PROCESSED / "paper/label_differences.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(out, indent=1, ensure_ascii=False)); print("differences to discuss:", len(diff))


if __name__ == "__main__":
    assert alpha("aabb", "aabb") == 1 and abs(alpha("aabb", "aaab") - 0.533) < 0.001
    {"make": make, "score": score}[sys.argv[1]]()
