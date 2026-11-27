"""
config.py - Every path, rule and synthetic-data assumption in ONE place.

If a number in this project is an assumption (not taken from the DTM), it is
written here with a comment. All other scripts import from this file, so the
questionnaire, the generator and the cleaning script always use the same rules.
"""
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[1]
RAW_DTM = ROOT / "data/raw/dtm/dtm_nordkivu_R16_jul2026.xlsx"
COD_AB_DIR = ROOT / "data/raw/boundaries/cod_ab"
ADMIN1_SHP = COD_AB_DIR / "cod_admin1.shp"   # provinces
ADMIN3_SHP = COD_AB_DIR / "cod_admin3.shp"   # health zones (COD-AB admin3)

SYNTH_DIR = ROOT / "data/synthetic"
PROCESSED_DIR = ROOT / "data/processed"
TOOLS_DIR = ROOT / "tools"
REPORTS_DIR = ROOT / "reports"

NORTH_KIVU_PCODE = "CD61"
SYNTHETIC_LABEL = "SYNTHETIC DATA - FOR DEMONSTRATION ONLY - NOT REAL BENEFICIARIES"

# ---------------------------------------------------------------- synthetic design (ASSUMPTIONS)
SEED = 2026                      # fixed seed -> same dataset every run
N_TARGETED = 350                 # households on the PDM sample list
N_PROGRAMME_ZONES = 12           # health zones where the fictional programme works,
                                 # drawn at random weighted by DTM IDP households
P_NOT_FOUND = 0.08               # sampled household not found / moved (no interview)
P_REFUSED = 0.05                 # household found but consent = no
HOST_SHARE = 0.20                # share of host households (DTM does not count hosts)
CASH_SHARE = 0.65                # share of households assisted with cash (rest in-kind)

# Planned cash transfer by household size (USD) - illustrative values, not a real
# programme's transfer value.
TRANSFER_BANDS = [(1, 3, 60), (4, 6, 90), (7, 99, 120)]   # (min size, max size, USD)

# Project calendar (fictional)
DIST_START, DIST_END = date(2026, 8, 10), date(2026, 9, 25)   # distributions
PDM_START, PDM_END = date(2026, 10, 5), date(2026, 10, 24)    # PDM data collection

# Error injection target: share of rows that receive at least one error
ERROR_RATE = 0.065

# ---------------------------------------------------------------- questionnaire rules
# Used by: questionnaire constraints, the generator, and the cleaning checks.
RANGES = {
    "hh_size": (1, 20),
    "planned_amount_usd": (10, 500),
    "received_amount_usd": (0, 500),
    "satisfaction": (1, 5),
}
LOCALITY_CODE_REGEX = r"^[A-Z]{2}[0-9]{6}$"   # DTM village id format, e.g. FL015010
