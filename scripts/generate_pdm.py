"""
generate_pdm.py - Create a SYNTHETIC post-distribution monitoring (PDM) dataset.

Nothing here is real beneficiary data. Locations, however, are real: households
are placed in real North Kivu villages, in proportion to the displaced households
counted there by the IOM DTM (Round 16).

Steps
  1. Load DTM villages with displaced households (IDPs in host families + returnees).
  2. Pick the fictional programme's health zones (weighted by displacement).
  3. Build the PDM sample list: 350 households in those zones (sample_list.csv).
  4. Simulate the interviews: not found / refused / completed (follows the questionnaire skip logic).
  5. Inject known errors into ~6.5% of rows and log each one (injected_errors_log.csv),
     so clean_pdm.py can be checked against this answer key.

Outputs (data/synthetic/):  sample_list.csv, raw_pdm.csv, injected_errors_log.csv
Run:  uv run python scripts/generate_pdm.py
"""
import uuid
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import shapefile
from shapely.geometry import Point, shape

from config import (ADMIN3_SHP, BEHAVIOUR, CASH_SHARE, DIST_END, DIST_START, ERROR_RATE,
                    HOST_SHARE, N_ENUMERATORS, N_PROGRAMME_ZONES, N_TARGETED, NORTH_KIVU_PCODE,
                    P_FEMALE_HEAD, P_NOT_FOUND, P_REFUSED, PDM_END, PDM_START, RANGES, RAW_DTM,
                    SEED, SYNTH_DIR, SYNTHETIC_LABEL, TRANSFER_BANDS, ZONE_SPREAD)
from dtm_utils import load_locations
from pdm_form import POST_CONSENT_VARS, USE_OPTIONS

rng = np.random.default_rng(SEED)   # ONE random generator -> the whole file is reproducible

COLUMNS = ["data_note", "_uuid", "start", "end", "record_id", "enumerator_id", "interview_date",
           "territory", "health_zone", "locality_code", "gps_latitude", "gps_longitude",
           "consent", "hh_size", "hoh_sex", "displacement_status", "received_assistance",
           "modality", "planned_amount_usd", "received_amount_usd", "distribution_date",
           "assistance_use", "assistance_use_other", "satisfaction", "safe_to_site",
           "safe_at_site", "safe_from_site", "knows_cfm", "complained", "complaint_resolved"]


# ------------------------------------------------------------------ helpers
def new_uuid() -> str:
    """Submission id like KoBo's _uuid, but drawn from our seeded generator."""
    return str(uuid.UUID(bytes=rng.bytes(16), version=4))


def random_date(first, last):
    """Uniform random date between two dates (inclusive)."""
    return first + timedelta(days=int(rng.integers(0, (last - first).days + 1)))


def planned_amount(hh_size: int) -> int:
    for lo, hi, usd in TRANSFER_BANDS:
        if lo <= hh_size <= hi:
            return usd
    raise ValueError(hh_size)


def load_zone_polygons() -> dict:
    """North Kivu health-zone polygons from COD-AB admin3: {pcode: shapely geometry}."""
    reader = shapefile.Reader(str(ADMIN3_SHP), encoding="utf-8")
    return {rec["adm3_pcode"]: shape(shp.__geo_interface__)
            for shp, rec in zip(reader.shapes(), reader.records())
            if rec["adm1_pcode"] == NORTH_KIVU_PCODE}


def random_point_in(polygon) -> tuple:
    """Random point inside a polygon (draw in the bounding box until it falls inside)."""
    minx, miny, maxx, maxy = polygon.bounds
    while True:
        p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
        if polygon.contains(p):
            return round(p.y, 5), round(p.x, 5)   # (latitude, longitude)


# ------------------------------------------------------------------ step 1-2
def load_villages() -> pd.DataFrame:
    """DTM villages that host IDPs or returnees (the programme's possible targets)."""
    v = load_locations(RAW_DTM)
    v["displaced_hh"] = v["idp_hh"] + v["ret_hh"]
    return v[v["displaced_hh"] > 0].reset_index(drop=True)


def choose_programme_zones(villages: pd.DataFrame) -> list:
    """Draw N health zones without replacement; zones with more displaced households
    are more likely to be chosen (as a real programme would prioritise them)."""
    w = villages.groupby("adm3_pcode")["displaced_hh"].sum()
    return sorted(rng.choice(w.index, size=N_PROGRAMME_ZONES, replace=False, p=w / w.sum()))


# ------------------------------------------------------------------ step 3
def build_sample_list(villages: pd.DataFrame, zones: list) -> pd.DataFrame:
    """350 households, each placed in a village with probability proportional to
    its displaced households. Household size follows the DTM persons-per-household
    ratio of that village."""
    pool = villages[villages["adm3_pcode"].isin(zones)].reset_index(drop=True)
    picks = rng.choice(len(pool), size=N_TARGETED, p=pool["displaced_hh"] / pool["displaced_hh"].sum())
    rows = []
    for i, k in enumerate(picks, start=1):
        v = pool.loc[k]
        # Displacement status: some hosts; otherwise IDP vs returnee as in the village's DTM counts
        if rng.random() < HOST_SHARE:
            status, avg = "host", (v.idp_ind + v.ret_ind) / v.displaced_hh
        elif rng.random() < v.idp_hh / v.displaced_hh:
            status, avg = "idp", v.idp_ind / v.idp_hh
        else:
            status, avg = "returnee", v.ret_ind / v.ret_hh
        lo, hi = RANGES["hh_size"]
        size = int(np.clip(rng.poisson(avg), lo, hi))
        modality = "cash" if rng.random() < CASH_SHARE else "in_kind"
        rows.append({
            "record_id": f"NK-PDM-{i:04d}", "territory": v.adm2_pcode, "health_zone": v.adm3_pcode,
            "locality_code": v.village_id, "hoh_sex": "female" if rng.random() < P_FEMALE_HEAD else "male",
            "displacement_status": status, "hh_size": size, "modality": modality,
            "planned_amount_usd": planned_amount(size) if modality == "cash" else np.nan,
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ step 4
def zone_behaviour(zones: list) -> dict:
    """Base answer probabilities from config, shifted a little at random per zone."""
    shifted = ["p_full_amount", "p_satisfied", "p_safe_leg", "p_knows_cfm", "p_complained", "p_resolved"]
    out = {}
    for z in zones:
        p = dict(BEHAVIOUR)
        for key in shifted:
            p[key] = float(np.clip(p[key] + rng.normal(0, ZONE_SPREAD), 0.02, 0.98))
        out[z] = p
    return out


def answer_post_consent(hh: pd.Series, p: dict, interview_date) -> dict:
    """Answers after consent = yes, following the questionnaire skip logic."""
    a = {"hh_size": hh.hh_size, "hoh_sex": hh.hoh_sex, "displacement_status": hh.displacement_status}
    if rng.random() < 0.10:                         # household size changed since registration
        a["hh_size"] = int(np.clip(hh.hh_size + rng.choice([-1, 1]), *RANGES["hh_size"]))

    received = rng.random() < p["p_received"]
    a["received_assistance"] = "yes" if received else "no"
    if received:
        a["modality"] = hh.modality
        a["distribution_date"] = random_date(DIST_START, min(DIST_END, interview_date - timedelta(days=1)))
        short = False
        if hh.modality == "cash":
            a["planned_amount_usd"] = hh.planned_amount_usd
            if rng.random() < p["p_full_amount"]:
                a["received_amount_usd"] = hh.planned_amount_usd
            else:                                   # received less than planned
                a["received_amount_usd"] = float(round(hh.planned_amount_usd * rng.uniform(0.6, 0.95)))
                short = True
            uses = list(rng.choice(USE_OPTIONS[:-1], size=int(rng.integers(1, 4)), replace=False,
                                   p=[.30, .18, .16, .12, .08, .08, .08]))
        else:                                       # in-kind is mostly consumed as food
            uses = ["food"] + (["wash_hygiene"] if rng.random() < 0.3 else [])
        if rng.random() < 0.05:
            uses.append("other")
            a["assistance_use_other"] = str(rng.choice(["transport", "clothes", "seeds"]))
        a["assistance_use"] = " ".join(uses)        # XLSForm export format: space-separated

        p_sat = max(0.05, p["p_satisfied"] - (0.25 if short else 0))
        a["satisfaction"] = int(rng.choice([4, 5], p=[.6, .4]) if rng.random() < p_sat
                                else rng.choice([1, 2, 3], p=[.15, .35, .5]))
        for leg in ["safe_to_site", "safe_at_site", "safe_from_site"]:
            r = rng.random()
            a[leg] = "pnta" if r < p["p_safety_pnta"] else ("yes" if rng.random() < p["p_safe_leg"] else "no")

    a["knows_cfm"] = "yes" if rng.random() < p["p_knows_cfm"] else "no"
    if a["knows_cfm"] == "yes":
        a["complained"] = "yes" if rng.random() < p["p_complained"] else "no"
        if a["complained"] == "yes":
            a["complaint_resolved"] = ("yes" if rng.random() < p["p_resolved"]
                                       else str(rng.choice(["no", "pending"])))
    return a


def simulate_interviews(sample: pd.DataFrame, polygons: dict) -> pd.DataFrame:
    zones = sorted(sample["health_zone"].unique())
    behaviour = zone_behaviour(zones)
    # each zone is covered by two enumerators
    enum_codes = [f"ENUM-{i:02d}" for i in range(1, N_ENUMERATORS + 1)]
    team = {z: list(rng.choice(enum_codes, size=2, replace=False)) for z in zones}

    rows = []
    for hh in sample.itertuples(index=False):
        hh = pd.Series(hh._asdict())
        if rng.random() < P_NOT_FOUND:              # not found / moved: no submission at all
            continue
        day = random_date(PDM_START, PDM_END)
        start = datetime.combine(day, datetime.min.time()) + timedelta(minutes=int(rng.integers(8 * 60, 16 * 60)))
        lat, lon = random_point_in(polygons[hh.health_zone])
        row = {"_uuid": new_uuid(), "start": start.isoformat(timespec="seconds"),
               "end": (start + timedelta(minutes=int(rng.integers(15, 45)))).isoformat(timespec="seconds"),
               "record_id": hh.record_id, "enumerator_id": str(rng.choice(team[hh.health_zone])),
               "interview_date": day, "territory": hh.territory, "health_zone": hh.health_zone,
               "locality_code": hh.locality_code, "gps_latitude": lat, "gps_longitude": lon}
        if rng.random() < P_REFUSED:
            row["consent"] = "no"                   # interview ends here
        else:
            row["consent"] = "yes"
            row.update(answer_post_consent(hh, behaviour[hh.health_zone], day))
        rows.append(row)
    df = pd.DataFrame(rows).reindex(columns=COLUMNS)
    return df.sort_values("start").reset_index(drop=True)


# ------------------------------------------------------------------ step 5
ERROR_TYPES = ["duplicate", "missing_value", "out_of_range_amount", "impossible_date",
               "invalid_locality", "consent_no_with_answers", "gps_outside_north_kivu"]


def inject_errors(df: pd.DataFrame, villages: pd.DataFrame):
    """Put realistic errors into ~ERROR_RATE of rows. Each touched row gets one error,
    and every change is written to the log (the answer key for cleaning)."""
    df = df.copy()
    log = []
    n_errors = max(len(ERROR_TYPES), round(ERROR_RATE * len(df)))
    counts = {t: n_errors // len(ERROR_TYPES) for t in ERROR_TYPES}
    for t in rng.choice(ERROR_TYPES, size=n_errors % len(ERROR_TYPES), replace=False):
        counts[t] += 1                               # spread the remainder over random types
    used = set()                                     # a row receives at most one error

    def pick(mask, n):
        idx = [i for i in df.index[mask] if i not in used]
        chosen = list(rng.choice(idx, size=n, replace=False))
        used.update(chosen)
        return chosen

    def record(i, etype, var, old, new):
        log.append({"_uuid": df.at[i, "_uuid"], "record_id": df.at[i, "record_id"],
                    "error_type": etype, "variable": var, "original_value": old, "injected_value": new})

    consented = df["consent"] == "yes"
    cash = df["modality"] == "cash"
    received = df["received_assistance"] == "yes"

    for i in pick(consented, counts["missing_value"]):
        var = str(rng.choice(["hh_size", "hoh_sex", "displacement_status", "received_assistance"]))
        old = df.at[i, var]
        record(i, "missing_value", var, int(old) if var == "hh_size" else old, "")
        df.at[i, var] = np.nan

    # Variants are cycled (n % 3) so every kind of error appears at least once.
    for n, i in enumerate(pick(cash & received, counts["out_of_range_amount"])):
        var = ["received_amount_usd", "planned_amount_usd"][n % 2]
        old = df.at[i, var]
        new = [old * 100, -old, old * 10][n % 3]       # extra zeros, minus sign, extra zero
        record(i, "out_of_range_amount", var, old, new)
        df.at[i, var] = new

    for n, i in enumerate(pick(received, counts["impossible_date"])):
        old = df.at[i, "distribution_date"]
        if n % 2 == 0:                               # after the interview
            new = df.at[i, "interview_date"] + timedelta(days=int(rng.integers(5, 40)))
        else:                                        # typo in the year
            new = old.replace(year=2062)
        record(i, "impossible_date", "distribution_date", old, new)
        df.at[i, "distribution_date"] = new

    for n, i in enumerate(pick(df.index == df.index, counts["invalid_locality"])):
        old = df.at[i, "locality_code"]
        kind = n % 3
        if kind == 0:                                # wrong format (digit dropped)
            new = old[:-1]
        elif kind == 1:                              # right format, not a DTM village
            new = "ZZ" + old[2:]
        else:                                        # real village, but in another health zone
            other = villages[villages["adm3_pcode"] != df.at[i, "health_zone"]]
            new = str(rng.choice(other["village_id"]))
        record(i, "invalid_locality", "locality_code", old, new)
        df.at[i, "locality_code"] = new

    donors = df.index[consented]
    for i in pick(df["consent"] == "no", counts["consent_no_with_answers"]):
        donor = rng.choice(donors)                   # copy answers that should have been skipped
        for var in POST_CONSENT_VARS:
            if var in df.columns and pd.notna(df.at[donor, var]):
                df.at[i, var] = df.at[donor, var]
        record(i, "consent_no_with_answers", "consent", "no", "no (with post-consent answers)")

    for n, i in enumerate(pick(df["gps_latitude"].notna(), counts["gps_outside_north_kivu"])):
        old = f"{df.at[i, 'gps_latitude']} {df.at[i, 'gps_longitude']}"
        kind = n % 3
        if kind == 0:                                # latitude and longitude swapped
            lat, lon = df.at[i, "gps_longitude"], df.at[i, "gps_latitude"]
        elif kind == 1:                              # device default 0,0
            lat, lon = 0.0, 0.0
        else:                                        # point recorded in Kinshasa
            lat, lon = round(-4.32 + rng.normal(0, .02), 5), round(15.31 + rng.normal(0, .02), 5)
        df.at[i, "gps_latitude"], df.at[i, "gps_longitude"] = lat, lon
        record(i, "gps_outside_north_kivu", "gps", old, f"{lat} {lon}")

    # Duplicates last: re-submit a clean consented row (new _uuid, same answers)
    dup_rows = []
    for i in pick(consented, counts["duplicate"]):
        dup = df.loc[i].copy()
        dup["_uuid"] = new_uuid()
        dup_rows.append(dup)
        log.append({"_uuid": dup["_uuid"], "record_id": dup["record_id"], "error_type": "duplicate",
                    "variable": "record_id", "original_value": df.at[i, "_uuid"],
                    "injected_value": "second submission of the same household"})
    df = pd.concat([df, pd.DataFrame(dup_rows)]).sort_values("start", kind="stable").reset_index(drop=True)
    for col in ["hh_size", "satisfaction"]:         # whole numbers: write 5, not 5.0
        df[col] = df[col].astype("Int64")
    return df, pd.DataFrame(log)


# ------------------------------------------------------------------ main
def main():
    SYNTH_DIR.mkdir(parents=True, exist_ok=True)
    villages = load_villages()
    zones = choose_programme_zones(villages)
    sample = build_sample_list(villages, zones)
    clean_raw = simulate_interviews(sample, load_zone_polygons())
    raw, log = inject_errors(clean_raw, villages)

    # Label every row of every file as synthetic (first column, survives any import)
    for frame in (sample, raw, log):
        frame.drop(columns="data_note", errors="ignore", inplace=True)
        frame.insert(0, "data_note", SYNTHETIC_LABEL)
    sample.to_csv(SYNTH_DIR / "sample_list.csv", index=False)
    raw.to_csv(SYNTH_DIR / "raw_pdm.csv", index=False)
    log.to_csv(SYNTH_DIR / "injected_errors_log.csv", index=False)

    rows_with_error = log["_uuid"].nunique()
    print(f"Programme health zones ({len(zones)}): {', '.join(zones)}")
    print(f"Sample list: {len(sample)} households")
    print(f"Submissions before errors: {len(clean_raw)}  "
          f"(consent yes {int((clean_raw.consent == 'yes').sum())}, no {int((clean_raw.consent == 'no').sum())})")
    print(f"raw_pdm.csv: {len(raw)} rows, {rows_with_error} rows with an injected error "
          f"({rows_with_error / len(raw):.1%})")
    print(log["error_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
