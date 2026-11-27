"""
process_dtm.py - Displacement by health zone (real DTM) joined with PDM coverage (synthetic).

Steps
  1. Add up IDP households per health zone from the THREE places the DTM records them:
     host families (LOCATIONS sheet) + CCCM sites + non-CCCM sites.
  2. Cross-check every health zone against DTM's own OVERVIEW sheet. If any number
     differs, the script stops: we never publish totals that do not reconcile.
  3. Count PDM households per zone: targeted (sample list), interviewed (consent = yes),
     reached (confirmed receipt).
  4. Compute coverage and flag "gaps": zones with high displacement and low coverage.

Outputs (data/processed/):
  dtm_by_zone.csv         real DTM figures only, 34 health zones
  coverage_by_zone.csv    DTM + PDM coverage per health zone (for QGIS and Power BI)
  coverage_by_territory.csv  same, by territory
Run:  uv run python scripts/process_dtm.py
"""
import pandas as pd

from config import PROCESSED_DIR, RAW_DTM, SYNTH_DIR
from dtm_utils import load_locations, load_overview, load_sites

NOTE = ("DTM figures: IOM DTM North Kivu Round 16 (May-Jul 2026), real. "
        "PDM targeted/reached: SYNTHETIC, for demonstration only.")


# ------------------------------------------------------------------ 1-2. DTM
def dtm_by_zone() -> pd.DataFrame:
    loc = load_locations(RAW_DTM)
    sites = load_sites(RAW_DTM)

    zones = (loc.groupby(["adm2_pcode", "adm2_label", "adm3_pcode", "adm3_label"], as_index=False)
             .agg(idp_host_family_hh=("idp_hh", "sum"), idp_host_family_ind=("idp_ind", "sum"),
                  returnee_hh=("ret_hh", "sum"), returnee_ind=("ret_ind", "sum"),
                  villages_assessed=("village_id", "nunique")))
    in_sites = sites.groupby("adm3_pcode", as_index=False).agg(
        idp_site_hh=("site_hh", "sum"), idp_site_ind=("site_ind", "sum"), sites=("site_hh", "size"))
    unknown = set(in_sites["adm3_pcode"]) - set(zones["adm3_pcode"])
    if unknown:
        raise ValueError(f"Site sheets use health-zone codes not in LOCATIONS: {unknown}")

    zones = zones.merge(in_sites, on="adm3_pcode", how="left").fillna(
        {"idp_site_hh": 0, "idp_site_ind": 0, "sites": 0})
    for c in ["idp_site_hh", "idp_site_ind", "sites"]:
        zones[c] = zones[c].astype(int)
    zones["idp_hh"] = zones["idp_host_family_hh"] + zones["idp_site_hh"]
    zones["idp_ind"] = zones["idp_host_family_ind"] + zones["idp_site_ind"]

    # Cross-check with DTM's published OVERVIEW, zone by zone
    overview = load_overview(RAW_DTM).rename(columns={"idp_hh": "idp_hh_dtm", "ret_hh": "ret_hh_dtm"})
    check = zones.merge(overview, on="adm3_pcode", how="outer")
    bad = check[(check["idp_hh"] != check["idp_hh_dtm"]) | (check["returnee_hh"] != check["ret_hh_dtm"])]
    if len(bad):
        raise ValueError("Our sums do not match DTM OVERVIEW for:\n"
                         + bad[["adm3_pcode", "idp_hh", "idp_hh_dtm", "returnee_hh", "ret_hh_dtm"]].to_string())
    print(f"Cross-check OK: {len(zones)} health zones, {zones.idp_hh.sum():,} IDP households, "
          f"{zones.returnee_hh.sum():,} returnee households = DTM OVERVIEW")

    zones["territory_name"] = zones.pop("adm2_label").str.title()
    zones["health_zone_name"] = zones.pop("adm3_label").str.title()
    return zones


# ------------------------------------------------------------------ 3. PDM
def pdm_by_zone() -> pd.DataFrame:
    sample = pd.read_csv(SYNTH_DIR / "sample_list.csv")
    clean = pd.read_csv(PROCESSED_DIR / "clean_pdm.csv")
    resp = clean[clean["consent"] == "yes"]
    out = pd.DataFrame({
        "targeted_hh": sample.groupby("health_zone").size(),
        "interviewed_hh": resp.groupby("health_zone").size(),
        "reached_hh": resp[resp["received_assistance"] == "yes"].groupby("health_zone").size(),
    })
    return out.rename_axis("adm3_pcode").reset_index()


# ------------------------------------------------------------------ 4. coverage + gaps
def add_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """coverage_pct            = reached / IDP households x 100
       reached_pct_of_targeted = reached / targeted x 100
       high displacement       = zone in the top third of the 34 zones by IDP households
       gap_category:
         'no programme'  -> high displacement and nobody reached
         'low coverage'  -> high displacement and coverage below the median of programme zones
         ''              -> not a gap"""
    for c in ["targeted_hh", "interviewed_hh", "reached_hh"]:
        df[c] = df[c].fillna(0).astype(int)
    df["programme_zone"] = (df["targeted_hh"] > 0).map({True: "yes", False: "no"})
    df["coverage_pct"] = (100 * df["reached_hh"] / df["idp_hh"]).where(df["idp_hh"] > 0).fillna(0).round(3)
    df["reached_pct_of_targeted"] = (100 * df["reached_hh"] / df["targeted_hh"]).where(df["targeted_hh"] > 0).round(1)

    high_cut = df["idp_hh"].quantile(2 / 3)
    low_cut = df.loc[df["programme_zone"] == "yes", "coverage_pct"].median()
    high = df["idp_hh"] >= high_cut
    df["high_displacement"] = high.map({True: "yes", False: "no"})
    df["gap_category"] = ""
    df.loc[high & (df["reached_hh"] == 0), "gap_category"] = "no programme"
    df.loc[high & (df["reached_hh"] > 0) & (df["coverage_pct"] < low_cut), "gap_category"] = "low coverage"
    df["gap"] = (df["gap_category"] != "").map({True: "yes", False: "no"})
    print(f"Gap rule: IDP households >= {high_cut:,.0f} (top third of zones) and either no household "
          f"reached or coverage < {low_cut:.3f}% (median of programme zones)")
    return df


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    dtm = dtm_by_zone()
    dtm.insert(0, "data_note", "IOM DTM North Kivu Round 16 (May-Jul 2026), real public data.")
    dtm.to_csv(PROCESSED_DIR / "dtm_by_zone.csv", index=False)

    cols = ["adm2_pcode", "territory_name", "adm3_pcode", "health_zone_name",
            "idp_hh", "idp_ind", "returnee_hh", "returnee_ind"]
    cov = add_coverage(dtm[cols].merge(pdm_by_zone(), on="adm3_pcode", how="left"))
    cov.insert(0, "data_note", NOTE)
    cov.sort_values("idp_hh", ascending=False).to_csv(PROCESSED_DIR / "coverage_by_zone.csv", index=False)

    terr = (cov.groupby(["adm2_pcode", "territory_name"], as_index=False)
            [["idp_hh", "idp_ind", "returnee_hh", "returnee_ind", "targeted_hh", "interviewed_hh", "reached_hh"]].sum())
    terr["coverage_pct"] = (100 * terr["reached_hh"] / terr["idp_hh"]).round(3)
    terr.insert(0, "data_note", NOTE)
    terr.sort_values("idp_hh", ascending=False).to_csv(PROCESSED_DIR / "coverage_by_territory.csv", index=False)

    print(f"Programme zones: {(cov.programme_zone == 'yes').sum()} of {len(cov)}")
    for cat, g in cov[cov.gap == "yes"].groupby("gap_category"):
        print(f"  gap - {cat}: {', '.join(g.health_zone_name)}")


if __name__ == "__main__":
    main()
