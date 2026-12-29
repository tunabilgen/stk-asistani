# STK Asistanı — AI crisis monitor & campaign recommender for NGOs

> **SDG 17.17 · 16.1 · 2.1 · 1.5 / 11.5** · Capstone "AI for the SDGs" · Group 6 (Tuna Bilgen, Ufuk Gündoğar)

**One sentence:** STK Asistanı helps NGOs anywhere in the world (first pilot users: small and medium NGOs in Türkiye; STK = *sivil toplum kuruluşu*, NGO in Turkish)
decide **where** to run their next aid campaign, **what** it should contain and **with whom** to
partner. It reads independent data and news continuously, classifies them with self-updating ML
models, and ranks acute, protracted and under-reported crises against the NGO's own sectors. The
results are shown on an interactive world map.

![flow](reports/figures/flow_diagram.png)

> The interface opens in English; switch to Turkish with the **TR** button (top right). Campaign and project drafts follow the interface language.

## Source independence

The **ranking uses no UN data**. Evidence comes from academic datasets, NGO indices,
the Red Cross / Red Crescent movement, open Gaza casualty data, science agencies and independent /
Global-South media. Western mainstream media are collected **only to measure which crises they ignore**
(3 RSS feeds plus 24 outlets in GDELT). Since Assignment 2, UN data appears in one place only: **OCHA FTS funding
is used as an external benchmark** ("does UN money reach the crises the media ignore?") and never enters the score.
**ReliefWeb** (also UN OCHA) is used the same way: the number of reports per country is a benchmark for how much the
humanitarian system itself pays attention to a crisis.

| Source | Publisher (type) | Used for |
|---|---|---|
| [UCDP GED 26.1 + candidate 2026](https://ucdp.uu.se/downloads/) | Uppsala University (academic) | conflict deaths 2016 → Aug 2026 |
| [Global Hunger Index 2026](https://www.globalhungerindex.org) | Concern Worldwide & Welthungerhilfe (NGOs) | hunger |
| [IFRC GO](https://go.ifrc.org) | Red Cross / Red Crescent movement | active appeals & funding gap, new emergencies, national societies (partners) |
| [Tech for Palestine](https://data.techforpalestine.org) | volunteer open data (Gaza Ministry of Health) | Gaza killed / injured / starvation deaths |
| [OECD DAC2A](https://data-explorer.oecd.org) | OECD (donor-reported statistics) | humanitarian aid per recipient → aid per person in need |
| [USGS](https://earthquake.usgs.gov), [NASA EONET](https://eonet.gsfc.nasa.gov) | science agencies | earthquakes, storms, floods, volcanoes |
| News RSS | Al Jazeera, Middle East Eye, Anadolu, Yeni Şafak, Daily Sabah, The New Arab, MEMO, Mondoweiss, Radio Dabanga, Ariana News, Amu TV, Dawn, Africanews, MSF, Amnesty | classifier input, real-time violence signal, self-training |
| News RSS, Turkish media | TRT Haber, AA Türkçe, Hürriyet, Yeni Şafak, Sabah, Cumhuriyet, BirGün, bianet | Turkish vs Western comparison, classifier input (Turkish → multilingual model) |
| News RSS (comparison only) | BBC, The Guardian, New York Times | Western-attention gap (live feed) |
| [GDELT 2.0](https://www.gdeltproject.org) | GDELT Project (open event data) | **Western attention** since Assignment 2: 30 days, 274,838 articles, 7,317 outlets; 24 Western mainstream and 28 Turkish domains listed in `src/sources/gdelt.py` |
| [OCHA FTS](https://fts.unocha.org) | UN OCHA | **benchmark only**, never in the ranking: funding per person vs media attention |
| [ReliefWeb](https://reliefweb.int) (public RSS) | UN OCHA | **benchmark only**, never in the ranking: reports per country (30 days) = humanitarian-system attention vs media attention |
| [Open-Meteo](https://open-meteo.com) (ECMWF ERA5, Copernicus DEM) | open weather API | province climate and elevation for project ideas |
| [HumSet](https://huggingface.co/datasets/nlp-thedeep/humset) | DEEP / Data Friendly Space (Apache-2.0) | **training text only** for the classifiers |
| [Natural Earth](https://www.naturalearthdata.com) | public domain | map shapes |

Known coverage gaps are shown in the UI (e.g. GHI gives only provisional categories for Sudan, South Sudan, Yemen and Burundi, and does not cover Palestine). **Missing data is never scored as "no need".**

## Dataset (for reviewers)

| File | Content |
|---|---|
| [`data/final/country_crisis_dataset.csv`](data/final/country_crisis_dataset.csv) | **Final dataset:** 177 countries × 38 columns (raw indicators, normalised 0–1 components, scores, trend labels) |
| [`data/final/DATA_DICTIONARY.md`](data/final/DATA_DICTIONARY.md) | What each column means and how it is computed |
| [`data/final/news_labelled.csv`](data/final/news_labelled.csv) | News items with country tags, AI sector labels and casualty probability |
| [`notebooks/01_dataset_and_preprocessing.ipynb`](notebooks/01_dataset_and_preprocessing.ipynb) | **Every cleaning and transformation step with its outputs:** HumSet cleaning and label mapping; UCDP merge and Gaza re-assignment; Gaza MoH vs UCDP; GHI provisional categories; IFRC; OECD and the Türkiye–Syria correction; news tagging; missing-value rules; normalisation; sanity checks; model results |
| [`reports/eda_summary.md`](reports/eda_summary.md) + `reports/figures/` | EDA summary and figures |

Regenerate everything: `python -m src.ingest && python -m src.build_dashboard && python notebooks/make_notebook.py && jupyter nbconvert --to notebook --execute --inplace notebooks/01_dataset_and_preprocessing.ipynb`

## What it does

| Step | How |
|---|---|
| 1. Ingest | `src/ingest.py` downloads all sources above (structured weekly, live daily) |
| 2. Understand news | **Sector classifier** (TF-IDF + logistic regression on HumSet, ~90k training excerpts of 115k) and a **crisis-dynamics classifier** (casualties / displacement / shock / access) |
| 3. Keep learning | **Self-training**: confident predictions on new articles + human corrections from the UI; a new model is accepted only if expert-test F1 holds |
| 4. Prioritise | Protracted suffering = half the worst civilian dimension (civilians killed per 100k or hunger) plus half the weighted mean of civilian harm (2), conflict intensity (1) and hunger (1.5). Acute = max(natural-hazard alert × vulnerability, where vulnerability = the higher of the hunger level (GHI does not score high-income countries, which have no hunger problem) and ongoing violence; an earthquake in a state that copes on its own, such as the USA, scores zero; a new IFRC appeal; recent violence from UCDP / Gaza MoH / news). Plus sector need, IFRC funding gap and an *ignored-by-Western-media* bonus. The user sets every weight |
| 4a. Aid gap | Humanitarian aid (OECD) **per person in severe need**, recognised crises only; Türkiye's refugee-hosting costs excluded from aid to Syria; documented starvation deaths override budgets (aid not delivered) |
| 4b. Trajectory | Last 3 months vs median of the 12 before and vs the previous quarter → **worsening / chronic / improving** (a drop while killing continues is never labelled as improvement); escalation is an additive bonus (never a penalty) and has its own lens |
| 4c. Silence lens | **Need-relative silence** = need × (1 − min(coverage ratio, 1)), where coverage ratio = the country's share of Western foreign news ÷ its share of total need (GDELT, details below). One click re-ranks the map by the crises mainstream media leave unreported |
| 4d. Place-specific projects | Per **province** (Natural Earth admin-1): violence (UCDP events → nearest province), last year's climate and elevation (Open-Meteo ERA5), news naming the province. A crop–climate table (21 crops) and a catalogue of 16 sustainable project types (farmers' cooperative with seed bank, orchard, greenhouse, women's tailoring workshop, food processing, small livestock pass-on, beekeeping, solar well, vocational training, mobile clinic, …) are matched to each province by security, climate, sector and budget. The LLM drafts a full proposal (activities, procurement, training, sustainability and exit, timeline, budget split, KPIs, risks, what to verify on site), using an optional field note from the NGO |
| 5. Decide modality | Distance from home country and field-team countries → **direct** vs **partnership** (with an access-check note) |
| 6. Find partners | The country's **Red Crescent / Red Cross society** (verified, IFRC directory) + organisations named in independent news (unverified) + due-diligence checklist |
| 7. Draft campaign | An **LLM** (DeepSeek by default, Claude in our live demo) writes only from a FACTS block with named sources; the validator removes invented organisations and flags unsupported numbers; template fallback |

```mermaid
flowchart LR
  A[UCDP · GHI · IFRC\nTech for Palestine · USGS · NASA\nindependent news] --> B[ingest.py]
  B --> C[sector_model + pillar_model\nTF-IDF + LogReg]
  C -->|confident + human labels| D[self_train.py]
  D --> C
  B --> E[features.py]
  C --> E
  E --> F[build_dashboard.py]
  G[partners.py\nIFRC societies · news NER] --> F
  F --> H[web/ map UI]
  H -->|NGO profile + weights| I[campaign.py\nDeepSeek + validator]
```

## Assignment 1 results

| model (HumSet test set) | micro-F1 | macro-F1 |
|---|---|---|
| keyword rules (baseline) | 0.558 | 0.539 |
| sector classifier, TF-IDF + logistic regression | **0.780** | **0.740** |
| crisis-dynamics classifier (4 pillars) | 0.662 | 0.640 (casualties 0.63) |

Language gap in macro-F1: EN 0.75, FR 0.72, **ES 0.62**.

Early attention-gap finding (30 days): BBC, Guardian and NYT give **38%** of their country-tagged world news to Ukraine and Russia
and **0%** to Sudan, DR Congo, Somalia, Syria and Lebanon. See [reports/eda_summary.md](reports/eda_summary.md).

## Assignment 3 — what changed after the Assignment 2 feedback

**Final report (PDF):** [docs/gundogar_bilgen_assignment3.pdf](docs/gundogar_bilgen_assignment3.pdf) · **Slides (PDF, with appendix):** [docs/final_presentation_slides.pdf](docs/final_presentation_slides.pdf)

Full write-ups: [persona scenarios](docs/persona_tests.md) · [NGO interview guide](docs/ngo_interview_guide.md) ·
[error and bias log](docs/error_bias_log.md). Numbers: [reports/colab_finetune_gpu.json](reports/colab_finetune_gpu.json),
[reports/sensitivity.json](reports/sensitivity.json), [reports/framing.json](reports/framing.json), [reports/personas.json](reports/personas.json).

| feedback | what we did |
|---|---|
| Fine-tune the transformer on a GPU with the full data | Colab T4, all 89,560 training excerpts: **XLM-RoBERTa micro-F1 0.821 / macro-F1 0.779**, now our best model (+4 points over TF-IDF). Rows 8–9 below. |
| Try XLM-RoBERTa as one model instead of the language router | It **beats the router in all three languages** (EN 0.817 / TR 0.760 / AR 0.742 vs 0.792 / 0.695 / 0.704). See *Turkish and Arabic*. |
| Sensitivity analysis of the weights (must) | Done for both rankings, below. |
| (our plan) Arabic news sources | Al Jazeera Arabic and Al-Araby Al-Jadeed added, with an Arabic place-name list that handles attached prefixes (*للسودان* → Sudan, *جنوب السودان* → South Sudan). On a live test 76 of 187 Al-Araby headlines were tagged with a country. |
| NGO interview if possible, plus persona tests | Not done with people. Four scripted persona scenarios, run by our AI assistant (Claude), found five problems. Interview guide written; no interview held yet. |

### Sensitivity of the rankings

Code: [src/sensitivity.py](src/sensitivity.py). We changed every choice we made and compared the new ranking with the default
(Spearman ρ of the whole ranking, and how many of the top 10 stay in the top 10).

| what we changed | ρ (median / worst) | top 10 kept (median / worst) |
|---|---|---|
| Priority: all 7 weights × random 0.5–1.5, 2,000 draws | 0.986 / 0.866 | 10 / 7 |
| Priority: one weight at a time set to 0, ½ or ×2 (worst: sector weight = 0) | — / 0.868 | — / 7 (aid weight = 0) |
| Silence: the three need-recipe weights × random 0.5–1.5 | 1.000 / 0.997 | 10 / 9 |
| Silence: leave out one Western outlet (14 outlets) | — / 0.986 | — / 9 |
| Silence: only the first or the last 15 days | 0.961 and 0.979 | 9 and 9 |

**Reading.** The top 6 of the priority ranking (Palestine, Sudan, Yemen, DR Congo, Somalia, Nigeria) stay in the top 10 in every
draw; ranks 9–10 are fragile (Syria stays in 86% of draws, South Sudan in 78%). So the tool should be read as "these are the
top crises", not "this is crisis #9". Silence depends far less on our weights than on the data; Timor-Leste (#10) is the only
unstable entry (63%).

![sensitivity](reports/figures/sensitivity_ranks.png)

### Framing: how do headlines report deaths?

Our core question since Assignment 1 is whether some victims are made invisible. Assignment 2 measured *how much* is reported;
this measures *how*. For every headline about deaths in Palestine, Ukraine or Sudan we ask: is the killer named ("Israeli
strike kills 4", "Russian attack kills 14"), is the verb "killed" with nobody named ("drone strike kills 36"), or is there no
killing verb at all ("100 dead", "died")? Rules in English and Turkish ([src/framing.py](src/framing.py)), applied to 41 RSS
headlines and 792 GDELT headlines (URL slugs) from the same 30 days. **Validation:** the rules agree with 100 headlines
labelled by Claude, blind to the rules, in 93% of cases ([reports/framing_validation.csv](reports/framing_validation.csv)); slug and full headline agree in 78%.

![framing](reports/figures/framing.png)

* **Sudan's dead have no killer.** Only **15%** of Sudan death headlines name who killed (95% CI 10–22%), against 70% for
  Palestine and 66% for Ukraine. This holds for Western (2 of 8), Arab (4 of 20) and other outlets alike. Sudan is the most
  *silent* crisis in our ranking, and when it is reported, responsibility is missing. Small samples per outlet group, but
  the gap is large.
* **Western vs other media on Palestine: no clear gap in headlines.** Western outlets name the killer in 64% of Palestine death
  headlines (n=28), Arab outlets in 74%, Turkish in 87%; the intervals overlap. Western outlets also name Russia less often for
  Ukraine (53%, n=74). So in headlines we do **not** find the "Ukrainians are killed, Palestinians die" pattern; it may exist in
  article text, which we did not analyse.
* **Not measured:** whether victims are named and who is quoted. These need full article text, not headlines.

## Paper analysis (in progress, preliminary)

When UCDP knows who killed, does the headline say so? Summary in Turkish: `docs/ek_analizler_ozet.pdf`.
Results are preliminary: headlines were coded by keyword rules written with AI help (Claude), and the
`claude_review` column in `reports/paper_match_review.csv` is an AI check, not human labels. Two people will label a sample by hand.

- `src/paper_code.py` - the rules: perpetrator of a UCDP event, and whether a headline names it (EN / TR / AR)
- `src/paper_sources.py` - Reuters and AFP headlines cited by UCDP; `src/paper_robust.py` - stricter checks of that result
- `src/paper_gdelt.py`, `src/paper_match.py`, `src/paper_analysis.py` - GDELT headlines matched to UCDP events, outlet comparison, regression
- `src/paper_records.py` - how often UCDP itself identifies the perpetrator, same method for every conflict; it replaces the "98% vs 36%" comparison in the summary PDF, which mixed two methods
- `src/paper_compare.py` - Reuters and AFP headlines for Sudan, DR Congo, Nigeria, the Sahel, Somalia and Palestine
- `src/paper_gdelt_daily.py`, `src/paper_long.py` - English headlines since April 2023, by conflict and by perpetrator
- `src/paper_words.py`, `src/paper_evidence.py` - words used for the dead ("massacre", "murder" ...), also for the same weapon and for hospitals, schools and aid queues
- `evidence/` - examples collected by hand; start with [`evidence/README.md`](evidence/README.md)
- `src/paper_labels.py`, `src/paper_label_titles.py` - 200 headlines for two people to label independently, and their scores
- Results: `reports/paper_*.json`, coded headlines: `reports/paper_headlines.csv`, `reports/paper_agency_headlines.csv`, `reports/paper_long_headlines.csv`, `reports/paper_word_headlines.csv`

BBC pages are not collected (its terms do not allow it).

The UCDP input files are not in the repository; download GED 26.1 and the 2026 candidate releases from https://ucdp.uu.se/downloads/.

## Assignment 2 — what changed and what we tried

**Report (PDF):** [docs/gundogar_bilgen_assignment2.pdf](docs/gundogar_bilgen_assignment2.pdf) · **Video (2:38):** [Google Drive](https://drive.google.com/file/d/1lPLXOffwEZDrbJRBoWqMd4cP7gibOF5S/view?usp=sharing) · Full numbers: [reports/model_comparison.json](reports/model_comparison.json),
[reports/multilingual_eval.json](reports/multilingual_eval.json), [reports/attention_analysis.json](reports/attention_analysis.json).

### Changes made after the Assignment 1 feedback

| feedback | what we did |
|---|---|
| Put the *silence* idea at the centre, simplify the rest | The app now opens on the **Silence** view. Silence is now **relative to need** (below). The yes/no "ignored" flag became a ratio: *"West: 10% of due coverage"*. |
| Use GDELT | Western attention now comes from **GDELT 2.0**: 30 days, 274,838 articles, 7,317 outlets (was ~90 RSS items from 3 outlets). |
| Use ReliefWeb and OCHA FTS | Both added as **benchmarks only**, never in the ranking, so the ranking stays independent of the UN system. **ReliefWeb**: does the humanitarian system report on the crises the media ignore? (1,159 reports, 30 days). **OCHA FTS**: does UN money reach them? Results below. |
| Add Turkish media and compare it with Western media | 8 Turkish outlets from across the political spectrum (TRT Haber, AA, Hürriyet, Yeni Şafak, Sabah, Cumhuriyet, BirGün, bianet) as RSS, plus 1,584 Turkish articles in GDELT. Comparison below. |
| Test the classifier on Turkish and Arabic | New EN/TR/AR test set and a **language router** in the app (below). |
| Interview 2–3 NGOs | We could not arrange interviews in this period. Still open. Assignment 3 adds only scripted **persona scenarios** (small Turkish NGO, international NGO, journalist, donor), which are not a user test. |
| Discuss ranking sensitivity | Done in Assignment 3 (above). In Assignment 2 we only had the weight sliders and the GDELT-vs-RSS check below. |

### Models tried for the sector classifier

Same data (HumSet, 10 sectors, multi-label), same official test split (**12,384 expert-labelled excerpts**), and the same
rule for every learned model: per-class thresholds tuned on the validation split. Code: [src/compare_models.py](src/compare_models.py).

**Metrics.** Each excerpt can belong to several sectors, so accuracy is not meaningful. We use **F1** (balance of precision and
recall). **Micro-F1** pools all decisions, so frequent sectors (health, protection) dominate it. **Macro-F1** averages the 10
sectors equally, so it shows whether rare sectors (logistics, agriculture) also work. We also report F1 per language.

| # | approach | micro-F1 | macro-F1 | note |
|---|---|---|---|---|
| 1 | keyword rules | 0.558 | 0.539 | no learning, baseline |
| 2 | TF-IDF + Complement Naive Bayes | 0.677 | 0.631 | |
| 3 | TF-IDF + linear SVM | **0.781** | **0.745** | best, but no calibrated probabilities |
| 4 | TF-IDF + logistic regression | 0.780 | 0.740 | **used in the app** (EN/FR/ES) |
| 5 | multilingual sentence embeddings (frozen MiniLM) + LogReg | 0.737 | 0.696 | **used in the app** (TR/AR) |
| 6 | fine-tuned multilingual MiniLM | 0.413 | 0.422 | CPU only: 12k excerpts, 2 epochs, 73 min |
| 7 | LLM zero-shot (DeepSeek V4.1 Flash, free) | 0.818 | 0.717 | **preliminary, 37 excerpts** (free-tier limit); model 4 on the same 37: 0.718 / 0.594 |
| 7b | LLM zero-shot (Claude Opus 5.5) | 0.799 | 0.732 | **all 200 excerpts**; model 4 on the same 200: 0.784 / 0.701; on DeepSeek's 37: 0.847 / 0.725 |
| 8 | **fine-tuned XLM-RoBERTa base** (Assignment 3) | **0.821** | **0.779** | Colab T4 GPU, all 89,560 training excerpts, 3 epochs, 51 min |
| 9 | fine-tuned multilingual DistilBERT (Assignment 3) | 0.814 | 0.774 | same setup, 25 min |

![model comparison](reports/figures/model_comparison.png)

**Errors per sector.** The task is multi-label, so each sector gets its own 2×2 confusion matrix (`python -m src.compare_models confusion`). Health and education are strong (precision and recall > 0.8); logistics (0.53 / 0.50) and agriculture (0.63 / 0.57), the rarest sectors, are weakest.

![confusion per sector](reports/figures/confusion_per_sector.png)

**Why the linear models win here.** HumSet excerpts are long and full of sector words (*cholera, latrine, school*), so word
n-grams already carry most of the signal; with ~90k labelled training excerpts a linear model learns them well and
retrains in about a minute. SVM and logistic regression are tied (0.781 vs 0.780); we keep logistic regression because it gives
probabilities, which the dashboard and the self-training step need. The frozen sentence-embedding model loses ~4 points
because it compresses each excerpt into one 384-number vector. The fine-tuned transformer did badly **because of our
compute budget, not the method**: on a laptop CPU we could only train on 10% of the data for 2 epochs, and the loss was still
falling. We report it as a negative result instead of hiding it.

**Assignment 3: the same idea with a GPU and all the data.** Following the feedback, we fine-tuned two multilingual
transformers on a free Colab T4 GPU with the full training split, the same thresholds rule and the same test set
([notebook](notebooks/02_colab_finetune_gpu.ipynb), [results](reports/colab_finetune_gpu.json)). **XLM-RoBERTa base is now the
best model: micro-F1 0.821, macro-F1 0.779**, +4 points over TF-IDF (0.780 / 0.740) and better in 9 of 10 sectors (largest gains:
livelihoods 0.74 vs 0.67, agriculture 0.65 vs 0.60; logistics is a tie, 0.52). So row 6 failed because of compute, as we said, not the
method. (Assignment 2's MiniLM checkpoint is stored in a legacy format that current PyTorch refuses to load, so the second
model is multilingual DistilBERT.)

**The LLM, on all 200 (Claude Opus 5.5).** To finish the test without the DeepSeek quota, Claude Opus 5.5 labelled the
same 200 excerpts with the same sector definitions, in a Claude Code session, without seeing the true labels
([labels](reports/llm_claude_opus_labels.txt), [scores](reports/llm_claude_opus_eval.json)). Result: micro-F1 0.799 vs 0.784 for
our TF-IDF model on the same 200, macro-F1 0.732 vs 0.701. So the large lead seen on 37 excerpts **shrinks to 1.5–3 points** on 200:
a useful lesson about small samples. The LLM helps most on Spanish (0.89 vs 0.77), the weakest language of our model. On DeepSeek's
37 excerpts the two LLMs are close (Claude 0.847, DeepSeek 0.818). Caveat: this was one labelling pass by the model inside a chat
session, not a scripted API run.

**The LLM.** On the first 37 test excerpts (the free OpenCode model stopped with a usage limit after that), the LLM with no
training beat our model on the same excerpts by about 10 points (micro-F1 0.82 vs 0.72). 37 is too few to be sure, so we
repeated the test on all 200 with Claude (above); the DeepSeek run stays at 37. Even if the LLM is
more accurate, it is too slow and rate-limited to label thousands of news items a day, so the app uses it only for drafting
campaigns, where a human checks the output.

### Turkish and Arabic

HumSet has no Turkish or Arabic text, so we machine-translated 300 English test excerpts with open OPUS-MT models
(labels carry over; the excerpts were never seen in training). Code: [src/multilingual_eval.py](src/multilingual_eval.py).

| micro-F1 | English | Turkish | Arabic |
|---|---|---|---|
| keyword rules | 0.599 | 0.151 | 0.047 |
| TF-IDF + LogReg (Assignment 1 model) | **0.792** | 0.336 | 0.200 |
| multilingual embeddings + LogReg | 0.732 | **0.699** | **0.704** |
| app: language router (Assignment 2) | 0.792 | 0.695 | 0.704 |
| **fine-tuned XLM-RoBERTa, one model** (Assignment 3) | **0.817** | **0.760** | **0.742** |
| fine-tuned multilingual DistilBERT, one model | 0.818 | 0.543 | 0.590 |

The Assignment 1 model **could not read Turkish or Arabic** (0.34 / 0.20). The app now detects the language and sends
EN/FR/ES text to TF-IDF and Turkish/Arabic text to the multilingual model, so it keeps the best score in every language
([src/sector_model.py](src/sector_model.py) `predict`). Limitation: the test texts are machine translations, which are cleaner than
real Turkish or Arabic news.

**One model instead of a router (Assignment 3).** The feedback asked whether one multilingual model could replace the router.
Yes: fine-tuned XLM-RoBERTa, trained only on EN/FR/ES, beats the router in all three languages (EN 0.817 vs 0.792, TR 0.760 vs
0.695, AR 0.742 vs 0.704). Multilingual DistilBERT, though as good in English, drops to 0.54 / 0.59 in Turkish and Arabic, so
"multilingual" in the name does not guarantee transfer. Cost: XLM-R needs a GPU to train and is slower on a CPU at inference
than TF-IDF, so the app still runs the router; switching it to XLM-R is the next step.

**Real Turkish headlines (Assignment 3).** We took 100 real headlines from our Turkish feeds and had their sectors labelled
(by Claude, without seeing the model's output; [file](reports/real_tr_headlines.csv)). Only 6 are humanitarian. The app's model
gave a sector to 35, so most of its tags on general news are false (2 of 40 sector tags correct). The reason is not the
language: the model was trained only on humanitarian text and has no "not humanitarian" answer. Machine-translated test
sets hide this. These tags are shown on news items but do not enter the ranking (sector need comes from indicators, not news). Fix: a relevance filter before the sector model, trained with ordinary news as negative examples.

### Need-relative silence

Assignment 1 used *need × (1 − attention)*. That treats 10 articles about a catastrophe the same as 10 articles about a small
crisis. Now each crisis is compared with its **fair share** of coverage:

```
coverage_ratio = (country's share of Western foreign news) / (country's share of total need)
silence        = need × (1 − min(coverage_ratio, 1))
```

A ratio of 1 means the crisis gets the coverage its need deserves; 0.1 means it gets 10%. Home-country news (USA, GBR) is excluded.
Stories whose URL names a place (e.g. *gaza*) are counted for that place even if GDELT's geocoder put them elsewhere (see below).

Top of the ranking now: **Sudan** (10% of due coverage), Burundi, South Sudan, DR Congo, Somalia, Chad, Madagascar, Niger, Haiti,
Timor-Leste. Palestine: 59% of due coverage. Ukraine: 346%.

### Media attention vs need vs funding (GDELT + OCHA FTS)

Code: [src/attention_analysis.py](src/attention_analysis.py), 35 countries with high protracted need.

* **Does attention follow need?** Only weakly. Spearman ρ = 0.25 for Western media, 0.29 for Turkish media, 0.14 for all GDELT outlets (none significant at 5%).
* **Turkish vs Western media.** Turkish outlets give **33%** of their foreign news to these crises, Western outlets **19%**.

  ![Turkish vs Western](reports/figures/attention_tr_vs_west.png)
* **Is the small RSS sample from Assignment 1 confirmed?** Mostly yes: attention ρ = 0.66, silence ranking ρ = 0.80, 8 of the top 10 the same.
* **Does UN funding reach the silent crises?** Funding per person follows need (ρ = 0.59). Controlling for need, more Western attention goes with
  somewhat more funding (partial ρ = 0.28, p = 0.10, not significant). The quiet half of crises gets a median **$3.9 per person**, the
  visible half **$51.6**, but the visible half also has higher need, so this is a hint, not proof.

  ![attention vs funding](reports/figures/attention_vs_funding.png)
* **Does the humanitarian system see what the media ignore? (ReliefWeb)** ReliefWeb reports follow need much more closely than
  Western media (Spearman ρ = 0.63, p < 0.001, vs 0.25). Of the 10 most media-silent crises, **6 receive at least half of their
  fair share of ReliefWeb reports**: DR Congo (3.7× its fair share), Haiti, Sudan, Chad, South Sudan. The aid system reports
  on them; the media do not. But four are **silent twice**: Madagascar, Timor-Leste, Niger and Burundi are ignored by the media
  *and* get few humanitarian reports. These are the crises where an NGO can add the most visibility.

  ![media vs ReliefWeb](reports/figures/media_vs_reliefweb.png)
* **Why ReliefWeb stays out of the ranking.** Counts show volume, not language. ReliefWeb is not an independent source:
  its main publishers depend on donor governments for funding and on host governments for access (in Sudan, the government
  decides where aid workers may go). The humanitarian principle of neutrality often leads them not to name who is responsible;
  in asymmetric situations such as Gaza, this "neutral" wording can itself be one-sided. We therefore use ReliefWeb only to
  check *how much* the aid system reports. *How* it reports (does it name perpetrators? "died" or "were killed"?) is the
  subject of our Assignment 3 framing analysis, side by side with Western and Turkish media. *Note:* ReliefWeb publishes only
  humanitarian content, so raw counts are not comparable with media; we compare each crisis's share within the 35 crises,
  relative to need.
* **Where is Gaza?** Of stories whose URL names Gaza/Palestine, GDELT located 90% (Western), 96% (Turkish) and 90% (other) **only in Israel**.
  Because the rate is about the same for every group, this is mainly a geocoder effect, not Western bias; but it means any tool that trusts
  GDELT's locations will under-count Palestine. We correct for it. *How* outlets describe the crisis (framing) is our Assignment 3 topic.

### LLM set-up (no API key in the repository)

The campaign and project drafts use **DeepSeek V4.1 Flash**. The default is the free model on **OpenCode Zen**, called through the
official OpenCode command-line tool (`opencode run`), so the repository contains no key at all:

1. Install **OpenCode Desktop** (opencode.ai) or the CLI (`npm i -g opencode-ai`). On Windows the app finds the CLI
   bundled with the desktop app automatically; elsewhere set `OPENCODE_BIN` if `opencode` is not on PATH.
2. Put `LLM_ENGINE=opencode` in `.env`. The free model needed no login in our tests; for paid models run `opencode auth login`.

Alternatives in [.env.example](.env.example): OpenCode Go or OpenRouter (key in your local `.env`, which git ignores), or for a local demo `LLM_ENGINE=claude`, which runs your own signed-in Claude Code CLI (`claude -p`, no tools) and labels drafts `claude-code/<model>`. The repository default is no LLM engine connected.
If the LLM is unreachable (e.g. the free daily quota is used up), the app shows the last saved draft for that country
from [data/llm_drafts/](data/llm_drafts/), labelled with the model that wrote it and re-checked by the validator. Sudan (TR)
was written by DeepSeek V4.1 Flash; Sudan (EN) by Claude Sonnet through the app's own `claude` engine (this is the draft style shown
in the live demo); South Sudan, DR Congo, Somalia and Palestine (TR) were written by Claude Opus 5.5
in a Claude Code session, with an earlier version of the prompt and no province facts, after the free quota ran out. Without any draft the app falls back to a template.

## Quick start

The processed data, province profiles and some saved campaign drafts are in the repository, so the app runs without
downloading data, training a model or an API key:

```bash
pip install flask pandas numpy requests python-dotenv scikit-learn joblib pyarrow
python app.py                     # → http://localhost:8000
```

Without a connected LLM, *Generate campaign* shows the saved draft for that country (try **Sudan**) or a simple template.

## Run it (full pipeline)

This rebuilds everything from the sources. It is needed for *Refresh live data*.

```bash
pip install -r requirements.txt
copy .env.example .env            # Windows; macOS/Linux: cp .env.example .env — choose an LLM option (optional, see above)
python -m src.download_humset      # training data (HumSet, ~125 MB)
python -m src.ingest              # downloads all sources (~3 min)
python -m src.sector_model train  # ~5 min
python -m src.sector_model train-multilingual  # Turkish/Arabic model, ~15 min on CPU
python -m src.pillar_model train  # ~3 min
python -m src.build_dashboard
python app.py                     # → http://localhost:8000
```

For a daily refresh run `python update.py`; add `--full` once a week.

**LLM:** see *LLM set-up* above. Without an LLM the app uses a template.

## Ethics (summary)

* **Source bias.** Any single institutional data ecosystem has blind spots. We use multiple independent sources, name the source of every figure, and expose data gaps instead of hiding them.
* **Audit lesson.** An earlier version built on a single institutional ecosystem under-ranked Gaza. The causes were inflated funding figures, missing data scored as zero, and conflicts not counted as acute. Ranking audits against domain knowledge are now part of our test plan.
* **Western-attention metric.** Since Assignment 2 it comes from GDELT (24 Western outlets, 30 days). The list of "Western" outlets is our choice and is listed in `src/sources/gdelt.py`; the coverage ratio is an indicator, not a verdict.
* **Geocoder bias.** GDELT places most Gaza stories in Israel. We re-attribute stories by the place named in the URL, with the same rule for every country.
* **Gazetteer tagging.** Demonyms are used only when no place is named, so reports are attributed to the place where people are affected. A known limitation: "Afghan returnees from Pakistan" is tagged as Pakistan only.
* **Language bias.** The classifier is weaker on Spanish (macro-F1 0.62). Turkish and Arabic go to a multilingual model (micro-F1 ≈ 0.70, measured on machine translations). Two Arabic-language outlets (Al Jazeera Arabic, Al-Araby Al-Jadeed) were added in Assignment 3 with an Arabic gazetteer; they enter the data from the next update, so the 30-day analyses in this README do not include them yet. We report per-language F1.
* **Self-training drift.** Pseudo-labels are capped and require high confidence; an F1 guard applies; human corrections win.
* **Hallucination.** The LLM is fact-restricted and its output validated; a human must approve every campaign.
* **NGO country policy.** The profile has an *excluded countries* setting (default: Israel, the project team's choice). Excluded countries are shown grey with the label "out of scope by NGO policy". The underlying data is not altered, so the choice stays transparent.
* **Partners are candidates.** Organisations named in news are marked *unverified*; a due-diligence checklist is always shown.

## Repository layout

```
app.py                 Flask server + API
update.py              daily pipeline
src/config.py          paths, sector taxonomy, env
src/sources/           independent.py (UCDP, GHI, IFRC, T4P, EONET), news.py (RSS + gazetteer), live.py (USGS),
                       gdelt.py (GDELT 2.0 attention), fts.py and reliefweb.py (UN OCHA, benchmarks only)
src/ingest.py          download everything
src/sector_model.py    sector classifier
src/pillar_model.py    casualties / displacement / shock / access classifier
src/self_train.py      pseudo-label + human-feedback retraining with F1 guard
src/features.py        country indicators & scores
src/partners.py        Red Crescent societies + news-mentioned organisations
src/campaign.py        LLM campaign + project writer (OpenCode CLI or API), validator, saved-draft/template fallback
src/compare_models.py  Assignment 2: 7-model comparison → reports/model_comparison.json
src/multilingual_eval.py  Assignment 2: EN/TR/AR test set + evaluation
src/attention_analysis.py Assignment 2: GDELT media attention vs need vs OCHA FTS funding
src/sensitivity.py     Assignment 3: sensitivity of both rankings to our weights and data choices
src/framing.py         Assignment 3: how headlines report deaths (killer named / not named / no killing verb)
src/personas.py        Assignment 3: scripted persona scenarios (ranking check, not a user test)
notebooks/02_colab_finetune_gpu.ipynb  Assignment 3: XLM-RoBERTa / DistilBERT fine-tuning on a Colab GPU
src/regions.py         province profiles (violence, climate, elevation, news)
src/catalog.py         crop–climate table + sustainable project catalogue + matching
src/build_dashboard.py → web/data/dashboard.json
src/eda.py             figures + reports/eda_summary.md
web/                   MapLibre GL map UI
data/llm_drafts/       saved, labelled LLM campaign drafts (shown when the LLM is unreachable)
data/regions/          saved province profiles (top 32 countries) so Project ideas works in a fresh clone
docs/                  reports, persona scenarios, NGO interview guide, error and bias log
```
