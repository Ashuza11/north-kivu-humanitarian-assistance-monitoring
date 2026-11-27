"""
Tests for compute_indicators.py: results must match a direct count, and the
disaggregated groups must add up to the overall figure.

Run:  uv run pytest -v
"""
import pandas as pd
import pytest

from compute_indicators import compute_all, load
from config import PROCESSED_DIR, RAW_DTM

pytestmark = pytest.mark.skipif(not RAW_DTM.exists(), reason="raw DTM file not downloaded")


@pytest.fixture(scope="module")
def results():
    return compute_all(*load())


def value(res, code, measure, dis="overall"):
    return res[(res.code == code) & (res.measure == measure) & (res.disaggregation == dis)]


def test_response_rate_matches_direct_count(results):
    clean = pd.read_csv(PROCESSED_DIR / "clean_pdm.csv")
    row = value(results, "IND08", "response rate").iloc[0]
    assert row.numerator == (clean.consent == "yes").sum()
    assert row.value == round(100 * row.numerator / row.denominator, 1)


@pytest.mark.parametrize("dis", ["territory", "hoh_sex", "displacement_status"])
def test_groups_add_up_to_overall(results, dis):
    """Every respondent with a known group is counted once: the group numerators add up
    to the overall numerator (minus households whose group value is missing)."""
    clean = pd.read_csv(PROCESSED_DIR / "clean_pdm.csv")
    col = {"territory": "health_zone", "hoh_sex": "hoh_sex", "displacement_status": "displacement_status"}[dis]
    resp = clean[clean.consent == "yes"]
    unknown = (resp["received_assistance"].eq("yes") & resp[col].isna()).sum()
    overall = value(results, "IND02", "receipt rate").numerator.iloc[0]
    groups = value(results, "IND02", "receipt rate", dis).numerator.sum()
    assert groups == overall - unknown


def test_percentages_are_between_0_and_100(results):
    pct = results[results.unit == "%"]["value"].dropna()
    assert pct.between(0, 100).all()
