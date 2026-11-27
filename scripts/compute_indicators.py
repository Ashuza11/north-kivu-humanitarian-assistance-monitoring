"""
compute_indicators.py - Calculate every indicator in indicator_defs.py from the clean data.

Each indicator is calculated overall and disaggregated by territory, sex of the
head of household and displacement status. Every result row keeps its numerator
and denominator, so anyone can recompute the % by hand, and the Power BI DAX
measures can be checked against this file.

Inputs : data/synthetic/sample_list.csv, data/processed/clean_pdm.csv,
         data/processed/cleaning_log.csv, data/synthetic/raw_pdm.csv (only _uuid, record_id)
Outputs: data/processed/indicator_results.csv      long table: one row per indicator x group
         data/processed/missingness_by_variable.csv  IND09b, for the Data Quality page
         data/processed/raw_submissions_index.csv    _uuid + record_id only (no answers, no GPS),
                                                     the denominator of IND09a in Power BI
Run:     uv run python scripts/compute_indicators.py
"""
import pandas as pd

from clean_pdm import missing_table
from config import PROCESSED_DIR, SYNTH_DIR, SYNTHETIC_LABEL
from indicator_defs import INDICATORS
from pdm_form import USE_OPTIONS

SMALL_N = 30          # denominators below this are flagged: too few households to compare groups
DISAGGREGATIONS = {"overall": None, "territory": "territory_name",
                   "hoh_sex": "hoh_sex", "displacement_status": "displacement_status"}
NAMES = {i["code"]: i["name"] for i in INDICATORS}


def load():
    zones = pd.read_csv(PROCESSED_DIR / "coverage_by_zone.csv")
    terr_of_zone = zones.set_index("adm3_pcode")["territory_name"]
    sample = pd.read_csv(SYNTH_DIR / "sample_list.csv")
    clean = pd.read_csv(PROCESSED_DIR / "clean_pdm.csv")
    log = pd.read_csv(PROCESSED_DIR / "cleaning_log.csv")
    raw_index = pd.read_csv(SYNTH_DIR / "raw_pdm.csv", usecols=["_uuid", "record_id"])
    # Territory always taken from the health zone, the same way the Power BI model does it
    for df in (sample, clean):
        df["territory_name"] = df["health_zone"].map(terr_of_zone)
    # Raw rows and log entries are disaggregated by the household's sample-list profile
    profile = sample.set_index("record_id")[["territory_name", "hoh_sex", "displacement_status"]]
    raw_index = raw_index.join(profile, on="record_id")
    log = log.join(profile, on="record_id")
    return sample, clean, log, raw_index


def ratio(num, den):
    return round(100 * num / den, 1) if den else None


# ------------------------------------------------------------------ indicator formulas
# Each function gets the data for ONE group and returns rows of
# (code, measure, numerator, denominator, value, unit[, households]).
# 'households' = how many households the result is based on (used for the small-n flag);
# it is only given when the denominator is not a household count (e.g. a sum of USD).
def survey_indicators(c: pd.DataFrame) -> list:
    resp = c[c["consent"] == "yes"]
    rec = resp[resp["received_assistance"] == "yes"]
    rows = []

    n_rec, n_ans = len(rec), int(resp["received_assistance"].notna().sum())
    rows.append(("IND02", "receipt rate", n_rec, n_ans, ratio(n_rec, n_ans), "%"))

    both = rec[rec["planned_amount_usd"].notna() & rec["received_amount_usd"].notna()]
    s_rec, s_plan, n = both["received_amount_usd"].sum(), both["planned_amount_usd"].sum(), len(both)
    rows += [("IND03", "mean received (USD)", s_rec, n, round(s_rec / n, 1) if n else None, "USD"),
             ("IND03", "mean planned (USD)", s_plan, n, round(s_plan / n, 1) if n else None, "USD"),
             ("IND03", "received as % of planned", s_rec, s_plan, ratio(s_rec, s_plan), "%", n),
             ("IND03", "% received full amount", int(both["received_full_amount"].sum()), n,
              ratio(both["received_full_amount"].sum(), n), "%")]

    sat = rec["satisfied"].dropna()
    rows.append(("IND04", "% satisfied (4-5)", int(sat.sum()), len(sat), ratio(sat.sum(), len(sat)), "%"))

    knows = resp[resp["knows_cfm"].notna()]
    k = int((knows["knows_cfm"] == "yes").sum())
    comp = int((knows["complained"] == "yes").sum())
    resolved = knows.loc[knows["complained"] == "yes", "complaint_resolved"]
    rows += [("IND05a", "% know the mechanism", k, len(knows), ratio(k, len(knows)), "%"),
             ("IND05b", "% complained", comp, len(knows), ratio(comp, len(knows)), "%"),
             ("IND05c", "% resolved", int((resolved == "yes").sum()), comp,
              ratio((resolved == "yes").sum(), comp), "%"),
             ("IND05c", "% pending", int((resolved == "pending").sum()), comp,
              ratio((resolved == "pending").sum(), comp), "%")]

    users = rec[rec["assistance_use"].notna()]
    for u in USE_OPTIONS:
        x = int(users[f"use_{u}"].sum())
        rows.append(("IND06", f"use: {u}", x, len(users), ratio(x, len(users)), "%"))

    safe = rec["safe_all_legs"].dropna()
    rows.append(("IND07", "% safe on all three legs", int(safe.sum()), len(safe), ratio(safe.sum(), len(safe)), "%"))
    return rows


def sample_indicators(s: pd.DataFrame, c: pd.DataFrame) -> list:
    """IND01 and IND08: numerator from the survey, denominator = households on the sample list."""
    resp = c[c["consent"] == "yes"]
    reached = int((resp["received_assistance"] == "yes").sum())
    return [("IND01", "households targeted", len(s), None, len(s), "households"),
            ("IND01", "households reached", reached, None, reached, "households"),
            ("IND01", "% of targeted reached", reached, len(s), ratio(reached, len(s)), "%"),
            ("IND08", "response rate", len(resp), len(s), ratio(len(resp), len(s)), "%")]


def quality_indicators(raw_index: pd.DataFrame, log: pd.DataFrame) -> list:
    rows_err = log["_uuid"].nunique()
    return [("IND09a", "% raw rows with at least one error", rows_err, len(raw_index),
             ratio(rows_err, len(raw_index)), "%")]


# ------------------------------------------------------------------ disaggregation loop
def compute_all(sample, clean, log, raw_index) -> pd.DataFrame:
    out = []
    for dis, col in DISAGGREGATIONS.items():
        groups = [("all", None)] if col is None else [(g, g) for g in sorted(sample[col].dropna().unique())]
        for label, value in groups:
            pick = (lambda df: df) if col is None else (lambda df: df[df[col] == value])
            rows = (sample_indicators(pick(sample), pick(clean)) + survey_indicators(pick(clean))
                    + quality_indicators(pick(raw_index), pick(log)))
            for code, measure, num, den, val, unit, *hh in rows:
                n_hh = hh[0] if hh else den
                out.append({"code": code, "indicator": NAMES[code], "measure": measure,
                            "disaggregation": dis, "group": label, "numerator": num,
                            "denominator": den, "value": val, "unit": unit, "households": n_hh,
                            "small_n_flag": "yes" if n_hh is not None and unit != "households"
                                            and n_hh < SMALL_N else ""})
    res = pd.DataFrame(out)
    res.insert(0, "data_note", SYNTHETIC_LABEL)
    return res


def main():
    sample, clean, log, raw_index = load()
    res = compute_all(sample, clean, log, raw_index)
    res.to_csv(PROCESSED_DIR / "indicator_results.csv", index=False)

    miss = missing_table(clean)
    miss.insert(0, "data_note", SYNTHETIC_LABEL)
    miss.to_csv(PROCESSED_DIR / "missingness_by_variable.csv", index=False)
    raw_index[["_uuid", "record_id"]].to_csv(PROCESSED_DIR / "raw_submissions_index.csv", index=False)

    overall = res[res["disaggregation"] == "overall"]
    print(overall[["code", "measure", "numerator", "denominator", "value", "unit"]].to_string(index=False))
    print(f"\n{len(res)} result rows; {int((res.small_n_flag == 'yes').sum())} flagged small n (<{SMALL_N})")


if __name__ == "__main__":
    main()
