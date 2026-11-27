"""
dtm_utils.py - Read the DTM file without hard-coding exact column names.

DTM column names change between rounds (e.g. 'm0305_meta_adm3_pcode' may get a
new prefix). We therefore look columns up by a PATTERN that describes their
meaning, and stop with a clear message if a pattern is not found. The patterns
were chosen after reading docs/dtm_columns.md (output of 00_inspect_dtm.py).
"""
import re

import pandas as pd

# our short name -> regex matched against the DTM column name (case-insensitive)
LOCATION_COLS = {
    "adm2_pcode": r"adm2_pcode$",
    "adm2_label": r"adm2_label$",
    "adm3_pcode": r"adm3_pcode$",
    "adm3_label": r"adm3_label$",
    "village_id": r"site_id",
    "village_name": r"site_name$",
    "idp_hh": r"num_idp_hh$",          # IDPs living with host families
    "idp_ind": r"num_idp_ind$",
    "ret_hh": r"num_return_idp_hh$",   # returnees (arrived in previous 18 months)
    "ret_ind": r"num_return_idp_ind$",
}
SITE_COLS = {
    "adm3_pcode": r"^CODE ZONE DE SANTE",
    "site_hh": r"^MENAGES",            # households living in the site
    "site_ind": r"^INDIVIDUS",
}
# DTM's own summary per health zone. The sheet repeats every column for the
# previous round with a '.1' suffix, so the patterns end with $ to pick the current round.
OVERVIEW_COLS = {
    "adm3_pcode": r"^Pcode ZS$",
    "idp_hh": r"^Total IDPs \(households\)$",
    "ret_hh": r"^IDP returnees .*households\)$",
}


def find_col(columns, pattern: str, sheet: str) -> str:
    """Return the single column matching `pattern`, or stop with a clear error."""
    hits = [c for c in columns if re.search(pattern, str(c).strip(), re.IGNORECASE)]
    if len(hits) != 1:
        raise ValueError(f"Sheet '{sheet}': expected 1 column matching /{pattern}/, found {hits}. "
                         "Re-run 00_inspect_dtm.py and update the pattern in dtm_utils.py.")
    return hits[0]


def _select(df: pd.DataFrame, patterns: dict, sheet: str) -> pd.DataFrame:
    """Keep only the columns we need, renamed to our short names."""
    mapping = {find_col(df.columns, pat, sheet): name for name, pat in patterns.items()}
    return df[list(mapping)].rename(columns=mapping)


def load_locations(path) -> pd.DataFrame:
    """One row per DTM-assessed village (IDPs in host families + returnees)."""
    sheet = find_col(pd.ExcelFile(path).sheet_names, r"^LOCATIONS$", "workbook")
    df = _select(pd.read_excel(path, sheet_name=sheet), LOCATION_COLS, sheet)
    for c in ["idp_hh", "idp_ind", "ret_hh", "ret_ind"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    return df


def load_sites(path) -> pd.DataFrame:
    """IDPs living in displacement sites / collective centres (CCCM and non-CCCM sheets)."""
    sheets = [s for s in pd.ExcelFile(path).sheet_names if re.match(r"^Sites.*CCCM", s, re.I)]
    if not sheets:
        raise ValueError("No 'Sites...CCCM' sheets found in the DTM file.")
    frames = []
    for s in sheets:
        df = _select(pd.read_excel(path, sheet_name=s), SITE_COLS, s)
        for c in ["site_hh", "site_ind"]:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
        df["adm3_pcode"] = df["adm3_pcode"].astype(str).str.strip()
        df["sheet"] = s
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_overview(path) -> pd.DataFrame:
    """DTM's published totals per health zone (used only to cross-check our sums).
    The row under the header holds HXL tags (#affected+idp+hh): it is dropped
    because it has no health-zone pcode."""
    sheet = find_col(pd.ExcelFile(path).sheet_names, r"^OVERVIEW$", "workbook")
    df = _select(pd.read_excel(path, sheet_name=sheet), OVERVIEW_COLS, sheet)
    df = df[df["adm3_pcode"].astype(str).str.match(r"^CD\d{6}$")].copy()
    for c in ["idp_hh", "ret_hh"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(int)
    return df
