# Power BI dashboard: step-by-step guide

Build a 4-page report (Overview, Assistance & Satisfaction, Accountability & Safety,
Data Quality) from the processed files. Every DAX measure below follows a
definition in `tools/indicators.xlsx`, and its result must equal the matching row of
`data/processed/indicator_results.csv` (step 6 shows how to check).

> Every page carries the note **"SYNTHETIC DATA, FOR DEMONSTRATION ONLY"**.
> DTM displacement figures are real. Household survey data is not.

Before you start, run the pipeline once (see README, *How to run*) so the files below exist.

---

## 1. Load the data (Home > Get data > Text/CSV)

| Table name in Power BI | File | Role |
|---|---|---|
| `clean_pdm` | `data/processed/clean_pdm.csv` | Fact table: one row per interviewed household |
| `sample_list` | `data/synthetic/sample_list.csv` | Targeted households (denominator of response rate and reach) |
| `Zones` | `data/processed/coverage_by_zone.csv` | One row per health zone: names, DTM figures, coverage, gaps |
| `cleaning_log` | `data/processed/cleaning_log.csv` | One row per cleaning action |
| `raw_index` | `data/processed/raw_submissions_index.csv` | One row per raw submission (`_uuid`, `record_id` only) |
| `missingness` | `data/processed/missingness_by_variable.csv` | % missing per variable (IND09b) |
| `indicator_results` | `data/processed/indicator_results.csv` | Reference values used to check the DAX |

**Do not load `raw_pdm.csv`.** It contains GPS coordinates. Its row count is all the
dashboard needs, and that is what `raw_index` provides.

## 2. Check data types (Transform data / Power Query)

- `clean_pdm`: `interview_date` and `distribution_date` → **Date**. `hh_size`, `satisfaction`,
  `satisfied`, `safe_all_legs`, `received_full_amount`, `use_*` → **Whole number**.
  `planned_amount_usd`, `received_amount_usd` → **Decimal number**. Everything else → **Text**.
- `sample_list`: `hh_size` → Whole number, `planned_amount_usd` → Decimal number.
- `Zones`: `idp_hh`, `returnee_hh`, `targeted_hh`, `reached_hh` → Whole number; `coverage_pct` → Decimal number.
- Empty cells must stay **null** (blank), never 0: blank means "question did not apply or was
  set to missing during cleaning". The measures below rely on this.

Close & Apply.

## 3. Add two small dimension tables (Home > Enter data)

`DimSex`:

| hoh_sex | Sex of head of household |
|---|---|
| female | Female |
| male | Male |

`DimStatus`:

| displacement_status | Displacement status |
|---|---|
| idp | IDP |
| returnee | Returnee |
| host | Host community |

## 4. Relationships (Model view)

All are many-to-one, single direction, from the dimension (one side) to the facts.

| From (many) | To (one) |
|---|---|
| `clean_pdm[health_zone]` | `Zones[adm3_pcode]` |
| `sample_list[health_zone]` | `Zones[adm3_pcode]` |
| `clean_pdm[hoh_sex]` | `DimSex[hoh_sex]` |
| `sample_list[hoh_sex]` | `DimSex[hoh_sex]` |
| `clean_pdm[displacement_status]` | `DimStatus[displacement_status]` |
| `sample_list[displacement_status]` | `DimStatus[displacement_status]` |
| `cleaning_log[record_id]` | `sample_list[record_id]` |
| `raw_index[record_id]` | `sample_list[record_id]` |

Why: slicers on `Zones[territory_name]`, `DimSex` and `DimStatus` then filter the survey
**and** the sample list at the same time, so ratios like *response rate* stay correct when
you filter. The cleaning log and raw index are reached through the sample list, so the
error rate can also be filtered by territory, sex and status.

`missingness` and `indicator_results` have no relationships (they are already aggregated).

## 5. Measures

Create an empty table to hold them (Enter data → name it `_Measures`), then add each
measure with **New measure**. Format `%` measures as Percentage, 1 decimal.

### Base counts

```dax
Respondents = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes" )

Recipients =
CALCULATE ( COUNTROWS ( clean_pdm ),
    clean_pdm[consent] = "yes", clean_pdm[received_assistance] = "yes" )

Targeted = COUNTROWS ( sample_list )
```

### IND01 Households targeted vs reached, and IND08 Response rate

```dax
Households reached = [Recipients]

% of targeted reached = DIVIDE ( [Recipients], [Targeted] )

Response rate = DIVIDE ( [Respondents], [Targeted] )
```

### IND02 Receipt rate

```dax
Receipt rate =
DIVIDE ( [Recipients],
    CALCULATE ( COUNTROWS ( clean_pdm ),
        clean_pdm[consent] = "yes", NOT ISBLANK ( clean_pdm[received_assistance] ) ) )
```

### IND03 Transfer amount received vs planned (cash, both amounts valid)

```dax
Mean received USD =
CALCULATE ( AVERAGE ( clean_pdm[received_amount_usd] ),
    clean_pdm[received_assistance] = "yes",
    NOT ISBLANK ( clean_pdm[planned_amount_usd] ),
    NOT ISBLANK ( clean_pdm[received_amount_usd] ) )

Mean planned USD =
CALCULATE ( AVERAGE ( clean_pdm[planned_amount_usd] ),
    clean_pdm[received_assistance] = "yes",
    NOT ISBLANK ( clean_pdm[planned_amount_usd] ),
    NOT ISBLANK ( clean_pdm[received_amount_usd] ) )

Received as % of planned =
CALCULATE ( DIVIDE ( SUM ( clean_pdm[received_amount_usd] ), SUM ( clean_pdm[planned_amount_usd] ) ),
    clean_pdm[received_assistance] = "yes",
    NOT ISBLANK ( clean_pdm[planned_amount_usd] ),
    NOT ISBLANK ( clean_pdm[received_amount_usd] ) )

% received full amount = AVERAGE ( clean_pdm[received_full_amount] )
```

`received_full_amount` is 1/0 and blank when either amount is missing, and `AVERAGE`
ignores blanks, so the average of a 1/0 column is directly the share of 1s.

### IND04 Satisfaction

```dax
% satisfied = AVERAGE ( clean_pdm[satisfied] )
```

### IND05 Complaints and feedback

```dax
CFM answered = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[consent] = "yes", NOT ISBLANK ( clean_pdm[knows_cfm] ) )

% know the mechanism = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[knows_cfm] = "yes" ), [CFM answered] )

Complaints = CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complained] = "yes" )

% complained = DIVIDE ( [Complaints], [CFM answered] )

% resolved = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complaint_resolved] = "yes" ), [Complaints] )

% pending = DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[complaint_resolved] = "pending" ), [Complaints] )
```

### IND06 Use of assistance (one measure per option)

```dax
Use: food = AVERAGE ( clean_pdm[use_food] )
Use: health = AVERAGE ( clean_pdm[use_health] )
Use: education = AVERAGE ( clean_pdm[use_education] )
Use: shelter/rent = AVERAGE ( clean_pdm[use_shelter_rent] )
Use: water & hygiene = AVERAGE ( clean_pdm[use_wash_hygiene] )
Use: debt = AVERAGE ( clean_pdm[use_debt] )
Use: livelihood = AVERAGE ( clean_pdm[use_livelihood] )
Use: other = AVERAGE ( clean_pdm[use_other] )
```

### IND07 Safety

```dax
% safe on all three legs = AVERAGE ( clean_pdm[safe_all_legs] )

% safe going to site =
DIVIDE ( CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_to_site] = "yes" ),
         CALCULATE ( COUNTROWS ( clean_pdm ), clean_pdm[safe_to_site] IN { "yes", "no" } ) )
```

Repeat the last measure for `safe_at_site` and `safe_from_site`. "Prefer not to answer" is
excluded from the denominator, as in the indicator definition.

### IND09 Data quality

```dax
Raw submissions = COUNTROWS ( raw_index )

Rows with an error = DISTINCTCOUNT ( cleaning_log[_uuid] )

% raw rows with an error = DIVIDE ( [Rows with an error], [Raw submissions] )

Cleaning actions = COUNTROWS ( cleaning_log )
```

### Labels used on visuals

```dax
Synthetic note = "SYNTHETIC DATA, FOR DEMONSTRATION ONLY. DTM figures: IOM DTM North Kivu R16 (May-Jul 2026)."

Small n warning = IF ( [Respondents] < 30, "Fewer than 30 households: interpret with caution", BLANK () )
```

## 6. Check the measures against Python

Put a **Card** for each measure on a blank page with no filters, and compare with the
`overall` rows of `indicator_results`:

1. Add a Table visual on `indicator_results` with `code`, `measure`, `value`.
2. Filter `disaggregation = overall`.
3. Each card must show the same number (Power BI shows 0.736 as 73.6%).

Then add a slicer on `DimSex` and compare with the `hoh_sex` rows, and the same for territory.
Any difference means a measure or a relationship is wrong: fix it before designing pages.
This check is a strong interview point: the dashboard is **verified** against an
independent calculation.

## 7. The four pages

On every page: a title, the `Synthetic note` measure in a card or text box at the top, and
three slicers (`Zones[territory_name]`, `DimSex[Sex of head of household]`,
`DimStatus[Displacement status]`). Use **Sync slicers** (View > Sync slicers) so a filter
set on one page applies to all four.

### Page 1: Overview

| Visual | Fields |
|---|---|
| Cards | `Targeted`, `Households reached`, `Response rate`, `Receipt rate`, `% satisfied` |
| Clustered bar: reach by territory | Axis `Zones[territory_name]`; values `Targeted`, `Households reached` |
| Table: coverage by health zone | `Zones[health_zone_name]`, `idp_hh`, `reached_hh`, `coverage_pct`, `gap_category`, sorted by `idp_hh` |
| Card | `Small n warning` |

### Page 2: Assistance & Satisfaction

| Visual | Fields |
|---|---|
| Cards | `Mean planned USD`, `Mean received USD`, `Received as % of planned`, `% received full amount` |
| Clustered bar | Axis `Zones[territory_name]`; values `Mean planned USD`, `Mean received USD` |
| Stacked column: satisfaction scores | Axis `clean_pdm[satisfaction]` (1-5), value `Recipients` |
| Bar: % satisfied by group | Axis `DimStatus[Displacement status]`; value `% satisfied` (duplicate for `DimSex`) |
| Bar: use of assistance | Values: the eight `Use:` measures (Power BI shows one bar per measure). Subtitle: "Multiple answers: totals exceed 100%" |

### Page 3: Accountability & Safety

| Visual | Fields |
|---|---|
| Cards | `% know the mechanism`, `% complained`, `% resolved`, `% pending` |
| Clustered bar: CFM awareness by group | Axis `DimSex[Sex of head of household]`; value `% know the mechanism` (duplicate for status) |
| Bar: safety by leg | Values `% safe going to site`, `% safe at site`, `% safe returning from site` |
| Matrix | Rows `Zones[territory_name]`; values `% safe on all three legs`, `% know the mechanism`, `Respondents` |

Text box: "Safety incidents are not recorded in this survey. Respondents who report
feeling unsafe are referred to the protection focal point."

### Page 4: Data Quality

| Visual | Fields |
|---|---|
| Cards | `Raw submissions`, `Rows with an error`, `% raw rows with an error`, `Response rate` |
| Bar: actions by check | Axis `cleaning_log[check]`; value `Cleaning actions` |
| Table: missingness | `missingness[variable]`, `applicable`, `missing`, `pct_missing`, sorted by `pct_missing` |
| Table: cleaning log | `cleaning_log[record_id]`, `variable`, `action`, `reason` |

## 8. Finish

- Theme: View > Themes. Use one accent colour and keep red only for gaps or errors.
- Check that every visual has a title and that axis titles name the indicator and the unit.
- Save as `dashboard/north_kivu_pdm.pbix`.
- Export one screenshot per page to `dashboard/screenshots/` (`01_overview.png`,
  `02_assistance.png`, `03_accountability_safety.png`, `04_data_quality.png`) for the README.
