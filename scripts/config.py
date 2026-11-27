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

N_ENUMERATORS = 10               # enumerator codes ENUM-01 .. ENUM-10
P_FEMALE_HEAD = 0.40             # share of female-headed households (assumption)

# How respondents answer (assumptions). Each health zone gets a small random
# shift around these base values (ZONE_SPREAD) so zones differ, without any
# result being hand-written.
BEHAVIOUR = {
    "p_received": 0.93,          # sampled household confirms receipt
    "p_full_amount": 0.85,       # cash recipient got the full planned amount
    "p_satisfied": 0.75,         # score 4-5 (lower if amount was short)
    "p_safe_leg": 0.92,          # felt safe on one leg of the journey
    "p_safety_pnta": 0.03,       # 'prefer not to answer' on a safety question
    "p_knows_cfm": 0.60,         # knows the complaint/feedback mechanism
    "p_complained": 0.25,        # complained, among those who know the mechanism
    "p_resolved": 0.55,          # complaint resolved (rest: not resolved / pending)
}
ZONE_SPREAD = 0.12               # std. dev. of the per-zone shift

# Error injection target: share of rows that receive an error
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
