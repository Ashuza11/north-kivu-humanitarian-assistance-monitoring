"""
Tests for process_dtm.py: the DTM totals must reconcile and coverage must add up.

Run:  uv run pytest -v
"""
import pandas as pd
import pytest

from config import PROCESSED_DIR, RAW_DTM, SYNTH_DIR
from dtm_utils import load_overview
from process_dtm import add_coverage, dtm_by_zone, pdm_by_zone

pytestmark = pytest.mark.skipif(not RAW_DTM.exists(), reason="raw DTM file not downloaded")


@pytest.fixture(scope="module")
def zones():
    return dtm_by_zone()


def test_idp_total_equals_dtm_overview(zones):
    """Host families + CCCM sites + non-CCCM sites = DTM's own published total."""
    assert zones["idp_hh"].sum() == load_overview(RAW_DTM)["idp_hh"].sum()


def test_every_health_zone_present_once(zones):
    assert zones["adm3_pcode"].is_unique
    assert set(zones["adm3_pcode"]) == set(load_overview(RAW_DTM)["adm3_pcode"])


def test_coverage_counts_match_clean_data(zones):
    cov = add_coverage(zones.merge(pdm_by_zone(), on="adm3_pcode", how="left"))
    clean = pd.read_csv(PROCESSED_DIR / "clean_pdm.csv")
    reached = ((clean["consent"] == "yes") & (clean["received_assistance"] == "yes")).sum()
    assert cov["reached_hh"].sum() == reached
    assert cov["targeted_hh"].sum() == len(pd.read_csv(SYNTH_DIR / "sample_list.csv"))
    assert (cov["reached_hh"] <= cov["targeted_hh"]).all()


def test_gaps_are_high_displacement_zones(zones):
    cov = add_coverage(zones.merge(pdm_by_zone(), on="adm3_pcode", how="left"))
    gaps = cov[cov["gap"] == "yes"]
    assert (gaps["high_displacement"] == "yes").all()
    assert set(gaps["gap_category"]) <= {"no programme", "low coverage"}
