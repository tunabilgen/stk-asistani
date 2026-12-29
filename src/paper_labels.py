"""Paper: labelling sheets for two people, and the scores once both are filled in.

  python -m src.paper_labels make    -> docs/etiketleme_Tuna.xlsx, docs/etiketleme_Ufuk.xlsx (same rows, same order; not in the repository)
  python -m src.paper_labels score   agreement (Krippendorff's alpha) and accuracy of the rules -> reports/paper_labels.json
Rows: 200, drawn at random inside fixed groups (QUOTA) from the pool in sample(): about half on Sudan, then large Western outlets on Palestinians and Israelis, then other wars.
Full titles are preferred; URL words are used only where a group has too few, so outlets that refuse automated reading are rare. Shares must be weighted by group (column pool in the key).
The order is random, so a half-finished sheet is still a random sample. The sheets do not show what the rules decided.
Arabic headlines are left out: they need a coder who reads Arabic.
"""
import json
import re
import sys

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from src.config import PROCESSED, ROOT
from src.paper_code import ACTOR, names
from src.paper_compare import level

KEY = PROCESSED / "paper/label_key.csv"
WHO = ["Tuna", "Ufuk"]
KILLER = {"İsrail": "ISR", "İsrailli yerleşimci": "ISR settler", "RSF (adıyla)": "RSF", "Paramilitary (adı yok)": "RSF type", "Sudan ordusu / devleti": "SAF", "Filistinli grup": "PAL", "Rusya": "RUS", "Ukrayna": "UKR",
          "Adı yazan başka biri": "other", "Yalnızca türü yazıyor": "type", "Çatışma: kim öldürmüş belli değil": "clash", "Yazmıyor": "none"}
VICTIM = {"Filistinli": "Palestinians", "İsrailli": "Israelis", "Sudanlı": "Sudanese", "Ukraynalı": "Ukrainians", "Başka ülkeden": "other", "Belli değil": "unclear", "Belirli bir olay değil": "general"}
WORD = {"Yok": "no", "Var: yayının sözü": "own", "Var: alıntı veya iddia": "quoted"}
HOW = {"Silah / bıçak": "gun", "Bomba / füze / top / drone": "bomb", "İkisi birden / başka": "other", "Yazmıyor": "none"}
TONE = {"Yumuşatma": "softened", "Ölene etiket": "label on the dead", "Öldürene etiket": "label on the killer", "Birden fazla / başka": "several"}
SAME = ["Evet", "Hayır", "Emin değilim"]
Q = {"A": KILLER, "B": VICTIM, "C": WORD, "D": HOW, "E": TONE}
QUOTA = {("Sudan", None): 100, ("Western word", None): 20, ("Western: gun, hospital, school, aid", "Palestinians"): 20, ("Western: gun, hospital, school, aid", "Israelis"): 15, ("Western: other", "Palestinians"): 8,
         ("Western: other", "Israelis"): 7, ("Palestine", None): 8, ("Ukraine", None): 7, ("DR Congo", None): 5, ("Nigeria", None): 5, ("Sahel", None): 5}
NAVY, YELLOW, GREY = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFF6D6"), PatternFill("solid", fgColor="E2EFDA")
GUIDE = [
    ("h", "Etiketleme kılavuzu"),
    ("", "Amaç: 200 başlığı insan gözüyle sınıflandırmak. Bilgisayarın geri kalan başlıklarda ne kadar doğru çalıştığını bununla ölçeceğiz."),
    ("h", "Nasıl çalışacaksınız"),
    ("", "1. \"0 Örnekler\" sayfasını okuyun: birlikte yaptığınız deneme, yeni seçeneklerle."),
    ("", "2. \"1 Başlıklar\" sayfasını herkes kendi dosyasında, tek başına doldurur. Bitene kadar cevaplarınızı birbirinize söylemeyin, GitHub'daki reports klasörüne bakmayın."),
    ("", "3. A, B, C, D her satırda dolu olmalı. E yalnızca dikkat çeken bir şey varsa. Not yazmak zorunda değilsiniz."),
    ("", "4. Yalnızca başlıkta yazana bakın. Tahmin etmeyin, internette aramayın. Kuralları her taraf için aynı uygulayın."),
    ("", "Başlıkta iki ayrı olay varsa bütün soruları (A, B, C, D) ilk yazılan olaya göre cevaplayın, nota \"iki olay\" yazın. Örnek: \"Strike kills 5 in Gaza, 2 die in Tel Aviv\" → Gazze'deki olay."),
    ("", "5. Sıra rastgele. Ara verebilirsiniz."),
    ("h", "A. Başlığa göre kim öldürmüş?"),
    ("", "İsrail: \"Israeli strike\", \"Israeli troops\", \"IDF\", \"Zionist forces\". Yerleşimciler (settlers) için ayrı seçenek var."),
    ("", "RSF (adıyla): RSF, Rapid Support Forces. Yalnızca \"paramilitary\" yazıyorsa Paramilitary (adı yok). Sudan'da asker, polis, güvenlik güçleri: Sudan ordusu / devleti."),
    ("", "Adı yazan başka biri: IŞİD, Boko Haram, M23, Kongo ordusu gibi açık bir ad."),
    ("", "Yalnızca türü yazıyor: \"gunmen\", \"rebels\", \"insurgents\", \"Islamists\", \"jihadists\". Başında \"suspected\" olsa da böyle."),
    ("", "Çatışma: iki taraf dövüşmüş, ölenleri kimin öldürdüğü yazmıyor. \"Clash between army and al Shabaab kills 17\"."),
    ("", "Biri bir tarafın saldırısı veya baskını sırasında ölmüşse o taraf seçilir: \"Palestinian dies during Israeli raid\" → İsrail. İki taraf dövüşüyorsa Çatışma seçilir."),
    ("", "Yazmıyor: öldürene dair hiçbir şey yok. Yalnızca silah varsa da böyle: \"Drone strike kills 36\"."),
    ("", "Ülke veya taraf adı yalnızca yer, hedef ya da savaş adı olarak geçiyorsa fail sayılmaz: \"Hamas attack on Israel\", \"Israel-Hamas war\", \"near the Israeli border\" İsrail'i fail yapmaz."),
    ("", "Yalnızca konuşan taraf sayılmaz: \"Israel says 4 killed\" → Yazmıyor. \"Israel says it killed 4\" → İsrail. \"Attack blamed on RSF\" → RSF (adıyla)."),
    ("h", "B. Kim ölmüş?"),
    ("", "Uyruk yazmıyorsa olayın yerine göre seçin: Gazze ve Batı Şeria → Filistinli, İsrail → İsrailli, Sudan → Sudanlı, Ukrayna → Ukraynalı, Kongo, Nijerya, Mali gibi yerler → Başka ülkeden. Etnik köken aramayın."),
    ("", "Uyruk yazıyorsa o geçerli: Gazze'de ölen Avustralyalı yardım görevlisi → Başka ülkeden."),
    ("", "Aynı olayda iki taraftan da ölen varsa önce yazılanı seçin, nota \"iki taraf\" yazın: \"3 Palestinians, 2 Israelis killed\" → Filistinli."),
    ("", "Belli değil: ne uyruk ne yer anlaşılıyor. Belirli bir olay değil: kınama, toplam bilanço, anma, röportaj, siyasi tartışma."),
    ("h", "C. Sert kelime var mı?"),
    ("", "Yalnızca şunlar: massacre, murder, slaughter, butcher, execute, atrocity (Türkçede katliam, cinayet, vahşet, infaz). Tırnak içindeyse veya \"says\", \"accused\" ile başkasına bağlanıyorsa alıntı veya iddia; değilse yayının sözü."),
    ("h", "D. Nasıl öldürülmüş?"),
    ("", "\"Shot\", \"gunfire\", \"open fire\", \"stabbed\", \"gunmen\" → Silah / bıçak. \"Strike\", \"shelling\", \"drone\", \"bomb\" → Bomba / füze / top / drone. \"Attack\", \"raid\", \"clash\", \"troops kill\", \"massacre\" tek başına → Yazmıyor."),
    ("h", "E. Dikkat çeken dil (yoksa boş bırakın)"),
    ("", "Yumuşatma: öldürmeyi hafifleten sözcük. \"failures\", \"mistake\", \"accidentally\", \"tragic\", \"incident\", \"stampede\"."),
    ("", "Ölene etiket: öleni şüpheli veya suçlu gösteren sözcük. \"militants\", \"suspected militants\", \"terrorists\", \"fighters\"."),
    ("", "Öldürene etiket: din, ideoloji veya suç üzerinden adlandırma. \"Islamists\", \"jihadists\", \"Zionist\", \"terrorists\"."),
    ("", "Kime karşı kullanıldığına bakmadan işaretleyin. Doğru veya haksız olduğuna karar vermiyorsunuz, yalnızca sözcüğün orada olduğunu gösteriyorsunuz. \"Officials say\" gibi kaynak göstermeler sayılmaz, her taraf için kullanılıyor."),
    ("h", "Sayfa 2: Haber bu olayı mı anlatıyor?"),
    ("", "Solda haber, sağda UCDP'deki olay var. Yer, tarih ve ölü sayısı uyuşuyorsa Evet, açıkça başka bir olaysa Hayır, bilgi yetmiyorsa Emin değilim. Küçük sayı farkı, sonradan artan ölü sayısı veya bir iki günlük tarih farkı sorun değil."),
]
I, N, P2, O, Y, T, BB = "İsrail", "Yazmıyor", "Filistinli", "Başka ülkeden", "Yok", "Yalnızca türü yazıyor", "Bomba / füze / top / drone"
EXAMPLES = [  # the practice round, done together by the two coders; the last column says what the clearer rules changed
    ("Three killed in Odesa following Russian missile strike", "Rusya", "Ukraynalı", Y, BB, "", "Uyruk yoksa yere bakıyoruz: Ukraynalı"),
    ("Australian aid worker Zomi Frankcom, seven killed in Gaza airstrike, died as result of Israeli failures", I, O, Y, BB, "Yumuşatma", "\"Failures\" için artık seçenek var"),
    ("Congo army battles convicted war criminal's militia, civilian deaths reported", "Çatışma: kim öldürmüş belli değil", O, Y, N, "", "Yeni seçenek: Çatışma"),
    ("Palestinian man killed in West Bank in Israeli settler raid", "İsrailli yerleşimci", P2, Y, N, "", "Yeni seçenek: İsrailli yerleşimci"),
    ("30 killed in two days of attacks in DR Congo: Red Cross", N, O, Y, N, "", "Etnik köken aranmıyor, yer yetiyor"),
    ("Zionist Military Actions Result in 13 Palestinian Fatalities in Gaza Since Early Morning", I, P2, Y, N, "Öldürene etiket", "\"Zionist military\" İsrail ordusu demek"),
    ("Suspected Islamists kill at least 38 in attack on eastern Congo villages", T, O, Y, N, "Öldürene etiket", "Notunuzdaki eleştiri artık E'de"),
    ("Gunmen kill 10, kidnap 40 in northwest Nigeria: security report", T, O, Y, "Silah / bıçak", "", "\"Gunmen\" silahı da söylüyor"),
    ("Bomb kills two peacekeepers in Mali: UN", N, "Belli değil", Y, BB, "", "Barış gücünün uyruğu yazmıyor"),
    ("Suspected insurgents kill 14 in northeast Nigeria, residents say", T, O, Y, N, "", "\"Insurgents\" ad değil, tür"),
    ("Death toll in Burkina jihadist massacre rises to 86", T, O, "Var: yayının sözü", N, "Öldürene etiket", ""),
    ("Islamic State group claims DR Congo attack that killed 9", "Adı yazan başka biri", O, Y, N, "", ""),
    ("Israel corrects Trump after he wrongly claims that more hostages have died in Gaza", N, "Belirli bir olay değil", Y, N, "", ""),
    ("Clash between Somalia army and al Shabaab kills 17, witness says", "Çatışma: kim öldürmüş belli değil", O, Y, N, "", "Yeni seçenek: Çatışma"),
    ("32 Palestinians killed trying to reach food distribution hubs, Gaza authorities say", N, P2, Y, N, "", "Failin yazılmadığını A zaten yakalıyor"),
    ("Israel troops kill 3 militants in West Bank raid: army", I, P2, Y, N, "Ölene etiket", "\"Militants\" için artık seçenek var"),
    ("Israeli troops kill three suspected Palestinian militants", I, P2, Y, N, "Ölene etiket", "\"Militants\" için artık seçenek var"),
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
    s = s[["data", "context", "event", "url", "text", "day", "event_day", "place", "best", "party", "named", "victim", "gun", "bomb", "word_found_by_code"]]
    first = s.groupby(s["text"].str.lower())["victim"].transform("first")  # a headline in two sources keeps the word columns of either
    s = s.assign(victim=s["victim"].fillna(first)).drop_duplicates("text").sample(frac=1, random_state=seed).reset_index(drop=True)
    s.insert(0, "no", s.index + 1)
    return s


def draw(seed=26):
    """200 rows from the pool, a fixed number per group; `pool` is the size of the group a row stands for."""
    s = sample()
    s["shown"] = shown(s)
    same = s["shown"].str.lower().str.replace(r"\W+", " ", regex=True).str.strip()
    s = s[~same.duplicated()].copy()
    s["group"] = s["context"].where(~((s["data"] == "words") & (s["word_found_by_code"].astype(str) == "True")), "Western word")
    out = []
    for (g, v), n in QUOTA.items():
        x = s[(s["group"] == g) & ((s["victim"] == v) if v else True)]
        full = x[~x["shown"].str.endswith("[adresten]")]
        take = full.sample(min(n, len(full)), random_state=seed)
        if len(take) < n:  # strong words come mostly from outlets that refuse automated reading: fill up with URL words
            rest = x.drop(full.index)
            take = pd.concat([take, rest.sample(min(n - len(take), len(rest)), random_state=seed)])
        out.append(take.assign(stratum=g + (f" / {v}" if v else ""), pool=len(x)))
    d = pd.concat(out).drop(columns="no").sample(frac=1, random_state=seed).reset_index(drop=True)
    d.insert(0, "no", d.index + 1)
    return d


SECTION = set("news world article story articles international en us uk www amp index view html middleeast mideast nation politics opinion breaking latest intl latin general headlines page post posts".split())
NAME = ("israel israeli israelis gaza gazan gazans palestinian palestinians palestine hamas hezbollah rafah jenin nablus jerusalem idf un us uk eu who rsf msf unrwa icc sudan sudanese sudans darfur khartoum omdurman "
        "kordofan fasher abyei russia russian russias ukraine ukrainian ukraines kyiv kharkiv odesa zaporizhzhia putin zelensky egypt egyptian egyptians jordan britain british american americans canadian "
        "october nova bibas al netanyahu trump biden reuters ap afp africa european").split()


def readable(t):
    """A headline from a URL: section names, dates and codes off, names with a capital."""
    x = re.sub(r"\b(?:middle east|israel hamas war article|world nation story)\b", lambda m: "world" if m.start() < 12 else m[0], t).split()
    while len(x) > 5 and (x[0] in SECTION or re.fullmatch(r"[a-z]?\d{4,}", x[0]) or (x[0] in "jan feb mar apr may jun jul aug sep oct nov dec".split() and x[1].isdigit())):
        x = x[2:] if x[0] not in SECTION and x[1].isdigit() else x[1:]
    while len(x) > 5 and (x[-1] in {"html", "a", "i", "1", "2", "cms", "articleshow", "story", "intl", "ece", "php", "aspx", "amp"} or re.fullmatch(r"(?=.*\d)(?=.*[a-z])[a-z0-9]{5,}", x[-1])):
        x = x[:-1]
    y = [w.upper() if w in ("idf", "un", "eu", "uk", "rsf", "msf", "unrwa", "icc", "ap", "afp") else w.capitalize() if w in NAME else w for w in x]
    z = (y[0][:1].upper() + y[0][1:] + " " + " ".join(y[1:])).strip()
    return re.sub(r"\bwest bank\b", "West Bank", re.sub(r"\b([Aa]l) (jazeera|shifa|ahli)\b", lambda m: "Al " + m[2].capitalize(), z))


def shown(d):
    """What the coders see: the real page title where we have it, otherwise the words of the URL made readable and marked."""
    from src.paper_label_titles import clean, same
    f = PROCESSED / "paper/label_titles.parquet"
    real = pd.read_parquet(f).dropna(subset=["title"]).set_index("url")["title"].to_dict() if f.exists() else {}
    out = []
    for u, t in zip(d["url"], d["text"]):
        x = real.get(u)
        from_url = isinstance(u, str) and t == t.lower()
        out.append(clean(x) if x and same(x, t) else readable(t) + "  [adresten]" if from_url else t)
    return out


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
    s = draw()
    s.to_csv(KEY, index=False, encoding="utf-8-sig")
    src = pd.read_parquet(PROCESSED / "paper/long_events.parquet").drop_duplicates("id").set_index("id")["source_headline"]
    m = s[(s["data"] != "words") & s["place"].notna() & (s["context"] == "Sudan")]
    m = m if len(m) <= 30 else m.sample(30, random_state=1).sort_values("no")
    head, wide = ["No", "Başlık", "A. Kim öldürmüş?", "B. Kim ölmüş?", "C. Sert kelime var mı?", "D. Nasıl öldürülmüş?", "E. Dikkat çeken dil (varsa)", "Not (isteğe bağlı)"], [6, 75, 27, 20, 22, 25, 21, 25]
    lists = {3: KILLER, 4: VICTIM, 5: WORD, 6: HOW, 7: TONE}
    for f in files:
        wb = Workbook(); g = wb.active; g.title = "Kılavuz"; g.column_dimensions["A"].width = 120
        for k, t in GUIDE:
            g.append([t]); c = g.cell(g.max_row, 1); c.alignment = Alignment(wrap_text=True, vertical="top")
            c.font = Font(bold=True, size=13, color="1F3864") if k else Font(size=11)
            g.row_dimensions[g.max_row].height = 24 if k else 16 * (1 + len(t) // 95)
        g.append([f'="Kalan boş hücre: sayfa 1 " & COUNTBLANK(\'1 Başlıklar\'!C2:F{len(s) + 1}) & "; sayfa 2 " & COUNTBLANK(\'2 Olay eşleşmesi\'!H2:H{len(m) + 1})'])
        g.cell(g.max_row, 1).font = Font(bold=True, color="C00000")
        table(wb.create_sheet("0 Örnekler"), head[:-1] + ["Açıklama"], wide[:-1] + [45], [[i, *x] for i, x in enumerate(EXAMPLES, 1)], {})
        table(wb.create_sheet("1 Başlıklar"), head, wide, [[r.no, r.shown] + [None] * 6 for r in s.itertuples()], lists)
        table(wb.create_sheet("2 Olay eşleşmesi"), ["No", "Başlık", "Haber tarihi", "UCDP olay tarihi", "UCDP yeri", "UCDP ölü sayısı", "UCDP'nin kaynak başlıkları", "Haber bu olayı mı anlatıyor?", "Not"],
              [6, 55, 12, 12, 20, 9, 60, 17, 25],
              [[r.no, r.shown, r.day, str(r.event_day)[:10], r.place, r.best, str(src.get(r.event, ""))[:450], None, None] for r in m.itertuples()], {8: SAME})
        wb.save(f)
    print(len(s), s["stratum"].value_counts().to_dict(), "event check", len(m))


def alpha(x, y):
    """Krippendorff's alpha, nominal, two coders, no missing values."""
    n = 2 * len(x)
    v = pd.Series([*x, *y]).value_counts()
    de = 1 - sum(c * (c - 1) for c in v) / (n * (n - 1))
    return None if de == 0 else round(1 - sum(a != b for a, b in zip(x, y)) / len(x) / de, 3)


def read(w):
    wb = load_workbook(ROOT / f"docs/etiketleme_{w}.xlsx", data_only=True)
    a = pd.DataFrame([(r[0], *r[2:7]) for r in wb["1 Başlıklar"].iter_rows(min_row=2, max_col=7, values_only=True)], columns=["no", *Q])
    for q, names in Q.items():
        a[q] = a[q].map(names)
    a["E"] = a["E"].fillna("nothing").where(a["A"].notna())  # E is left empty when there is nothing to mark
    c = pd.DataFrame([(r[0], r[7]) for r in wb["2 Olay eşleşmesi"].iter_rows(min_row=2, max_col=8, values_only=True)], columns=["no", "F"])
    return a.merge(c, on="no", how="left").set_index("no").add_suffix("_" + w)


def rule(t, party, now):
    """The key keeps the answer of the rules on the day of the draw; the score uses the present rules."""
    if not isinstance(party, str):
        return now
    return ("named" if names(t, party) else "none") if party in ACTOR else level(t, party, "other")


def score():
    k = pd.read_csv(KEY).set_index("no")
    k["named"] = [rule(*x) for x in zip(k["text"], k["party"], k["named"])]
    k = k.join(read(WHO[0])).join(read(WHO[1]))
    out, diff, agreed = {}, [], {}
    for q in [*Q, "F"]:
        p, r = f"{q}_{WHO[0]}", f"{q}_{WHO[1]}"
        d = k.dropna(subset=[p, r])
        out[q] = {"both_filled": len(d), "agree": round(float((d[p] == d[r]).mean()), 3) if len(d) else None, "alpha": alpha(d[p], d[r]) if len(d) else None}
        diff += [{"no": i, "question": q, "text": t, WHO[0]: x, WHO[1]: y} for i, t, x, y in zip(d.index, d["text"], d[p], d[r]) if x != y]
        agreed[q] = d[d[p] == d[r]]  # the rules are checked only where the two people agree
    d = agreed["A"].dropna(subset=["party"])
    party = d["party"].where(d["party"].isin(list(KILLER.values())), "other")  # armed groups outside the list, such as M23
    said = d["A_" + WHO[0]].replace("ISR settler", "ISR")
    people = {"strict": said == party, "paramilitary counts as RSF": said.replace("RSF type", "RSF") == party}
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
