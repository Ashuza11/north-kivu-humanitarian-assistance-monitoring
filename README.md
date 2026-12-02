# North Kivu Humanitarian Assistance Monitoring

An end-to-end **information management and MEAL workflow** for a post-distribution
monitoring (PDM) exercise in North Kivu, Democratic Republic of the Congo: from
questionnaire design to data cleaning, coverage analysis against IOM DTM
displacement figures, a Power BI dashboard, a QGIS map and a learning product.

> **Synthetic data notice.** All household-level data in this repository is
> **synthetic, generated for demonstration only**. No real beneficiary data was
> collected or used. Displacement figures and administrative boundaries are real
> public datasets, cited below.

---

## Purpose

This project shows how a humanitarian information management officer turns a
distribution into evidence that can be checked and used for decisions:

- **Design** a trilingual (English, French, Congolese Swahili) PDM questionnaire in XLSForm format, with explicit constraints and skip logic.
- **Generate** a realistic PDM dataset whose locations follow real displacement patterns, then **inject known errors**.
- **Clean** the data against the questionnaire rules, with a full cleaning log and tests showing that every injected error is caught.
- **Analyse** programme coverage against IOM DTM displacement figures by health zone.
- **Report** through an indicator reference sheet, a dashboard, a map that uses aggregated data only, and a short learning product.

## Workflow

```mermaid
flowchart LR
    subgraph SRC["Real public data"]
        DTM[IOM DTM Baseline<br/>North Kivu, Round 16]
        CODAB[COD-AB boundaries<br/>territories and health zones]
    end
    subgraph TOOLS["Design tools"]
        Q[questionnaire.xlsx<br/>XLSForm, EN/FR/SW]
        DD[data_dictionary.xlsx]
        IND[indicators.xlsx]
    end
    DTM -->|location choices| Q
    Q --> DD
    DTM -->|weights locations| GEN[generate_pdm.py<br/>synthetic PDM + injected errors]
    Q -->|rules| GEN
    GEN --> RAW[(raw_pdm.csv)]
    RAW --> CLEAN[clean_pdm.py<br/>+ pytest]
    Q -->|rules| CLEAN
    CLEAN --> CLN[(clean_pdm.csv<br/>cleaning_log.csv<br/>data_quality_report.md)]
    DTM --> PROC[process_dtm.py]
    CLN --> PROC
    PROC --> COV[(coverage_by_zone.csv)]
    CLN --> PBI[Power BI dashboard]
    IND --> PBI
    COV --> QGIS[QGIS map<br/>aggregated only]
    CODAB --> QGIS
    PBI --> LP[Learning product]
    QGIS --> LP
```

## Repository structure

```
├── data/
│   ├── raw/                 # downloaded public data (not committed, see SOURCES.md)
│   ├── synthetic/           # generated PDM data and injected-error log
│   └── processed/           # cleaned data, cleaning log, coverage tables
├── docs/
│   └── dtm_columns.md       # generated description of the real DTM file
├── scripts/
│   ├── config.py            # paths, rules and every synthetic-data assumption
│   ├── pdm_form.py          # the questionnaire, defined once
│   ├── indicator_defs.py    # indicator definitions, defined once
│   ├── 00_inspect_dtm.py    # inspects the DTM file before any processing
│   └── build_tools.py       # writes the three Excel tools
├── tools/
│   ├── questionnaire.xlsx   # survey, choices, settings, rules in plain language
│   ├── data_dictionary.xlsx
│   └── indicators.xlsx
├── tests/                   # pytest checks for the cleaning rules
├── reports/                 # data quality report, learning product
├── dashboard/               # Power BI step-by-step guide (README) and screenshots
└── gis/                     # QGIS step-by-step guide (README) and exported maps
```

## Data sources

| Dataset | Publisher | Version used | Use in this project | Licence |
|---|---|---|---|---|
| [DRC – North Kivu Province – Baseline Assessment](https://data.humdata.org/dataset/drc-displacement-data-north-kivu-province-baseline-assessment-iom-dtm) | IOM Displacement Tracking Matrix | Round 16, collected 27 May – 2 Jul 2026 | IDP and returnee households by village, health zone and territory; weights for the synthetic sample; coverage denominators | IOM DTM terms (HDX "Other") |
| [DRC – Subnational Administrative Boundaries (COD-AB)](https://data.humdata.org/dataset/cod-ab-cod) | OCHA / Référentiel Géographique Commun | HDX release of 16 Apr 2026 | Province, territory and health-zone polygons for mapping and for the GPS check | CC BY-IGO |

Full details and download links: [`data/raw/SOURCES.md`](data/raw/SOURCES.md).

**Checks run on the real data, not assumed:**

- The DTM file has 6,797 assessed villages across 9 territories and 34 health zones.
- Total IDP households (224,987) = IDPs in host families (183,722) + IDPs in CCCM sites (19,208) + IDPs in non-CCCM sites (22,057). These come from three separate sheets, and the processing script re-checks the sum every time it runs.
- COD-AB `admin3` (health zones) pcodes match all 34 DTM health-zone pcodes exactly, so map joins are done on pcode, not on names.
- All 6,797 DTM village codes follow the pattern `^[A-Z]{2}[0-9]{6}$`, which is the questionnaire's locality-code rule.

**Citations**

- IOM DTM (2026). *Democratic Republic of the Congo – North Kivu Province – Baseline Assessment, Round 16 (May–July 2026).* International Organization for Migration. Humanitarian Data Exchange.
- OCHA & Référentiel Géographique Commun (2026). *Democratic Republic of the Congo – Subnational Administrative Boundaries.* Humanitarian Data Exchange. CC BY-IGO.
- Translators without Borders / CLEAR Global (2021). *TWB Glossary for the Democratic Republic of Congo* (French, English, Congolese Swahili and other languages). https://glossaries.clearglobal.org/drc/ — reference for the Swahili (swc) questionnaire terms.

## Responsible data choices

- **No personal data.** The questionnaire collects no names, phone numbers or ID numbers. Households are identified by a pseudonymous `record_id`, and enumerators by a code.
- **Synthetic household data.** Every household record is generated with a fixed random seed and labelled as synthetic in file headers, charts and maps.
- **Location handled with care.** GPS is used only as a data-quality check (is the point inside North Kivu?) and is removed from every shared output. Maps show aggregates by health zone, never household points.
- **Protection-sensitive questions kept minimal.** The safety module records only whether respondents felt safe. No incident details are collected: they should be referred to a protection focal point, not stored in a monitoring dataset.
- **Sources cited and raw data untouched.** Public datasets are used as published. They are not redistributed in this repository and are referenced with links and versions.

## How to run

Requires [uv](https://docs.astral.sh/uv/) and Python 3.10.

```bash
# 1. Install the pinned environment
uv sync

# 2. Download the raw data into data/raw/ (links in data/raw/SOURCES.md)

# 3. Inspect the DTM file and regenerate docs/dtm_columns.md
uv run python scripts/00_inspect_dtm.py data/raw/dtm/dtm_nordkivu_R16_jul2026.xlsx

# 4. Build the questionnaire, data dictionary and indicator sheet
uv run python scripts/build_tools.py

# 5. Optional: check that the questionnaire is a valid XLSForm
uv run xls2xform --skip_validate tools/questionnaire.xlsx questionnaire.xml

# 6. Generate the synthetic PDM data (same seed -> same files every run)
uv run python scripts/generate_pdm.py

# 7. Clean the data: writes clean_pdm.csv, cleaning_log.csv, data_quality_report.md
uv run python scripts/clean_pdm.py

# 8. Displacement by health zone (cross-checked against DTM totals) + PDM coverage and gaps
uv run python scripts/process_dtm.py

# 9. Calculate every indicator, overall and by territory, sex of head of household and status
uv run python scripts/compute_indicators.py

# 10. Run the tests: injected errors caught, nothing else changed, totals reconcile
uv run pytest -v
```

The Power BI dashboard has been built from these outputs. Use its step-by-step guide to
reproduce or refresh it, and use the QGIS guide to build the map:

- Power BI: [`dashboard/README.md`](dashboard/README.md). The completed four-page design is
  shown below, and its headline formulas are checked against `indicator_results.csv`.
- QGIS: [`gis/README.md`](gis/README.md). Health-zone totals only, no household points.

## Power BI dashboard

The report has four pages with shared territory, sex-of-household-head and displacement-status
filters. Every page clearly labels household results as synthetic and identifies the real IOM DTM
source used for displacement figures.

### Overview

![Power BI overview: programme reach, response, receipt, satisfaction and coverage](dashboard/screenshots/01_overview.png)

### Assistance and satisfaction

![Power BI assistance and satisfaction: transfer values, satisfaction and use](dashboard/screenshots/02_assistance.png)

### Accountability and safety

![Power BI accountability and safety: complaints mechanism and distribution safety](dashboard/screenshots/03_accountability_safety.png)

### Data quality

![Power BI data quality: error rates, cleaning actions, missingness and audit log](dashboard/screenshots/04_data_quality.png)

The QGIS displacement and coverage map remains a separate deliverable to be built from
`data/processed/coverage_by_zone.csv` using the instructions in [`gis/README.md`](gis/README.md).

## Limitations

- **Synthetic monitoring data.** PDM results show how the workflow operates. They describe no real programme and must not be used for decisions.
- **Point-in-time displacement figures.** DTM Round 16 shows the situation in May–July 2026. Displacement in North Kivu changes quickly, and coverage figures are only as current as that round.
- **DTM scope.** DTM counts IDPs and returnees, not host communities. The share of host households in the synthetic sample is an assumption, documented in `scripts/config.py`.
- **Boundary vintage.** COD-AB health-zone features are dated 2019-09-11 (`v01`). Any later boundary changes are not reflected.
- **Sample-based coverage.** Coverage is computed from a PDM sample of about 350 households, so it is an illustration of the method, not an estimate of real programme reach.

## Author

**Muhigiri Ashuza Albin**, information management and MEAL portfolio project, 2026.
