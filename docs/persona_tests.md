# Persona scenarios (scripted, run by Claude) — Assignment 3

**What this is and is not.** We could not yet test the tool with real NGO staff, and we did not run user tests ourselves either.
These four scenarios were scripted and run by our AI assistant (Claude): each applies the settings a typical user would choose,
and the output is checked against OCHA's largest crises. No person used the tool, so this is a check of the ranking, not a user test:
it cannot show where a new user gets confused. The interview guide for real users is in [ngo_interview_guide.md](ngo_interview_guide.md).
Reproduce: `python -m src.personas` → [reports/personas.json](../reports/personas.json).

**Check used.** OCHA's Global Humanitarian Overview lists the largest crises by people in need. An expert would expect
Sudan, Palestine, Yemen, DR Congo, Afghanistan, Myanmar, Syria, Ukraine, South Sudan, Haiti, Ethiopia and Somalia near the top.

| persona | settings | top 10 | verdict |
|---|---|---|---|
| Small Turkish NGO | food + shelter; Israel excluded by its policy | Palestine, Sudan, Yemen, DR Congo, Somalia, Nigeria, Burundi, Madagascar, Syria, South Sudan | useful; but Afghanistan #21, Myanmar #30, Ethiopia #39 |
| International NGO | health, WASH, nutrition | same 10 countries, nearly the same order | **sector choice changes nothing in the top 10** |
| Donor | aid-gap, neglect, forgotten weights at 10 | Palestine, Sudan, DR Congo, Yemen, Somalia, Nigeria, Madagascar, Burundi, Syria, Haiti | useful: underfunded African crises rise |
| Journalist | silence lens | Sudan, Burundi, South Sudan, DR Congo, Somalia, Chad, Madagascar, Niger, Haiti, Timor-Leste | mostly right; Timor-Leste is questionable |

## What we found (also in the [error and bias log](error_bias_log.md))

1. **Large crises rank too low (persona 1–3).** Afghanistan (#21), Myanmar (#30) and Ethiopia (#39) have some of the
   largest numbers of people in need, but our need score uses *rates* (per 100k people, hunger index) and **not the number of
   people affected**, and conflict intensity is scaled by the maximum (Ukraine = 1.0), which squeezes every other war
   (Myanmar's civil war scores 0.03). A small country with a high rate can outrank a large crisis.
2. **Sector personalisation is weak (persona 1 vs 2).** A food NGO and a health NGO get the same top 10. The sector scores of a
   country are different mixes of the same three indicators (hunger, conflict, civilian harm), so they move together, so the sector weight moves countries only
   below rank 10. The sensitivity analysis agrees: setting the sector weight to zero keeps 9 of the top 10.
3. **Chronic hunger without conflict (persona 4).** Timor-Leste and Zambia enter the silence top 12 only through the Global
   Hunger Index. Chronic undernutrition is real need, but it is a development problem rather than a humanitarian crisis that
   media "should" cover; the silence lens should mark such cases.
4. **Coverage of a war is not coverage of its victims (persona 4).** Yemen is #3 in priority but #52 in silence: Western media
   write a lot about Yemen, but only 2 of its 47 Western articles have aid or hunger words in the URL; the rest are about the Iran war and Houthi attacks on Saudi Arabia. Our coverage counts articles, not what
   they are about.
5. **What worked.** In every persona the top two (Palestine, Sudan) and the underfunded African crises (DR Congo, Somalia,
   Burundi) are where an expert would put them, and the donor persona correctly lifts crises with large funding gaps.
