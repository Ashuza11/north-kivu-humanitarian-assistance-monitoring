# QGIS map: step-by-step guide

This guide builds one A4 map of North Kivu's 34 health zones with three layers of information:

1. **Displacement**: circles sized by IDP households (real data, IOM DTM Round 16, May–Jul 2026)
2. **Coverage**: health zones coloured by PDM coverage % (synthetic data)
3. **Gaps**: zones with high displacement and no or low coverage (hatched outline)

It is written for a first-time QGIS user. Do the steps in order; each one ends with a **check**.

> **Responsible data.** The map uses only figures aggregated by health zone. Household GPS
> points are never loaded into QGIS. They exist only in the raw synthetic file and are
> removed during cleaning.

| Step | What you do |
|---|---|
| 1 | Install QGIS |
| 2 | Get the data ready |
| 3 | Create and save the project |
| 4 | Add the boundary layers |
| 5 | Add the coverage table and join it to the health zones |
| 6 | Save the joined layer permanently |
| 7 | Colour the zones by coverage |
| 8 | Add circles for displacement |
| 9 | Highlight the gaps |
| 10 | Put the layers in order |
| 11 | Build the print layout |
| 12 | Export the map |

---

## Step 1: Install QGIS

1. Go to **qgis.org → Download** and choose the **Long Term Release (LTR)** for Windows.
   It is free and needs no account.
2. Install with the default options, then open **QGIS Desktop**.

**Check:** QGIS opens with an empty map and a **Browser** panel on the left.

## Step 2: Get the data ready

You need two things:

| What | Where | How to get it |
|---|---|---|
| `coverage_by_zone.csv` | `data/processed/` | Run the Python pipeline (main README, *How to run*) |
| Boundary shapefiles `cod_admin1`, `cod_admin2`, `cod_admin3` (`.shp` with their `.dbf`, `.shx`, `.prj`, `.cpg`) | `data/raw/boundaries/cod_ab/` | Download `cod_admin_boundaries.shp.zip` from [HDX COD-AB](https://data.humdata.org/dataset/cod-ab-cod) and unzip it into that folder |

> **Using WSL (Linux on Windows)?** Copy the repository's `data/processed/coverage_by_zone.csv`
> and the `data/raw/boundaries/cod_ab/` folder to a Windows folder, or open them in QGIS
> through `\\wsl.localhost\<your distro>\...`. Keep the same folder structure so relative
> paths still work.

`admin3` in COD-AB = **health zones**. Its `adm3_pcode` (for example `CD610701`) is the same code
used by the DTM and by `coverage_by_zone.csv`, so the join works on codes, not names.

## Step 3: Create and save the project

1. **Project → New**, then **Project → Save As** → `gis/north_kivu_coverage.qgz`.
2. **Project → Properties → General → Save paths**: choose **Relative**. The project then
   works on any computer with the same folders.
3. **Project → Properties → CRS**: search **32735** and select
   **WGS 84 / UTM zone 35S (EPSG:32735)** → **OK**.

**Why UTM 35S:** North Kivu lies between about 27°E and 30°E, inside UTM zone 35, so
distances and the scale bar are in metres and shapes are not stretched.

**Check:** the bottom-right corner of the QGIS window shows **EPSG:32735**.

## Step 4: Add the boundary layers

1. **Layer → Add Layer → Add Vector Layer**.
2. Click **…** next to *Vector Dataset(s)*, go to `data/raw/boundaries/cod_ab/`, select
   `cod_admin1.shp` → **Open** → **Add** → **Close**.
3. Do the same for `cod_admin2.shp` and `cod_admin3.shp`.
4. In the **Layers** panel, rename them (right-click → **Rename Layer**):

| File | New name |
|---|---|
| `cod_admin1` | Provinces |
| `cod_admin2` | Territories |
| `cod_admin3` | Health zones |

### 4a. Keep only North Kivu in Territories and Health zones

1. Right-click **Territories** → **Filter…**.
2. In the expression box at the bottom, type:
   ```
   "adm1_pcode" = 'CD61'
   ```
3. Click **Test**. It should say the query returned rows. Click **OK**.
4. Do the same for **Health zones**.

`CD61` is North Kivu's province code. Double quotes `"…"` name a column, single quotes `'…'`
are a text value.

### 4b. Quick styles

- **Provinces:** double-click the layer → **Symbology** → fill light grey, stroke white → **OK**.
  It is only the background.
- **Territories:** **Symbology** → click **Simple fill** → **Fill style: No Brush**, stroke dark
  grey, **Stroke width 0.6 mm**. Then **Labels** tab → **Single Labels**, value `adm2_name` → **OK**.

**Check:** right-click **Health zones → Open Attribute Table**. The window title must say
**Features Total: 34**.

## Step 5: Add the coverage table and join it to the health zones

### 5a. Load the CSV as a table (no map points)

1. **Layer → Add Layer → Add Delimited Text Layer**.
2. **File name:** `data/processed/coverage_by_zone.csv`.
3. **File format:** CSV.
4. **Geometry definition:** **No geometry (attribute only table)**. This matters: the table has
   no coordinates, only health-zone codes.
5. Under **Record and Fields Options**, tick **Detect field types** and **First record has field names**.
6. **Add** → **Close**.

**Check:** right-click `coverage_by_zone` → **Open Attribute Table**: 34 rows. In the
layer's **Properties → Fields** tab, `idp_hh` and `reached_hh` are integers, `coverage_pct` is a
decimal (double), and `adm3_pcode` is text (string).

### 5b. Join

1. Double-click **Health zones** → **Joins** tab → green **+** button.
2. Fill in:
   - **Join layer:** `coverage_by_zone`
   - **Join field:** `adm3_pcode`
   - **Target field:** `adm3_pcode`
   - Tick **Custom field name prefix** and type `cov_`
3. **OK** → **OK**.

The prefix makes it clear which columns came from the coverage table (`cov_idp_hh`,
`cov_coverage_pct`…).

**Check:** open the **Health zones** attribute table and scroll right. All **34** rows must
have a value in `cov_idp_hh`. An empty row would mean a code did not match. That should not
happen (the codes were checked in Python), but always look.

## Step 6: Save the joined layer permanently

A join in QGIS is only a live link. Saving it as a new file makes the result stable and easy to share.

1. Right-click **Health zones** → **Export → Save Features As…**
2. **Format:** GeoPackage.
3. **File name:** `gis/north_kivu_coverage.gpkg`.
4. **Layer name:** `health_zones_coverage`.
5. **CRS:** EPSG:32735 → **OK**.

The new layer `health_zones_coverage` appears in the Layers panel. From now on use it, and
uncheck (hide) the old **Health zones** layer.

**Check:** `health_zones_coverage` has 34 features and the `cov_` columns.

## Step 7: Colour the zones by coverage

Coverage % = households reached in the PDM sample ÷ IDP households (DTM) × 100.
22 zones have no programme (coverage 0). The 12 programme zones range from 0.082 % to 0.627 %.

1. Double-click **health_zones_coverage** → **Symbology**.
2. At the top, change **Single Symbol** to **Graduated**.
3. **Value:** `cov_coverage_pct`.
4. **Color ramp:** a single-colour ramp, for example **Blues**.
5. **Mode:** leave it, and set **Classes: 4**, then click **Classify**.
6. Now set the class limits by hand, using the real values. Double-click each **Values**
   cell and type the limits; double-click each **Legend** cell and type the label:

| Values (lower – upper) | Legend | Zones |
|---|---|---|
| 0 – 0 | No programme | 22 |
| 0 – 0.15 | Below 0.15 % | 6 |
| 0.15 – 0.40 | 0.15 – 0.40 % | 3 |
| 0.40 – 0.63 | 0.40 – 0.63 % | 3 |

7. Double-click the colour of the **No programme** class and set it to **light grey**, so "no
   programme" is not confused with "low coverage".
8. **OK**.

These limits come from the data. If you re-run the pipeline with other settings, open the
**Histogram** tab and adjust them to the new values: never round to numbers that are not in the data.

**Check:** 22 grey zones, 12 blue zones (6 light, 3 medium, 3 dark).

## Step 8: Add circles for displacement

### 8a. One point inside each zone

1. **Processing → Toolbox**. In the search box, type **Point on surface**.
2. Double-click **Point on surface**.
3. **Input layer:** `health_zones_coverage`.
4. **Point on surface:** click **…** → **Save to GeoPackage…** → choose
   `gis/north_kivu_coverage.gpkg` → layer name `health_zones_points`.
5. **Run** → **Close**.

**Why not "Centroids":** for an irregular shape the centroid can fall outside the zone.
*Point on surface* always lands inside.

### 8b. Size the circles by IDP households

1. Double-click **health_zones_points** → **Symbology** → **Graduated**.
2. **Value:** `cov_idp_hh`.
3. **Method:** **Size** (top right of the class list), **Size from 2 to 10** mm.
4. **Mode:** **Natural Breaks (Jenks)**, **Classes: 5** → **Classify**.
5. Click **Symbol** → circle colour dark (for example dark blue or black), **Opacity 60%**,
   stroke white, thin. Overlapping circles stay readable.
6. **OK**.

**Check:** the biggest circle is on **Masisi** (33,749 IDP households). Values go from 66 to 33,749.

## Step 9: Highlight the gaps

**Gap rule** (from `scripts/process_dtm.py`): a zone is a gap when it is in the **top third of
zones by IDP households** (at least 5,791 IDP households) **and** either **no household was
reached** ("no programme") or **coverage is below the median of programme zones** (0.151 %,
"low coverage").

1. Right-click **health_zones_coverage** → **Duplicate Layer**. Rename the copy
   **Gaps: high displacement + no or low coverage**.
2. Right-click it → **Filter…** → type:
   ```
   "cov_gap" = 'yes'
   ```
   → **OK**.
3. **Symbology** → **Categorized**, **Value** `cov_gap_category` → **Classify**.
   Delete the empty "all other values" row if it appears.
4. Double-click the symbol of **no programme**:
   - Click **Simple fill** → **Symbol layer type: Line pattern fill**, red line, spacing about 2 mm.
   - Click **+** to add a second symbol layer: **Simple fill**, **No Brush**, red stroke **0.8 mm**.
5. Do the same for **low coverage** in **orange**.
6. **Labels** tab → **Single Labels**, **Value** `cov_health_zone_name`, bold. In **Buffer**,
   tick **Draw text buffer** (white), so names stay readable over the colours.
7. **OK**.

**Check:** exactly **8** zones are hatched.

| Health zone | Territory | Gap |
|---|---|---|
| Katoyi | Masisi | no programme |
| Bambo | Rutshuru | no programme |
| Walikale | Walikale | no programme |
| Masisi | Masisi | low coverage |
| Mweso | Masisi | low coverage |
| Mabalako | Beni Territoire (Oicha) | low coverage |
| Kibirizi | Rutshuru | low coverage |
| Beni | Beni (Ville) | low coverage |

## Step 10: Put the layers in order

Drag the layers in the **Layers** panel so the order is, from top to bottom:

1. Gaps: high displacement + no or low coverage
2. health_zones_points
3. Territories
4. health_zones_coverage
5. Provinces

Uncheck (hide) the original **Health zones** layer and the `coverage_by_zone` table.

Then right-click **health_zones_coverage → Zoom to Layer**. Save the project (**Ctrl+S**).

## Step 11: Build the print layout

1. **Project → New Print Layout** → name it `North Kivu A4`.
2. Right-click the white page → **Page Properties** → **Size A4**, **Orientation Landscape**.
3. Add each item from the **Add Item** menu, then drag it into place:

| Item | Menu | Content and settings |
|---|---|---|
| Map | **Add Item → Add Map**, draw a large rectangle | In **Item Properties**, set the extent to North Kivu, then tick **Lock layers** so later changes in the main window don't change the layout |
| Title | **Add Label** | **North Kivu: displacement and assistance coverage by health zone** (size 18, bold) |
| Subtitle | **Add Label** | IDP households (IOM DTM Round 16, May–Jul 2026) and PDM coverage (synthetic, Oct 2026) |
| Legend | **Add Legend** | Untick **Auto update**. Remove Provinces, the old Health zones layer and the table. Rename items in plain words (double-click them) |
| Scale bar | **Add Scale Bar** | Style **Single Box**, units **Kilometers**, 4 segments |
| North arrow | **Add North Arrow** | Small, top right of the map |
| Synthetic note | **Add Label**, with a red frame (**Frame** in Item Properties) | **SYNTHETIC DATA, FOR DEMONSTRATION ONLY.** Coverage and gaps come from a fictional PDM sample, not a real programme. |
| Sources | **Add Label**, small text | Displacement: IOM DTM, DRC North Kivu Baseline Assessment R16 (2026), via HDX. Boundaries: OCHA / RGC, COD-AB (2026), CC BY-IGO, via HDX. Coverage: synthetic PDM data. Boundaries and names shown do not imply official endorsement. |
| Method note | **Add Label**, small text | Coverage % = households reached in the PDM sample ÷ IDP households (DTM). Gap = top third of zones by IDP households AND no household reached or coverage below the median of programme zones. |
| Author and date | **Add Label** | Muhigiri Ashuza Albin, date of export |

Legend titles to use:
- Coverage layer: *PDM coverage (% of IDP households reached), SYNTHETIC*
- Circles: *IDP households (IOM DTM R16, May–Jul 2026)*
- Gaps: *Gap: high displacement and no or low coverage*

## Step 12: Export the map

1. In the layout window: **Layout → Export as Image** → `gis/maps/north_kivu_coverage_gaps.png`,
   **300 dpi**.
2. **Layout → Export as PDF** → `gis/maps/north_kivu_coverage_gaps.pdf`.
3. Save the project.

Commit the `.qgz`, the `.gpkg` and the exported maps. They contain only health-zone totals.

## Final checklist

- [ ] 34 health zones, all with DTM values after the join
- [ ] 22 grey "no programme" zones, 12 coloured zones
- [ ] 8 gap zones hatched and labelled
- [ ] No household points anywhere in the project
- [ ] "Synthetic" note visible without zooming
- [ ] Sources and licence (CC BY-IGO) cited
- [ ] Legend titles state the indicator, the unit and the source
- [ ] Gap rule written on the map
