"""
Tests for clean_pdm.py.

Two kinds of tests:
  A. Unit tests: take ONE valid household row, break it in one specific way,
     and check the cleaning catches exactly that problem. One test per error type.
  B. Answer-key tests: run the cleaning on the full raw_pdm.csv and compare the
     cleaning log with injected_errors_log.csv (written by generate_pdm.py):
     every injected error must be caught, and nothing else may be changed.

The tests need the DTM file and COD-AB boundaries in data/raw/ (see SOURCES.md).

Run:  uv run pytest -v
"""
import pandas as pd
import pytest

from clean_pdm import clean, load_reference, read_raw
from config import RAW_DTM, SYNTH_DIR

pytestmark = pytest.mark.skipif(not RAW_DTM.exists(), reason="raw DTM file not downloaded")


@pytest.fixture(scope="module")
def ref():
    return load_reference()


@pytest.fixture(scope="module")
def raw():
    return read_raw(SYNTH_DIR / "raw_pdm.csv")


@pytest.fixture(scope="module")
def injected():
    return pd.read_csv(SYNTH_DIR / "injected_errors_log.csv")


@pytest.fixture
def valid_row(raw, injected):
    """A cash recipient with no injected error and every module answered."""
    ok = raw[~raw["_uuid"].isin(injected["_uuid"])]
    row = ok[(ok["modality"] == "cash") & ok["satisfaction"].notna()
             & ok["complained"].notna()].head(1)
    return row.reset_index(drop=True)


def checks_for(log):
    return set(log["check"])


# ------------------------------------------------------------------ A. unit tests
def test_valid_row_is_not_changed(valid_row, ref):
    _, log = clean(valid_row, ref)
    assert log.empty


def test_duplicate_is_removed(valid_row, ref):
    twice = pd.concat([valid_row, valid_row.assign(_uuid="second-submission")], ignore_index=True)
    out, log = clean(twice, ref)
    assert len(out) == 1
    assert out.loc[0, "_uuid"] == valid_row.loc[0, "_uuid"]          # first one kept
    assert log[log["check"] == "duplicate"]["_uuid"].tolist() == ["second-submission"]


def test_missing_required_is_flagged(valid_row, ref):
    row = valid_row.assign(hoh_sex=pd.NA)
    _, log = clean(row, ref)
    assert log[["variable", "check"]].values.tolist() == [["hoh_sex", "missing_required"]]


@pytest.mark.parametrize("var,value", [("received_amount_usd", 6000.0),
                                       ("planned_amount_usd", -90.0),
                                       ("hh_size", 45)])
def test_out_of_range_is_set_to_missing(valid_row, ref, var, value):
    out, log = clean(valid_row.assign(**{var: value}), ref)
    assert pd.isna(out.loc[0, var])
    assert checks_for(log) == {"out_of_range"}


@pytest.mark.parametrize("value", ["2062-09-02", "2026-12-01", "2026-01-15"])
def test_impossible_distribution_date(valid_row, ref, value):
    # 2062: typo; 2026-12-01: after the interview; 2026-01-15: before distributions started
    out, log = clean(valid_row.assign(distribution_date=value), ref)
    assert pd.isna(out.loc[0, "distribution_date"])
    assert checks_for(log) == {"invalid_date"}


def test_interview_date_outside_pdm_period(valid_row, ref):
    out, log = clean(valid_row.assign(interview_date="2025-10-10"), ref)
    assert pd.isna(out.loc[0, "interview_date"])
    assert "invalid_date" in checks_for(log)


@pytest.mark.parametrize("make_code", [
    lambda code, other: code[:-1],          # wrong format
    lambda code, other: "ZZ" + code[2:],    # right format, not a DTM village
    lambda code, other: other,              # real village of another health zone
])
def test_invalid_locality(valid_row, ref, make_code):
    zone = valid_row.loc[0, "health_zone"]
    other = next(v for v, z in ref["village_zone"].items() if z != zone)
    bad = make_code(valid_row.loc[0, "locality_code"], other)
    out, log = clean(valid_row.assign(locality_code=bad), ref)
    assert pd.isna(out.loc[0, "locality_code"])
    assert checks_for(log) == {"invalid_locality"}


def test_consent_no_with_answers_is_blanked(valid_row, ref):
    out, log = clean(valid_row.assign(consent="no"), ref)
    answered = ["hh_size", "received_assistance", "satisfaction", "knows_cfm"]
    assert out.loc[0, answered].isna().all()
    assert checks_for(log) == {"skip_logic"}


@pytest.mark.parametrize("lat,lon", [(28.96, -1.58),       # swapped
                                     (0.0, 0.0),           # device default
                                     (-4.30, 15.31)])      # Kinshasa
def test_gps_outside_north_kivu(valid_row, ref, lat, lon):
    out, log = clean(valid_row.assign(gps_latitude=lat, gps_longitude=lon), ref)
    assert out.loc[0, "gps_in_north_kivu"] == "no"
    assert checks_for(log) == {"gps_outside_north_kivu"}


def test_gps_never_in_clean_output(valid_row, ref):
    out, _ = clean(valid_row, ref)
    assert not {"gps_latitude", "gps_longitude"} & set(out.columns)


# ------------------------------------------------------------------ B. answer-key tests
# injected error type -> check name in the cleaning log
EXPECTED_CHECK = {
    "duplicate": "duplicate",
    "missing_value": "missing_required",
    "out_of_range_amount": "out_of_range",
    "impossible_date": "invalid_date",
    "invalid_locality": "invalid_locality",
    "consent_no_with_answers": "skip_logic",
    "gps_outside_north_kivu": "gps_outside_north_kivu",
}


@pytest.fixture(scope="module")
def full_run(raw, ref):
    return clean(raw, ref)


@pytest.mark.parametrize("error_type", EXPECTED_CHECK)
def test_every_injected_error_is_caught(full_run, injected, error_type):
    _, log = full_run
    expected = injected[injected["error_type"] == error_type]
    assert len(expected) > 0, f"generator injected no {error_type}"
    found = log[log["check"] == EXPECTED_CHECK[error_type]]
    missed = set(expected["_uuid"]) - set(found["_uuid"])
    assert not missed, f"{error_type} not caught for {missed}"


def test_no_false_positives(full_run, injected):
    """Rows without an injected error must not appear in the cleaning log."""
    _, log = full_run
    assert set(log["_uuid"]) <= set(injected["_uuid"])


def test_clean_output_rules(full_run, ref):
    out, _ = full_run
    assert out["record_id"].is_unique
    assert out["locality_code"].dropna().isin(ref["village_zone"].keys()).all()
    assert out["hh_size"].dropna().between(1, 20).all()
    refused = out[out["consent"] == "no"]
    assert refused[["hh_size", "received_assistance", "knows_cfm"]].isna().all().all()
    d = pd.to_datetime(out["distribution_date"])
    assert (d.dropna() <= pd.to_datetime(out.loc[d.notna(), "interview_date"])).all()
