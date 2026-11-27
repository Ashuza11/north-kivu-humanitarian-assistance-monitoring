# Raw data sources

Raw files are **not committed** to the repository. Download them from the links below
into the folders shown. They are used exactly as published: never edited by hand.

| Folder | File | Dataset | Publisher | Round / version | Licence | Downloaded |
|---|---|---|---|---|---|---|
| `dtm/` | `dtm_nordkivu_R16_jul2026.xlsx` (original name `2026_08_13_iom_dtm_drc_mt_bla_nordkivu_jul2026_public_vf.xlsx`) | [DRC Displacement Data - North Kivu Province - Baseline Assessment [IOM DTM]](https://data.humdata.org/dataset/drc-displacement-data-north-kivu-province-baseline-assessment-iom-dtm) | International Organization for Migration (IOM), Displacement Tracking Matrix | Round 16, data collected 27 May - 2 Jul 2026, published on HDX 18 Aug 2026 | HDX "Other" (IOM DTM terms of use) | 2026-11-27 |
| `boundaries/cod_ab/` | `cod_admin_boundaries.shp.zip` (we use `cod_admin1`, `cod_admin2`, `cod_admin3`) | [Democratic Republic of the Congo - Subnational Administrative Boundaries (COD-AB)](https://data.humdata.org/dataset/cod-ab-cod) | OCHA / Référentiel Géographique Commun (RGC) | HDX resource updated 16 Apr 2026; features `valid_on` 2019-09-11, `v01` | CC BY-IGO | 2026-11-27 |

## How the files fit together (checked by code, not assumed)

- DTM sheet `LOCATIONS` = one row per assessed village (6,797 rows in R16), with
  territory (`adm2`), health zone (`adm3`), health area (`adm4`) pcodes.
- COD-AB `admin3` = **health zones** (519 nationally, 34 in North Kivu). Its `adm3_pcode`
  (e.g. `CD610701`) matches the DTM health-zone pcode exactly for all 34 zones,
  so the join is on pcode, with no name matching needed.
- DTM total IDP households (224,987) = IDPs in host families (`LOCATIONS`, 183,722)
  + IDPs in CCCM sites (19,208) + IDPs in non-CCCM sites (22,057). `process_dtm.py`
  re-checks this every time it runs.

## Citations

- IOM DTM (2026). *DRC - North Kivu Province - Baseline Assessment, Round 16 (May-July 2026).*
  International Organization for Migration, Displacement Tracking Matrix. Retrieved from HDX.
- OCHA / RGC (2026). *Democratic Republic of the Congo - Subnational Administrative Boundaries (COD-AB).*
  Retrieved from HDX. Licence CC BY-IGO.
