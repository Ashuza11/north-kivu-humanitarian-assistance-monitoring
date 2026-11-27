"""
build_tools.py - Writes the three Excel tools from the Python definitions:

  tools/questionnaire.xlsx    XLSForm-style: survey, choices, settings + a plain-language sheet
  tools/data_dictionary.xlsx  one row per variable: type, labels, allowed values, rules
  tools/indicators.xlsx       indicator reference sheet

Territory and health-zone choices come from the real DTM file (pcodes), so the
questionnaire can only offer locations that exist in the DTM.

Run:  uv run python scripts/build_tools.py
"""
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from config import RANGES, RAW_DTM, TOOLS_DIR
from indicator_defs import INDICATORS
from pdm_form import CHOICE_COLS, CHOICES, EN, FR, LANGS, SURVEY, SW

XLSFORM_COLS = (["type", "name"] + [f"label::{lang}" for lang in LANGS]
                + ["required", "relevant", "constraint"]
                + [f"constraint_message::{lang}" for lang in LANGS]
                + ["choice_filter", "appearance", "calculation"])


def dtm_location_choices() -> pd.DataFrame:
    """Territory and health-zone choice lists from the DTM LOCATIONS sheet."""
    loc = pd.read_excel(RAW_DTM, sheet_name="LOCATIONS",
                        usecols=["m0304_meta_adm2_pcode", "m0304_meta_adm2_label",
                                 "m0305_meta_adm3_pcode", "m0305_meta_adm3_label"])
    loc.columns = ["adm2_pcode", "adm2_label", "adm3_pcode", "adm3_label"]
    terr = loc.drop_duplicates("adm2_pcode").sort_values("adm2_pcode")
    hz = loc.drop_duplicates("adm3_pcode").sort_values("adm3_pcode")
    # Place names are the same in every language.
    rows = [("territory", r.adm2_pcode, *[r.adm2_label.title()] * len(LANGS), "")
            for r in terr.itertuples()]
    rows += [("health_zone", r.adm3_pcode, *[r.adm3_label.title()] * len(LANGS), r.adm2_pcode)
             for r in hz.itertuples()]
    return pd.DataFrame(rows, columns=CHOICE_COLS + ["territory"])


def style(path, widths=None, wrap=True):
    """Bold coloured header, frozen first row, sensible column widths."""
    wb = load_workbook(path)
    for ws in wb.worksheets:
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E79")
        ws.freeze_panes = "A2"
        for col in ws.columns:
            letter = col[0].column_letter
            longest = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[letter].width = min(max(10, longest + 2), (widths or 60))
            if wrap:
                for c in col[1:]:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(path)


def build_questionnaire(loc_choices: pd.DataFrame) -> None:
    survey = pd.DataFrame(SURVEY).reindex(columns=XLSFORM_COLS).fillna("")
    static = pd.DataFrame(CHOICES, columns=CHOICE_COLS)
    choices = pd.concat([static, loc_choices], ignore_index=True).fillna("")
    settings = pd.DataFrame([{"form_title": "North Kivu PDM - Post-Distribution Monitoring",
                              "form_id": "nk_pdm_2026", "version": "2026-11-27",
                              "default_language": EN}])
    rules = pd.DataFrame(SURVEY)[["name", f"label::{EN}", "rule_plain"]]
    rules = rules[rules["rule_plain"] != ""].rename(
        columns={"name": "question", f"label::{EN}": "label", "rule_plain": "rule (plain language)"})
    path = TOOLS_DIR / "questionnaire.xlsx"
    with pd.ExcelWriter(path) as xw:
        survey.to_excel(xw, sheet_name="survey", index=False)
        choices.to_excel(xw, sheet_name="choices", index=False)
        settings.to_excel(xw, sheet_name="settings", index=False)
        rules.to_excel(xw, sheet_name="rules_plain_language", index=False)
    style(path, widths=50)
    print(f"Saved {path}  ({len(survey)} survey rows, {len(choices)} choices)")


def allowed_values(row: dict, choices: pd.DataFrame) -> str:
    """Readable list of allowed values / range for the data dictionary."""
    t = row["type"]
    if t.startswith(("select_one", "select_multiple")):
        lst = t.split()[1]
        vals = choices[choices.list_name == lst]
        if len(vals) > 12:
            return f"{len(vals)} pcodes from the DTM (see choices sheet, list '{lst}')"
        return "; ".join(f"{n} = {l}" for n, l in zip(vals["name"], vals[f"label::{EN}"]))
    if row["name"] in RANGES:
        lo, hi = RANGES[row["name"]]
        return f"{lo} to {hi}"
    return {"date": "YYYY-MM-DD", "geopoint": "latitude longitude (decimal degrees)",
            "text": "free text / code", "start": "timestamp", "end": "timestamp"}.get(t, "")


def build_data_dictionary(loc_choices: pd.DataFrame) -> None:
    static = pd.DataFrame(CHOICES, columns=CHOICE_COLS)
    choices = pd.concat([static, loc_choices], ignore_index=True)
    rows = []
    for r in SURVEY:
        if r["type"] in ("begin_group", "end_group", "note"):
            continue
        sensitive = {"gps": "Sensitive location - QC only, dropped from shared outputs",
                     "assistance_use_other": "Free text - review for personal details",
                     "record_id": "Pseudonymous ID (no link to names in this project)",
                     "enumerator_id": "Staff code"}.get(r["name"], "No")
        rows.append({
            "variable": r["name"], "module": r["module"],
            "type": r["type"].split()[0],
            "choice_list": r["type"].split()[1] if " " in r["type"] else "",
            "label_en": r[f"label::{EN}"], "label_fr": r[f"label::{FR}"],
            "label_sw": r[f"label::{SW}"],
            "allowed_values": allowed_values(r, choices),
            "required": r.get("required", ""),
            "rule_plain_language": r["rule_plain"],
            "cleaning_check": r["cleaning_check"],
            "data_sensitivity": sensitive,
        })
    path = TOOLS_DIR / "data_dictionary.xlsx"
    pd.DataFrame(rows).to_excel(path, index=False, sheet_name="data_dictionary")
    style(path)
    print(f"Saved {path}  ({len(rows)} variables)")


def build_indicators() -> None:
    cols = ["code", "name", "definition", "formula", "numerator", "denominator",
            "disaggregation", "unit", "source", "frequency"]
    path = TOOLS_DIR / "indicators.xlsx"
    pd.DataFrame(INDICATORS)[cols].to_excel(path, index=False, sheet_name="indicators")
    style(path)
    print(f"Saved {path}  ({len(INDICATORS)} indicators)")


if __name__ == "__main__":
    TOOLS_DIR.mkdir(exist_ok=True)
    loc = dtm_location_choices()
    build_questionnaire(loc)
    build_data_dictionary(loc)
    build_indicators()
