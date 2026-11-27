"""
clean_pdm.py - Clean the raw PDM data using the questionnaire rules.

Every change is written to the cleaning log, so a reviewer can see exactly what
was changed, from what, to what, and why. Nothing is changed silently.

Checks, in order:
  1. duplicate              same record_id submitted twice -> keep the first complete one
  2. invalid_location       territory / health zone not in the DTM, or zone not in territory
  3. invalid_locality       wrong code format, not a DTM village, or village of another zone
  4. invalid_date           interview outside the PDM period; distribution before the
                            distributions started or after the interview
  5. out_of_range           hh_size, amounts, satisfaction outside the allowed range
  6. gps_outside_north_kivu GPS point not inside the North Kivu province polygon
  7. skip_logic             answer given to a question that should have been skipped
                            (e.g. consent = no but the interview continued)
  8. missing_required       required answer missing although the question applied (flag only)

Inputs : data/synthetic/raw_pdm.csv, DTM file (valid locations), COD-AB admin1 (province)
Outputs: data/processed/clean_pdm.csv, data/processed/cleaning_log.csv,
         reports/data_quality_report.md
Run:     uv run python scripts/clean_pdm.py
"""
import re

import numpy as np
import pandas as pd
import shapefile
from shapely.geometry import Point, shape

from config import (ADMIN1_SHP, DIST_START, LOCALITY_CODE_REGEX, NORTH_KIVU_PCODE, PDM_END,
                    PDM_START, PROCESSED_DIR, RANGES, RAW_DTM, REPORTS_DIR, SYNTH_DIR,
                    SYNTHETIC_LABEL)
from dtm_utils import load_locations
from pdm_form import POST_CONSENT_VARS, SURVEY, USE_OPTIONS

REQUIRED = [r["name"] for r in SURVEY if r.get("required") == "yes"]
LOG_COLS = ["record_id", "_uuid", "variable", "old_value", "new_value", "action", "reason", "check"]


# ------------------------------------------------------------------ reference data
def load_reference() -> dict:
    """Everything the checks compare against: real DTM locations + the province polygon."""
    loc = load_locations(RAW_DTM)
    reader = shapefile.Reader(str(ADMIN1_SHP), encoding="utf-8")
    province = next(shape(s.__geo_interface__) for s, r in zip(reader.shapes(), reader.records())
                    if r["adm1_pcode"] == NORTH_KIVU_PCODE)
    return {
        "territories": set(loc["adm2_pcode"]),
        "zone_territory": loc.drop_duplicates("adm3_pcode").set_index("adm3_pcode")["adm2_pcode"].to_dict(),
        "village_zone": loc.set_index("village_id")["adm3_pcode"].to_dict(),
        "territory_name": loc.drop_duplicates("adm2_pcode").set_index("adm2_pcode")["adm2_label"].str.title().to_dict(),
        "zone_name": loc.drop_duplicates("adm3_pcode").set_index("adm3_pcode")["adm3_label"].str.title().to_dict(),
        "province": province,
    }


# ------------------------------------------------------------------ log helper
class CleaningLog:
    def __init__(self):
        self.rows = []

    def add(self, df, mask, var, new_value, action, reason, check):
        """Log one entry per row in `mask`, recording the value before the change."""
        for i in df.index[mask]:
            old = df.at[i, var] if var in df.columns else ""
            self.rows.append({"record_id": df.at[i, "record_id"], "_uuid": df.at[i, "_uuid"],
                              "variable": var, "old_value": "" if pd.isna(old) else old,
                              "new_value": new_value, "action": action,
                              "reason": reason(i) if callable(reason) else reason, "check": check})

    def frame(self):
        return pd.DataFrame(self.rows, columns=LOG_COLS)


def set_missing(df, log, mask, var, reason, check):
    """Replace invalid values by missing, after logging them."""
    mask = mask & df[var].notna()
    log.add(df, mask, var, "", "set to missing", reason, check)
    df.loc[mask, var] = np.nan


# ------------------------------------------------------------------ 1. duplicates
def remove_duplicates(df, log):
    """Keep one submission per household: the first complete one (consent = yes first,
    then the earliest). The others are removed and logged."""
    df["_row"] = range(len(df))
    order = df.assign(_incomplete=df["consent"].ne("yes")).sort_values(["_incomplete", "start", "_row"])
    dup = order.duplicated("record_id", keep="first").reindex(df.index)
    kept = order[~order.duplicated("record_id", keep="first")].set_index("record_id")["_uuid"]
    log.add(df, dup, "record_id", "", "row removed",
            lambda i: f"duplicate submission; kept _uuid {kept[df.at[i, 'record_id']]}", "duplicate")
    return df[~dup].drop(columns="_row")


# ------------------------------------------------------------------ 2-3. locations
def check_locations(df, log, ref):
    set_missing(df, log, ~df["territory"].isin(ref["territories"]), "territory",
                "territory code not in DTM list", "invalid_location")
    zone_terr = df["health_zone"].map(ref["zone_territory"])
    set_missing(df, log, zone_terr.isna() | (df["territory"].notna() & (zone_terr != df["territory"])),
                "health_zone", "health zone not in DTM list or not in the selected territory",
                "invalid_location")

    code = df["locality_code"].astype("string")
    bad_format = ~code.str.match(LOCALITY_CODE_REGEX).fillna(False)
    not_dtm = ~bad_format & ~code.isin(ref["village_zone"].keys())
    wrong_zone = (~bad_format & ~not_dtm & df["health_zone"].notna()
                  & (code.map(ref["village_zone"]) != df["health_zone"]))
    set_missing(df, log, bad_format, "locality_code", "wrong format (expected 2 letters + 6 digits)",
                "invalid_locality")
    set_missing(df, log, not_dtm, "locality_code", "code is not a DTM village", "invalid_locality")
    set_missing(df, log, wrong_zone, "locality_code", "DTM village belongs to another health zone",
                "invalid_locality")


# ------------------------------------------------------------------ 4. dates
def check_dates(df, log):
    interview = pd.to_datetime(df["interview_date"], errors="coerce")
    bad = interview.isna() | (interview < pd.Timestamp(PDM_START)) | (interview > pd.Timestamp(PDM_END))
    set_missing(df, log, bad, "interview_date", f"outside PDM period {PDM_START} to {PDM_END}",
                "invalid_date")
    interview = pd.to_datetime(df["interview_date"], errors="coerce")

    dist = pd.to_datetime(df["distribution_date"], errors="coerce")
    before = dist.isna() | (dist < pd.Timestamp(DIST_START))
    after = dist > interview                     # NaT comparisons are False: only known dates
    set_missing(df, log, before, "distribution_date",
                f"unreadable or before distributions started ({DIST_START})", "invalid_date")
    set_missing(df, log, after, "distribution_date", "after the interview date", "invalid_date")


# ------------------------------------------------------------------ 5. ranges
def check_ranges(df, log):
    for var, (lo, hi) in RANGES.items():
        values = pd.to_numeric(df[var], errors="coerce")
        bad = values.isna() | (values < lo) | (values > hi)
        set_missing(df, log, bad, var, f"outside allowed range {lo}-{hi}", "out_of_range")
        df[var] = pd.to_numeric(df[var], errors="coerce")


# ------------------------------------------------------------------ 6. GPS
def check_gps(df, log, province):
    has = df["gps_latitude"].notna() & df["gps_longitude"].notna()
    inside = pd.Series(False, index=df.index)
    inside[has] = [province.contains(Point(lon, lat))
                   for lat, lon in zip(df.loc[has, "gps_latitude"], df.loc[has, "gps_longitude"])]
    outside = has & ~inside
    # Responsible data: the log must not carry coordinates, so the old value is withheld.
    df["gps"] = pd.Series("coordinates withheld (sensitive)", index=df.index).where(has)
    log.add(df, outside, "gps", "", "set to missing", "point is outside North Kivu",
            "gps_outside_north_kivu")
    df.loc[outside, ["gps_latitude", "gps_longitude"]] = np.nan
    df["gps_in_north_kivu"] = np.where(has, np.where(outside, "no", "yes"), "missing")
    df.drop(columns="gps", inplace=True)


# ------------------------------------------------------------------ 7-8. skip logic
def skip_masks(df) -> tuple:
    """For each post-consent question: (applies, does_not_apply), from the XLSForm 'relevant'.
    If the deciding answer is itself missing, the question is neither -> left untouched."""
    consent_yes, consent_no = df["consent"].eq("yes"), df["consent"].eq("no")
    rec_yes = consent_yes & df["received_assistance"].eq("yes")
    rec_no = consent_no | df["received_assistance"].eq("no")
    cash = rec_yes & df["modality"].eq("cash")
    not_cash = rec_no | df["modality"].eq("in_kind")
    uses = df["assistance_use"].fillna("").str.split()
    other = rec_yes & uses.apply(lambda u: "other" in u)
    not_other = rec_no | (df["assistance_use"].notna() & ~other)
    knows, not_knows = consent_yes & df["knows_cfm"].eq("yes"), consent_no | df["knows_cfm"].eq("no")
    compl, not_compl = knows & df["complained"].eq("yes"), not_knows | df["complained"].eq("no")

    rules = {v: (consent_yes, consent_no) for v in POST_CONSENT_VARS}
    for v in ["modality", "distribution_date", "assistance_use", "satisfaction",
              "safe_to_site", "safe_at_site", "safe_from_site"]:
        rules[v] = (rec_yes, rec_no)
    rules["planned_amount_usd"] = rules["received_amount_usd"] = (cash, not_cash)
    rules["assistance_use_other"] = (other, not_other)
    rules["complained"] = (knows, not_knows)
    rules["complaint_resolved"] = (compl, not_compl)
    return rules


def check_skip_logic(df, log):
    for var, (_, not_applicable) in skip_masks(df).items():
        reason = lambda i: ("consent = no: interview should have ended" if df.at[i, "consent"] == "no"
                            else "question should have been skipped (skip logic)")
        mask = not_applicable & df[var].notna()
        log.add(df, mask, var, "", "set to blank", reason, "skip_logic")
        df.loc[mask, var] = np.nan


def flag_missing_required(df, raw_missing, log):
    """Flag (do not change) required answers that were missing in the raw data."""
    rules = skip_masks(df)
    for var in REQUIRED:
        applies = rules[var][0] if var in rules else pd.Series(True, index=df.index)
        mask = applies & raw_missing[var]
        log.add(df, mask, var, "", "flagged (left missing)", "required answer is missing",
                "missing_required")


# ------------------------------------------------------------------ derived variables
def add_derived(df, ref):
    """Columns that make the dashboard simpler (each one is a plain rule)."""
    df["territory_name"] = df["territory"].map(ref["territory_name"])
    df["health_zone_name"] = df["health_zone"].map(ref["zone_name"])
    uses = df["assistance_use"].str.split()
    for u in USE_OPTIONS:
        df[f"use_{u}"] = uses.apply(lambda x: int(u in x) if isinstance(x, list) else pd.NA).astype("Int64")
    df["satisfied"] = (df["satisfaction"] >= 4).astype("Int64").where(df["satisfaction"].notna())
    legs = df[["safe_to_site", "safe_at_site", "safe_from_site"]]
    valid = legs.isin(["yes", "no"]).all(axis=1)                # 'pnta' / missing -> excluded
    df["safe_all_legs"] = legs.eq("yes").all(axis=1).astype("Int64").where(valid)
    both = df["planned_amount_usd"].notna() & df["received_amount_usd"].notna()
    df["received_full_amount"] = (df["received_amount_usd"] >= df["planned_amount_usd"]).astype("Int64").where(both)
    for col in ["hh_size", "satisfaction"]:
        df[col] = df[col].astype("Int64")
    return df


# ------------------------------------------------------------------ main pipeline
def clean(raw: pd.DataFrame, ref: dict):
    """Run all checks. Returns (clean dataframe, cleaning log dataframe)."""
    df = raw.copy()
    log = CleaningLog()
    df = remove_duplicates(df, log)
    raw_missing = df.isna()                       # what was missing BEFORE cleaning
    check_locations(df, log, ref)
    check_dates(df, log)
    check_ranges(df, log)
    check_gps(df, log, ref["province"])
    check_skip_logic(df, log)
    flag_missing_required(df, raw_missing, log)
    df = add_derived(df, ref)
    # Responsible data: GPS is used only for the check above, never shared.
    df = df.drop(columns=["gps_latitude", "gps_longitude"])
    return df.reset_index(drop=True), log.frame()


# ------------------------------------------------------------------ report
def missing_table(df) -> pd.DataFrame:
    """% missing per variable, among records where the question applies."""
    rules = skip_masks(df)
    rows = []
    for var in ["interview_date", "territory", "health_zone", "locality_code"] + POST_CONSENT_VARS:
        applies = rules[var][0] if var in rules else pd.Series(True, index=df.index)
        n = int(applies.sum())
        m = int((applies & df[var].isna()).sum())
        rows.append({"variable": var, "applicable": n, "missing": m,
                     "pct_missing": round(100 * m / n, 1) if n else 0.0})
    return pd.DataFrame(rows)


def write_report(raw, clean_df, log, sample, path):
    n_raw, n_clean = len(raw), len(clean_df)
    consented = int(clean_df["consent"].eq("yes").sum())
    by_check = (log.groupby("check").agg(entries=("check", "size"), rows=("_uuid", "nunique"))
                .reset_index().sort_values("entries", ascending=False))
    miss = missing_table(clean_df)
    lines = [
        "# Data quality report: North Kivu PDM",
        "", f"> **{SYNTHETIC_LABEL}.** Generated by `scripts/clean_pdm.py`. Do not edit by hand.", "",
        "## Rows", "",
        "| | count |", "|---|---|",
        f"| Households on the sample list (targeted) | {len(sample)} |",
        f"| Rows in `raw_pdm.csv` | {n_raw} |",
        f"| Rows removed (duplicates) | {n_raw - n_clean} |",
        f"| Rows in `clean_pdm.csv` | {n_clean} |",
        f"| of which consent = yes | {consented} |",
        f"| of which consent = no | {n_clean - consented} |",
        "", "## Response rate", "",
        f"{consented} consented interviews / {len(sample)} households targeted = "
        f"**{100 * consented / len(sample):.1f}%**. Households not found have no submission.",
        "", "## Issues found by check", "",
        f"{log['_uuid'].nunique()} of {n_raw} raw rows ({100 * log['_uuid'].nunique() / n_raw:.1f}%) "
        f"have at least one entry in `cleaning_log.csv` ({len(log)} entries in total).", "",
        "| check | log entries | rows affected |", "|---|---|---|",
        *[f"| {r.check} | {r.entries} | {r.rows} |" for r in by_check.itertuples()],
        "", "## Missing values after cleaning (where the question applies)", "",
        "| variable | applicable | missing | % missing |", "|---|---|---|---|",
        *[f"| {r.variable} | {r.applicable} | {r.missing} | {r.pct_missing} |" for r in miss.itertuples()],
        "", "## Responsible data", "",
        "- GPS coordinates were used only to check that interviews took place in North Kivu, then "
        "removed. `clean_pdm.csv` keeps only the result of the check (`gps_in_north_kivu`).",
        "- No names or contact details are collected. Households are identified by a pseudonymous `record_id`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_raw(path) -> pd.DataFrame:
    """Read the raw export; whole-number questions as integers (4, not 4.0)."""
    return pd.read_csv(path, dtype={"hh_size": "Int64", "satisfaction": "Int64"})


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    raw = read_raw(SYNTH_DIR / "raw_pdm.csv")
    sample = pd.read_csv(SYNTH_DIR / "sample_list.csv")
    clean_df, log = clean(raw, load_reference())
    clean_df.to_csv(PROCESSED_DIR / "clean_pdm.csv", index=False)
    log.to_csv(PROCESSED_DIR / "cleaning_log.csv", index=False)
    write_report(raw, clean_df, log, sample, REPORTS_DIR / "data_quality_report.md")
    print(f"raw {len(raw)} rows -> clean {len(clean_df)} rows; {len(log)} log entries")
    print(log["check"].value_counts().to_string())


if __name__ == "__main__":
    main()
