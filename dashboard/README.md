# Power BI dashboard: step-by-step guide

This guide builds a 4-page Power BI report from the files produced by the Python pipeline:

1. **Overview**: reach, response rate, receipt, satisfaction, coverage by health zone
2. **Assistance & Satisfaction**: amounts received vs planned, satisfaction, use of assistance
3. **Accountability & Safety**: complaints and feedback mechanism, safety on the way to and from distribution
4. **Data Quality**: raw submissions, errors found, cleaning actions, missing data

It is written for a first-time Power BI user. Do the steps in order. Every step ends with a
**check**: the numbers Power BI shows must equal the numbers Python calculated in
`data/processed/indicator_results.csv`. If they match, the dashboard is verified, not just drawn.

> **SYNTHETIC DATA, FOR DEMONSTRATION ONLY.** Household survey results are fictional.
> Displacement figures (IDP households) are real: IOM DTM North Kivu, Round 16 (May–Jul 2026).

| Step | What you do |
|---|---|
| 1 | Install Power BI Desktop |
| 2 | Load the 7 data files |
| 3 | Check the column types |
| 4 | Create two lookup tables and a folder for formulas |
| 5 | Connect the tables (relationships) |
| 6 | First formulas: reach, response, receipt |
| 7 | Formulas: amounts, satisfaction, use |
| 8 | Formulas: complaints, safety, data quality |
| 9 | Check that filters give the right numbers |
| 10 | Page template: title, synthetic note, 3 filters |
| 11 | Page 1: Overview |
| 12 | Page 2: Assistance & Satisfaction |
| 13 | Page 3: Accountability & Safety |
| 14 | Page 4: Data Quality |
| 15 | Finish: colours, final check, screenshots |

---

## Step 1: Install Power BI Desktop

1. On Windows, open the **Microsoft Store** and search **Power BI Desktop**.
2. Click **Get / Install** (free, about 600 MB), then **Open**.
3. If a sign-in window appears, close it. **No account is needed** to build and save a report.
   An account is only needed to publish online.

**Check:** you see a mostly blank screen with *Blank report* or *Add data to your report*.

## Step 2: Load the 7 data files

Run the Python pipeline first (main README, *How to run*) so the files exist.

> **Using WSL (Linux on Windows)?** Copy the 7 files below into a Windows folder, for example
> `Documents\north_kivu_dashboard\data`. Power BI opens Windows folders more reliably than WSL paths.
> If you re-run the pipeline, copy them again and click **Home → Refresh** in Power BI.

| File | Folder | What it is |
|---|---|---|
| `clean_pdm.csv` | `data/processed/` | One row per interviewed household (cleaned survey) |
| `sample_list.csv` | `data/synthetic/` | Households targeted for the survey |
| `coverage_by_zone.csv` | `data/processed/` | One row per health zone: names, DTM figures, coverage, gaps |
| `cleaning_log.csv` | `data/processed/` | One row per cleaning action |
| `raw_submissions_index.csv` | `data/processed/` | One row per raw submission (IDs only) |
| `missingness_by_variable.csv` | `data/processed/` | % missing per question |
| `indicator_results.csv` | `data/processed/` | Python's results, used to check the formulas |

**Do not load `raw_pdm.csv`.** It contains GPS coordinates. The dashboard only needs its row
count, which `raw_submissions_index.csv` provides.

### 2a. First, stop Power BI from guessing links between tables

Power BI links tables automatically when it loads data, and its guesses are wrong here.

1. **File → Options and settings → Options**.
2. Under **CURRENT FILE**, click **Data Load**.
3. In **Relationships**, untick all three boxes:
   - Import relationships from data sources on first load
   - Update or delete relationships when refreshing data
   - Autodetect new relationships after data is loaded
4. Click **OK**.

### 2b. Load each file

For each of the 7 files:

1. **Home → Get data → Text/CSV**.
2. Pick the file and click **Open**.
3. In the preview, check that the top row holds column names (`data_note`, `record_id`, …).
4. Click **Load** (not *Transform Data*).

Then **File → Save as** → name it `north_kivu_pdm`. Save with **Ctrl+S** after every step.

**Check:** the **Data** panel on the right lists 7 tables, each named after its file.

### 2c. If a table shows Column1, Column2…

This happens when every column of a file is text (here `cleaning_log` and
`raw_submissions_index`): Power BI cannot tell the header line from the data, so the
real names end up as the first data row.

1. **Home → Transform data** (opens Power Query).
2. In the **Queries** list on the left, click the table.
3. **Home → Use First Row as Headers**.
4. Check the other tables too, then click **Close & Apply**.

## Step 3: Check the column types

1. Click the **Table view** icon on the far left (second icon, a grid).
2. In the Data panel, click **`clean_pdm`**.
3. Click a column header. The **Column tools** tab shows its **Data type**.

| Column | Data type |
|---|---|
| `interview_date`, `distribution_date` | Date |
| `hh_size`, `satisfaction`, `satisfied`, `use_food` (and the other `use_*`), `safe_all_legs`, `received_full_amount` | Whole number |
| `planned_amount_usd`, `received_amount_usd` | Decimal number |
| `consent` and the other answers | Text |

In **`coverage_by_zone`**: `idp_hh` = Whole number, `coverage_pct` = Decimal number.

If a type is wrong, change it in the **Data type** box.

**Empty cells are correct.** They mean the question did not apply to that household (skip
logic) or the answer was set to missing during cleaning. Never fill them with 0: the formulas
below rely on blanks being ignored.

## Step 4: Create two lookup tables and a folder for formulas

**Why:** a filter such as "Female" must change the survey table **and** the sample list at the
same time, otherwise rates like *response rate* become wrong. A small lookup table linked to
both does that.

### 4a. `DimSex`

1. **Home → Enter data**.
2. Rename `Column1` to **`hoh_sex`** (double-click it). Add a second column with **+** and name
   it **`Sex of head of household`**.
3. Type exactly (lower case in the first column, as in the data):

| hoh_sex | Sex of head of household |
|---|---|
| female | Female |
| male | Male |

4. Name: **`DimSex`** → **Load**.

### 4b. `DimStatus`

| displacement_status | Displacement status |
|---|---|
| idp | IDP |
| returnee | Returnee |
| host | Host community |

Name: **`DimStatus`** → **Load**.

### 4c. `_Measures`

**Home → Enter data**, type nothing, name it **`_Measures`** → **Load**. It is a folder for the
formulas. Its empty column gets hidden in Step 6.

**Check:** 10 tables in the Data panel.

## Step 5: Connect the tables (relationships)

1. **Home → Manage relationships**. If the list has rows, delete them all.
2. For each row below: **New relationship** → choose the *From* table and click the column
   header → choose the *To* table and click the column header → **Cardinality: Many to one (\*:1)**,
   **Cross filter direction: Single** → **OK**.

| # | From table | From column | To table | To column |
|---|---|---|---|---|
| 1 | clean_pdm | health_zone | coverage_by_zone | adm3_pcode |
| 2 | sample_list | health_zone | coverage_by_zone | adm3_pcode |
| 3 | clean_pdm | hoh_sex | DimSex | hoh_sex |
| 4 | sample_list | hoh_sex | DimSex | hoh_sex |
| 5 | clean_pdm | displacement_status | DimStatus | displacement_status |
| 6 | sample_list | displacement_status | DimStatus | displacement_status |
| 7 | cleaning_log | record_id | sample_list | record_id |
| 8 | raw_submissions_index | record_id | sample_list | record_id |

Common mistakes:
- `health_zone_name` instead of **`health_zone`** in row 1. Names never match codes.
- A link shown as **Inactive**: another link creates a second path between the same tables.
  Delete the extra link, then double-click the inactive one and tick **Make this relationship active**.

**Why this design:** filters flow from the small tables (`coverage_by_zone`, `DimSex`,
`DimStatus`) down to both the survey and the sample list. The cleaning log and raw index are
reached through the sample list, so the error rate can also be filtered.
`indicator_results` and `missingness_by_variable` stay unlinked: they are already summaries.

**Check:** exactly 8 links, all **Active**, all **\* ◄ 1**. In **Model view** (third icon on
the left), `indicator_results`, `missingness_by_variable` and `_Measures` have no lines.

## Step 6: First formulas: reach, response, receipt

A **measure** is a formula Power BI recalculates every time a filter changes.

**How to create one:** right-click **`_Measures`** in the Data panel → **New measure** →
replace the text in the formula bar with one formula below → **Enter**.

```dax
Respondents = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes" )
```
```dax
Recipients = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes", clean_pdm[received_assistance] = "yes" )
```
```dax
Targeted = COUNTROWS ( sample_list )
```
```dax
Households reached = [Recipients]
```
```dax
% of targeted reached = DIVIDE ( [Recipients], [Targeted] )
```
```dax
Response rate = DIVIDE ( [Respondents], [Targeted] )
```
```dax
Receipt rate = DIVIDE ( [Recipients], CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes", NOT ISBLANK ( clean_pdm[received_assistance] ) ) )
```

In plain words: *Respondents* agreed to the interview; *Recipients* are respondents who received
the assistance; *Targeted* are households on the distribution list. `DIVIDE` returns blank
instead of an error when the bottom number is 0.

**Format:** click each rate → **Measure tools** tab → **%**, 1 decimal.
**Tidy up:** in `_Measures`, right-click the empty column → **Hide in report view**.

**Check:** add a new page, name it **Check**, and add a **Table** visual with these measures.

| Measure | Expected |
|---|---|
| Respondents | 311 |
| Targeted | 350 |
| Households reached | 277 |
| % of targeted reached | 79.1% |
| Response rate | 88.9% |
| Receipt rate | 89.1% |

## Step 7: Formulas: amounts, satisfaction, use

### Amounts (cash, both amounts recorded)

```dax
Mean received USD = CALCULATE ( AVERAGE ( clean_pdm[received_amount_usd] ), clean_pdm[received_assistance] = "yes", NOT ISBLANK ( clean_pdm[planned_amount_usd] ), NOT ISBLANK ( clean_pdm[received_amount_usd] ) )
```
```dax
Mean planned USD = CALCULATE ( AVERAGE ( clean_pdm[planned_amount_usd] ), clean_pdm[received_assistance] = "yes", NOT ISBLANK ( clean_pdm[planned_amount_usd] ), NOT ISBLANK ( clean_pdm[received_amount_usd] ) )
```
```dax
Received as % of planned = CALCULATE ( DIVIDE ( SUM ( clean_pdm[received_amount_usd] ), SUM ( clean_pdm[planned_amount_usd] ) ), clean_pdm[received_assistance] = "yes", NOT ISBLANK ( clean_pdm[planned_amount_usd] ), NOT ISBLANK ( clean_pdm[received_amount_usd] ) )
```
```dax
% received full amount = AVERAGE ( clean_pdm[received_full_amount] )
```

### Satisfaction

```dax
% satisfied = AVERAGE ( clean_pdm[satisfied] )
```

**Why AVERAGE gives a percentage:** `satisfied` is 1 (score 4 or 5) or 0 (score 1–3), and
Power BI skips blanks. The average of 1, 1, 0, 1 is 0.75 = 75%.

### Use of assistance (one measure per answer; multiple answers allowed)

```dax
Use: food = AVERAGE ( clean_pdm[use_food] )
```
```dax
Use: health = AVERAGE ( clean_pdm[use_health] )
```
```dax
Use: education = AVERAGE ( clean_pdm[use_education] )
```
```dax
Use: shelter/rent = AVERAGE ( clean_pdm[use_shelter_rent] )
```
```dax
Use: water & hygiene = AVERAGE ( clean_pdm[use_wash_hygiene] )
```
```dax
Use: debt = AVERAGE ( clean_pdm[use_debt] )
```
```dax
Use: livelihood = AVERAGE ( clean_pdm[use_livelihood] )
```
```dax
Use: other = AVERAGE ( clean_pdm[use_other] )
```

**Format:** the two USD means → **$**, 1 decimal. All others → **%**, 1 decimal.

**Check** (new Table on the Check page):

| Measure | Expected | Measure | Expected |
|---|---|---|---|
| Mean received USD | 88.3 | Use: food | 67.1% |
| Mean planned USD | 90.5 | Use: health | 26.0% |
| Received as % of planned | 97.6% | Use: education | 18.1% |
| % received full amount | 89.0% | Use: shelter/rent | 17.7% |
| % satisfied | 73.6% | Use: water & hygiene | 21.7% |
| | | Use: debt | 12.6% |
| | | Use: livelihood | 14.1% |
| | | Use: other | 4.0% |

## Step 8: Formulas: complaints, safety, data quality

### Complaints and feedback mechanism (CFM)

```dax
CFM answered = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes", NOT ISBLANK ( clean_pdm[knows_cfm] ) )
```
```dax
% know the mechanism = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[knows_cfm] = "yes" ), [CFM answered] )
```
```dax
Complaints = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complained] = "yes" )
```
```dax
% complained = DIVIDE ( [Complaints], [CFM answered] )
```
```dax
% resolved = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complaint_resolved] = "yes" ), [Complaints] )
```
```dax
% pending = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complaint_resolved] = "pending" ), [Complaints] )
```

### Safety ("prefer not to answer" is left out of the denominator)

```dax
% safe on all three legs = AVERAGE ( clean_pdm[safe_all_legs] )
```
```dax
% safe going to site = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_to_site] = "yes" ), CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_to_site] IN { "yes", "no" } ) )
```
```dax
% safe at site = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_at_site] = "yes" ), CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_at_site] IN { "yes", "no" } ) )
```
```dax
% safe returning from site = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_from_site] = "yes" ), CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_from_site] IN { "yes", "no" } ) )
```

### Data quality

```dax
Raw submissions = COUNTROWS ( raw_submissions_index )
```
```dax
Rows with an error = DISTINCTCOUNT ( cleaning_log[_uuid] )
```
```dax
% raw rows with an error = DIVIDE ( [Rows with an error], [Raw submissions] )
```
```dax
Cleaning actions = COUNTROWS ( cleaning_log )
```

### Text shown on the pages

```dax
Synthetic note = "SYNTHETIC DATA, FOR DEMONSTRATION ONLY. DTM figures: IOM DTM North Kivu R16 (May-Jul 2026)."
```
```dax
Small n warning = IF ( [Respondents] < 30, "Fewer than 30 households: interpret with caution", BLANK () )
```

**Format:** every measure starting with **%** → **%**, 1 decimal.

**Check:**

| Measure | Expected | Measure | Expected |
|---|---|---|---|
| CFM answered | 311 | % safe on all three legs | 72.0% |
| % know the mechanism | 65.3% | % safe going to site | 87.3% |
| Complaints | 31 | % safe at site | 88.5% |
| % complained | 10.0% | % safe returning from site | 90.8% |
| % resolved | 45.2% | Raw submissions | 328 |
| % pending | 19.4% | Rows with an error | 21 |
| | | % raw rows with an error | 6.4% |
| | | Cleaning actions | 58 |

## Step 9: Check that filters give the right numbers

On the **Check** page, add:
- a **Slicer** with `DimSex` → `Sex of head of household`
- a **Slicer** with `coverage_by_zone` → `territory_name`
- a **Table** with `Response rate`, `Receipt rate`, `% satisfied`, `% know the mechanism`,
  `Respondents`, `Small n warning`

| Filter | Response rate | Receipt rate | % satisfied | % know the mechanism | Respondents |
|---|---|---|---|---|---|
| Female only | 89.9% | 88.8% | 74.0% | 67.1% | 143 |
| Rutshuru only | 83.9% | 80.8% | 52.4% | 46.2% | 26 |
| Rutshuru + Male | 80.0% | 81.3% | 69.2% | 50.0% | 16 |

With Rutshuru, **Small n warning** must show its text: 26 respondents is fewer than 30.
Blank cells (for example *Rows with an error*) mean "none in this group".

Clear the slicers when done. Keep the Check page until the end: it is your proof.

## Step 10: Page template (built once, copied 3 times)

1. Add a page and name it **Overview**. In **Format page → Canvas settings**, check **16:9**.
2. **Title:** **Insert → Text box** → *North Kivu PDM: Overview*, size 20, bold, top left.
3. **Synthetic note:** **Card** with the `Synthetic note` measure. **Format → Visual →
   Callout value**: size 10, dark red. **Category label**: Off. Top right.
4. **Three slicers** in a row under the title: `coverage_by_zone[territory_name]`,
   `DimSex[Sex of head of household]`, `DimStatus[Displacement status]`.
   **Format → Visual → Slicer settings → Style → Dropdown**.

### 10a. Hide "(Blank)" in the sex and status slicers

15 households refused the interview, so their sex and status were never recorded. Power BI
lists them as "(Blank)". They stay in the data; we only hide the option.

1. Open the **Filters** pane (**View → Filters pane** if you can't see it).
2. Click the sex slicer on the page.
3. Under **Filters on this visual**, click the box *Sex of head of household is (All)*.
4. Tick **Female** and **Male**, leave **(Blank)** unticked.
5. Do the same for the status slicer (tick IDP, Returnee, Host community).

### 10b. Copy the page

Right-click the **Overview** tab → **Duplicate page**, three times. Rename the copies and their
titles: **Assistance & Satisfaction**, **Accountability & Safety**, **Data Quality**.
Check that "(Blank)" is still hidden on each copy; if not, repeat 10a there.

### 10c. Make filters apply to all pages

1. **View → Sync slicers**.
2. Click the territory slicer. In the Sync slicers panel, tick both columns (sync and visible)
   for all four pages. Repeat for the sex and status slicers.
3. **Test:** pick *Masisi* on Overview, open Data Quality: Masisi is selected there too. Clear it.

Layout used on every page:

```
┌──────────────────────────────────────────────────────────────┐
│ Page title                          SYNTHETIC DATA note       │
│ [Territory ▼] [Sex of HoH ▼] [Status ▼]                       │
├──────────┬──────────┬──────────┬──────────┬──────────────────┤
│  card    │  card    │  card    │  card    │  card            │
├──────────┴──────────┴────┬─────┴──────────┴──────────────────┤
│   main chart              │   second chart / table            │
└───────────────────────────┴──────────────────────────────────┘
```

**Tips for every visual:**
- **Card:** click an empty spot → **Card** → drag one measure. Make one card look right, then
  copy it (Ctrl+C / Ctrl+V) and swap the measure, so all cards match.
- If a card shows "0.35K": **Format → Callout value → Display units → None**.
- **Rename a field on a visual:** double-click it in the visual's field box.
- **Title:** **Format → General → Title → Text**. Every title names the indicator and the unit.

## Step 11: Page 1, Overview

| Visual | Fields | Expected (no filter) |
|---|---|---|
| 5 cards | `Targeted`, `Households reached`, `Response rate`, `Receipt rate`, `% satisfied` | 350, 277, 88.9%, 89.1%, 73.6% |
| Clustered bar chart, left half | Y-axis `coverage_by_zone[territory_name]`; X-axis `Targeted`, `Households reached`; data labels on. Title *Households targeted vs reached, by territory* | Masisi 136 / 106, Lubero 129 / 108, Beni Territoire (Oicha) 46 / 34, Rutshuru 31 / 21, Beni (Ville) 8 / 8 |
| Table, right half | From `coverage_by_zone`: `health_zone_name`, `idp_hh`, `reached_hh`, `coverage_pct`, `gap_category`. Title *IDP households and PDM coverage by health zone* | Sorted by IDP households, Masisi first with 33,749 |
| Card, small | `Small n warning` (category label off, orange) | Empty until a filter leaves < 30 households |

**Table details:**
- Rename the columns: *Health zone*, *IDP households (DTM)*, *Households reached (synthetic)*,
  *Coverage (%)*, *Gap*.
- Sort: click the *IDP households (DTM)* header until the largest is first.
- **Do not apply the % format to `coverage_pct`.** It is already a percentage: 0.142 means 0.142 %.
- Colour the gaps: right-click *Gap* in the field box → **Conditional formatting → Font colour**
  → **Rules**: `no programme` → red; **+ New rule**: `low coverage` → orange.
- Empty *Gap* cells mean "no gap".

Only the 5 territories with a programme have bars. That is correct.

**Test:** pick *Rutshuru*. The cards change and the small-n warning appears. Clear it.

## Step 12: Page 2, Assistance & Satisfaction

| Visual | Fields | Expected (no filter) |
|---|---|---|
| 4 cards | `Mean planned USD`, `Mean received USD`, `Received as % of planned`, `% received full amount` | 90.5, 88.3, 97.6%, 89.0% |
| Clustered bar chart | Y-axis `coverage_by_zone[territory_name]`; X-axis `Mean planned USD`, `Mean received USD`. Title *Mean amount planned vs received (USD), by territory* | Rutshuru 84.0 / 78.4, Beni Territoire (Oicha) 97.1 / 94.7 |
| Clustered column chart | X-axis `clean_pdm[satisfaction]`; Y-axis `Recipients`. Title *Satisfaction score (1 = not at all, 5 = very satisfied), households* | 1: 12, 2: 26, 3: 35, 4: 134, 5: 70 |
| Bar chart | Y-axis `DimStatus[Displacement status]`; X-axis `% satisfied`. Title *% satisfied (score 4-5), by displacement status* | IDP 72.6%, Returnee 76.3%, Host community 66.0% |
| Bar chart (copy of the previous one) | Y-axis `DimSex[Sex of head of household]` instead. Title *% satisfied, by sex of head of household* | Female 74.0%, Male 73.2% |
| Clustered bar chart | X-axis: the eight `Use:` measures, **Y-axis empty** (one bar per measure). Title *How households used the assistance (% of recipients)*, subtitle *Multiple answers: totals exceed 100%* | Food 67.1% highest, Other 4.0% lowest |

**Satisfaction chart:** `satisfaction` is a number, so Power BI may try to add the scores up.
In the X-axis box, click the field's arrow → **Don't summarize**, then
**Format → Visual → X-axis → Type → Categorical**. You should see 5 bars, labelled 1 to 5.

## Step 13: Page 3, Accountability & Safety

| Visual | Fields | Expected (no filter) |
|---|---|---|
| 4 cards | `% know the mechanism`, `% complained`, `% resolved`, `% pending` | 65.3%, 10.0%, 45.2%, 19.4% |
| Bar chart | Y-axis `DimSex[Sex of head of household]`; X-axis `% know the mechanism`. Title *% who know how to complain or give feedback, by sex of head of household* | Female 67.1%, Male 64.1% |
| Bar chart (copy) | Y-axis `DimStatus[Displacement status]` instead | IDP 73.2%, Returnee 61.8%, Host community 63.6% |
| Clustered bar chart | X-axis `% safe going to site`, `% safe at site`, `% safe returning from site`, Y-axis empty. Title *% who felt safe, by stage of the distribution* | 87.3%, 88.5%, 90.8% |
| Matrix | Rows `coverage_by_zone[territory_name]`; Values `% safe on all three legs`, `% know the mechanism`, `Respondents`. Title *Safety and CFM awareness by territory* | see below |
| Text box | *Safety incidents are not recorded in this survey. Respondents who report feeling unsafe are referred to the protection focal point.* | |

Matrix, expected values:

| Territory | % safe on all three legs | % know the mechanism | Respondents |
|---|---|---|---|
| Beni (Ville) | 75.0% | 87.5% | 8 |
| Beni Territoire (Oicha) | 54.5% | 66.7% | 39 |
| Lubero | 84.5% | 52.1% | 117 |
| Masisi | 68.8% | 80.2% | 121 |
| Rutshuru | 55.0% | 46.2% | 26 |

Beni (Ville) and Rutshuru have fewer than 30 respondents: say so when you present them.
Optional: right-click `% know the mechanism` in the matrix → **Conditional formatting →
Background colour** to shade low values.

## Step 14: Page 4, Data Quality

| Visual | Fields | Expected (no filter) |
|---|---|---|
| 4 cards | `Raw submissions`, `Rows with an error`, `% raw rows with an error`, `Cleaning actions` | 328, 21, 6.4%, 58 |
| Bar chart | Y-axis `cleaning_log[check]`; X-axis `Cleaning actions`. Title *Cleaning actions, by type of check* | skip_logic 40; duplicate, invalid_locality, invalid_date, out_of_range, gps_outside_north_kivu, missing_required 3 each |
| Table | `missingness_by_variable`: `variable`, `applicable`, `missing`, `pct_missing` (all **Don't summarize**), sorted by `pct_missing` largest first. Title *Missing answers among households the question applied to (%)* | distribution_date 1.1%, received_amount_usd 1.1%, locality_code 0.9% |
| Table | `cleaning_log`: `record_id`, `variable`, `action`, `reason`. Title *Cleaning log* | 58 rows |

Notes:
- The missingness table is a pre-computed summary of the whole survey: the slicers do not
  change it. Add the subtitle *All households, not filtered*.
- The cleaning-log table deliberately leaves out `old_value`: the page shows what was done and
  why, not raw answers. GPS values are never in the log.
- `skip_logic` is the largest group because one wrong answer to a filter question blanks
  several follow-up answers.

## Step 15: Finish

1. **Theme:** **View → Themes**, pick a plain one. Keep red only for gaps and errors.
2. **Every visual has a title** that names the indicator and the unit.
3. **Every page shows the synthetic note.**
4. **Hide the Check page:** right-click its tab → **Hide page**. Keep it in the file as proof
   that the formulas were checked against Python.
5. **Save** as `dashboard/north_kivu_pdm.pbix` in the repository. It contains only the
   synthetic and aggregated files listed in Step 2, no GPS.
6. **Screenshots:** one per page, saved in `dashboard/screenshots/` as `01_overview.png`,
   `02_assistance.png`, `03_accountability_safety.png`, `04_data_quality.png`.
7. Optional: **File → Export → Export to PDF** for a version people can open without Power BI.

## Final checklist

- [ ] Every number in Steps 6–9 matched
- [ ] 8 relationships, all active, all many-to-one, single direction
- [ ] `raw_pdm.csv` not loaded; no GPS anywhere in the report
- [ ] Synthetic note on every page
- [ ] Small-n warning appears for Rutshuru and Beni (Ville)
- [ ] Slicers synced across the four pages, "(Blank)" hidden
