# Error and bias log

Every error or bias we found in the project, how we found it, and what we did. "Open" means it is still in the tool and the
user should know about it.

| # | found in | problem | how we found it | status |
|---|---|---|---|---|
| 1 | A2 | GDELT's geocoder files many Gaza stories under Israel, so Palestine looked well covered | read the URLs of "Israel" articles | **fixed**: a URL that names a place (e.g. *gaza*) counts for that place |
| 2 | A2 | Home-country news (US, UK) counted as foreign coverage | Western outlets' top country was the USA | **fixed**: USA and GBR excluded from Western coverage |
| 3 | A2 | An earthquake in a rich country scored as an emergency | USA appeared in the acute list | **fixed**: acute = hazard × vulnerability |
| 4 | A2 | Assignment 1 classifier could not read Turkish or Arabic (micro-F1 0.34 / 0.20) | machine-translated test set | **fixed**: language router; in A3 a single XLM-RoBERTa does better (0.76 / 0.74) |
| 5 | A2 | Turkish/Arabic test texts are machine translations, cleaner than real news | — | **open** |
| 6 | A2 | No Arabic news sources, so "Arabic support" is only tested, not used | source list | **partly fixed** in A3: two Arabic outlets added; not yet in the 30-day analyses; framing rules have no Arabic |
| 7 | A2 | HumSet is mostly 2020 crises; live news may drift | EDA (annotation years) | **open**, partly handled by self-training |
| 8 | A2 | Rarest sectors are weak (logistics F1 ≈ 0.52, agriculture ≈ 0.6) | per-sector confusion matrices | **open**, all models share it |
| 9 | A3 | Need uses rates (per 100k, hunger index) and not the number of people affected, so Afghanistan (#21), Myanmar (#30), Ethiopia (#39) rank too low | persona tests vs OCHA's largest crises | **open**; fix: add people in need (OCHA HNO) as a need component |
| 10 | A3 | Conflict intensity is scaled by the maximum (Ukraine = 1.0), which squeezes other wars (Myanmar 0.03) | persona tests | **open**; fix: log or rank scaling |
| 11 | A3 | Choosing sectors barely changes the top 10 (food NGO and health NGO get the same list). Cause: each sector's need is a different mix of the same three indicators (hunger, conflict, civilian harm) (`src/build_dashboard.py`), so they move together | persona tests; sensitivity (sector weight 0 keeps 9 of 10) | **open**; fix: sector-specific need data (e.g. WASH or health indicators) |
| 12 | A3 | Silence lens includes chronic hunger without crisis (Timor-Leste, Zambia) | persona tests | **open**; fix: mark "chronic, no acute crisis" |
| 13 | A3 | Coverage is counted in articles, whatever they are about: Yemen is "well covered", but only 2 of its 47 Western articles have aid or hunger words in the URL; the rest are about the Iran war and Houthi attacks on Saudi Arabia | persona tests | **open**; fix: count only articles with a humanitarian sector |
| 14 | A3 | Framing rules count natural deaths ("dies aged 94") and miss "deadly attack" | 100 headlines labelled by Claude, blind to the rules (93% agreement) | **open**, reported with the result |
| 15 | A3 | Framing on GDELT uses URL slugs, which can be truncated; slug and headline agree on 78% of RSS items | RSS items have both | **open**, reported |
| 16 | A3 | Framing validation labels were made by Claude (blind to the rules), not by us | — | **open**; the team spot-checks the 100 labels |
| 17 | A2/A3 | LLM evaluation: Claude labelled in a chat session, not a scripted API run; DeepSeek only 37 excerpts | — | **open**, stated next to every LLM number |
| 18 | design | The example NGO profile excludes Israel. This copies a common Turkish NGO policy, but it is a value choice | review | **open by design**: shown as "out of scope by NGO policy", one click to change |
| 19 | design | "Western media" = 24 English-language outlets we chose (14 appear in the 30-day GDELT data); other Western languages are not included | source list | **open**; leave-one-outlet-out keeps 9 of the top 10 |
| 20 | A3 | On real Turkish news the sector model tags 35 of 100 headlines, but only 6 are humanitarian (sector precision 2/40). The model was trained only on humanitarian text (HumSet excerpts without a sector were dropped), so it has no "not humanitarian" answer; the problem is out-of-domain input, not the language | 100 real Turkish headlines labelled by Claude, blind to the model output ([reports/real_tr_headlines.csv](../reports/real_tr_headlines.csv)) | **open**; affects the sector tags shown on news items, **not the ranking** (sector need does not use news). Fix: a relevance gate before the sector model (train on non-humanitarian news as negatives) |
