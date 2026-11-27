# QGIS map: step-by-step guide

One A4 map of North Kivu's 34 health zones with three layers of information:

1. **Displacement**: graduated symbols sized by IDP households (real, IOM DTM Round 16).
2. **Coverage**: choropleth of PDM coverage % (synthetic).
3. **Gaps**: zones with high displacement and no or low coverage (hatched outline).

> **Responsible data.** The map uses only data aggregated by health zone.
> Household GPS points are never loaded into QGIS. They exist only in the raw
> synthetic file and are removed during cleaning.

Tested workflow for QGIS 3.x LTR. Run the pipeline first (README, *How to run*) so that
`data/processed/coverage_by_zone.csv` exists and the COD-AB shapefiles are unzipped in
`data/raw/boundaries/cod_ab/`.

---

## 1. Project set-up

1. *Project > New*, then *Project > Save As* `gis/north_kivu_coverage.qgz`.
2. *Project > Properties > General > Save paths*: **Relative**. The project then works on any
   computer that has the same repository folders.
3. *Project > Properties > CRS*: **WGS 84 / UTM zone 35S (EPSG:32735)**. North Kivu lies
   between about 27°E and 30°E, inside UTM zone 35, so distances and the scale bar are in metres.

## 2. Boundary layers

*Layer > Add Layer > Add Vector Layer*, then add from `data/raw/boundaries/cod_ab/`:

| File | Rename layer to | Filter (*right-click > Filter…*) | Style |
|---|---|---|---|
| `cod_admin1.shp` | Provinces | none | light grey fill, white outline (background) |
| `cod_admin2.shp` | Territories | `"adm1_pcode" = 'CD61'` | no fill, dark grey outline 0.6 mm, labels `adm2_name` |
| `cod_admin3.shp` | Health zones | `"adm1_pcode" = 'CD61'` | (styled in step 4) |

Check: the *Health zones* attribute table must show **34** features.

## 3. Join the coverage table

1. *Layer > Add Layer > Add Delimited Text Layer*: file `data/processed/coverage_by_zone.csv`,
   format CSV, **Geometry definition: No geometry (attribute only table)**. Open its attribute
   table and check that `idp_hh` and `reached_hh` are integers and `coverage_pct` is a decimal.
2. *Health zones > Properties > Joins > +*:
   - Join layer: `coverage_by_zone`
   - Join field: `adm3_pcode` / Target field: `adm3_pcode`
   - Custom field name prefix: `cov_`
3. Open the attribute table. All 34 rows must have a value in `cov_idp_hh`. An empty row
   means a pcode did not match. That should not happen here, because the codes were
   checked in Python, but always look.
4. Make the join permanent: *right-click Health zones > Export > Save Features As…*,
   GeoPackage `gis/north_kivu_coverage.gpkg`, layer name `health_zones_coverage`.
   Use this new layer from now on and remove the temporary join.

## 4. Coverage choropleth

*health_zones_coverage > Properties > Symbology > Graduated*

- Value: `cov_coverage_pct`. Mode: *Natural Breaks (Jenks)*, 4 classes.
- Colour ramp: a single-hue sequential ramp (for example *Blues*).
- Add a separate class for **0 = "No programme presence"** in light grey. With *Graduated*,
  edit the first class so that it goes from 0 to 0, or use a *Rule-based* renderer with
  rule `"cov_reached_hh" = 0`.
- Legend title: `PDM coverage % (households reached / IDP households), SYNTHETIC`.

Class limits come from the data. Look at the histogram tab and write the actual limits in
the legend. Do not round them to numbers that are not in the data.

## 5. Displacement: graduated symbols

1. *Vector > Geometry Tools > Point on Surface* (better than *Centroids*: the point is always
   inside the zone, even for irregular shapes). Input `health_zones_coverage`. Save to the
   same GeoPackage as layer `health_zones_points`.
2. *Symbology > Graduated*, Value `cov_idp_hh`, **Method: Size**, from 2 to 10 mm,
   Mode *Natural Breaks*, 4-5 classes.
3. Symbol: dark circle, 60% opacity, thin white outline, so that overlapping circles stay readable.
4. Legend title: `IDP households (IOM DTM R16, May-Jul 2026)`.

## 6. Gaps layer

1. Duplicate `health_zones_coverage` (*right-click > Duplicate Layer*) and rename it
   `Gaps: high displacement + no or low coverage`.
2. Filter: `"cov_gap" = 'yes'`.
3. *Symbology > Categorized* on `cov_gap_category`:
   - `no programme`: no fill, red outline 0.8 mm + red diagonal line-pattern fill.
   - `low coverage`: no fill, orange outline 0.8 mm + orange line-pattern fill.
4. Labels: `"cov_health_zone_name"`, bold, with a white buffer.

The rule behind this layer is in `scripts/process_dtm.py`: a zone in the top third by IDP
households, with either nobody reached or coverage below the median of programme zones.
Quote the rule in the map note so that readers know what "gap" means.

## 7. Layer order (top to bottom)

Gaps → health_zones_points → Territories → health_zones_coverage → Provinces

## 8. Print layout (*Project > New Print Layout*, A4 landscape)

| Item | How | Content |
|---|---|---|
| Map | *Add Map* | North Kivu extent. Lock layers once the extent is set. |
| Title | *Add Label* | **North Kivu: displacement and assistance coverage by health zone** |
| Subtitle | *Add Label* | IDP households (IOM DTM Round 16, May-Jul 2026) and PDM coverage (synthetic, Oct 2026) |
| Legend | *Add Legend* | Untick *Auto update*. Remove Provinces. Rename items in plain words. |
| Scale bar | *Add Scale Bar* | Single box, units km, 4 segments |
| North arrow | *Add North Arrow* | Simple arrow, small, top right |
| Synthetic note | *Add Label*, red frame | **SYNTHETIC DATA, FOR DEMONSTRATION ONLY.** Coverage and gaps come from a fictional PDM sample, not a real programme. |
| Sources | *Add Label*, small text | Displacement: IOM DTM, DRC North Kivu Baseline Assessment R16 (2026), via HDX. Boundaries: OCHA / RGC, COD-AB (2026), CC BY-IGO, via HDX. Coverage: synthetic PDM data. Boundaries and names shown do not imply official endorsement. |
| Method note | *Add Label*, small text | Coverage % = households reached in the PDM sample / IDP households (DTM). Gap = top third of zones by IDP households AND no household reached or coverage below the median of programme zones. |
| Author and date | *Add Label* | Muhigiri Ashuza Albin, <date of export> |

## 9. Export

- *Layout > Export as Image*: `gis/maps/north_kivu_coverage_gaps.png`, 300 dpi.
- *Layout > Export as PDF*: `gis/maps/north_kivu_coverage_gaps.pdf`.
- Save the project. Commit the `.qgz`, the `.gpkg` and the exported maps. They contain only
  aggregated health-zone data.

## 10. Self-check before sharing

- [ ] 34 health zones, all with DTM values after the join
- [ ] No household points anywhere in the project
- [ ] "Synthetic" note visible without zooming
- [ ] Sources and licence (CC BY-IGO) cited
- [ ] Legend titles state the indicator, unit and source
- [ ] Gap rule written on the map
