
import geopandas as gpd
import pandas as pd
import shutil
from pathlib import Path
from openpyxl import load_workbook

BASE_DIR = Path(__file__).resolve().parents[1]

ASSIGNMENT_FILE = (
    BASE_DIR / "data/processed/community_area_assignment_final.csv"
)

EXCEL_FILE = (
    BASE_DIR / "data/processed/Chicago_Housing_Curated_Tract_Data.xlsx"
)

GEOJSON_FILE = (
    BASE_DIR / "data/processed/chicago_housing_tracts.geojson"
)

FRONTEND_GEOJSON = (
    BASE_DIR / "frontend/public/data/chicago_housing_tracts.geojson"
)

# Sheets containing tract-level data
TRACT_SHEETS = [
    "Master_Tract_Data",
    "SFH_Tract_Data",
    "TwoFour_Tract_Data",
    "Income_Data",
    "Gentrification_Data",
]

# --------------------------------------------------
# 1. Load and validate assignments
# --------------------------------------------------

assignments = pd.read_csv(
    ASSIGNMENT_FILE,
    dtype={"GEOID": str}
)

assignments["GEOID"] = assignments["GEOID"].str.zfill(11)

if len(assignments) != 789:
    raise ValueError("Expected 789 Community Area assignments.")

if assignments["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs found in assignment file.")

if assignments["Community_Area"].isna().any():
    raise ValueError("Missing Community Area assignments found.")

if assignments["Community_Area"].nunique() != 77:
    raise ValueError("Expected 77 unique Community Areas.")

area_lookup = dict(
    zip(assignments["GEOID"], assignments["Community_Area"])
)

print("Assignment file validated.")
print("Tracts:", len(assignments))
print("Community Areas:", assignments["Community_Area"].nunique())

# --------------------------------------------------
# 2. Create backups
# --------------------------------------------------

excel_backup = EXCEL_FILE.with_name(
    EXCEL_FILE.stem + "_before_community_area.xlsx"
)

geojson_backup = GEOJSON_FILE.with_name(
    GEOJSON_FILE.stem + "_before_community_area.geojson"
)

shutil.copy2(EXCEL_FILE, excel_backup)
shutil.copy2(GEOJSON_FILE, geojson_backup)

print("\nBackups created.")

# --------------------------------------------------
# 3. Update Excel workbook
# --------------------------------------------------

workbook = load_workbook(EXCEL_FILE)

for sheet_name in TRACT_SHEETS:
    ws = workbook[sheet_name]

    headers = {
        str(cell.value): cell.column
        for cell in ws[1]
        if cell.value is not None
    }

    if "GEOID" not in headers:
        raise ValueError(f"GEOID missing in {sheet_name}")

    geoid_col = headers["GEOID"]

    # Reuse the column if it already exists
    if "Community_Area" in headers:
        community_col = headers["Community_Area"]
    else:
        community_col = ws.max_column + 1
        ws.cell(row=1, column=community_col).value = "Community_Area"

    updated = 0
    unmatched = []

    for row in range(2, ws.max_row + 1):
        geoid_value = ws.cell(row=row, column=geoid_col).value

        if geoid_value is None:
            continue

        geoid = str(geoid_value).split(".")[0].zfill(11)
        community = area_lookup.get(geoid)

        if community is None:
            unmatched.append(geoid)
        else:
            ws.cell(row=row, column=community_col).value = community
            updated += 1

    if unmatched:
        raise ValueError(
            f"Unmatched GEOIDs in {sheet_name}: {unmatched[:10]}"
        )

    print(f"{sheet_name}: {updated} rows updated.")

workbook.save(EXCEL_FILE)

# --------------------------------------------------
# 4. Update GeoJSON
# --------------------------------------------------

gdf = gpd.read_file(GEOJSON_FILE)

gdf["GEOID"] = gdf["GEOID"].astype(str).str.zfill(11)

if gdf["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs found in GeoJSON.")

gdf["Community_Area"] = gdf["GEOID"].map(area_lookup)

if gdf["Community_Area"].isna().any():
    missing = gdf.loc[
        gdf["Community_Area"].isna(), "GEOID"
    ].tolist()
    raise ValueError(f"Unmatched GeoJSON GEOIDs: {missing}")

if len(gdf) != 789:
    raise ValueError("Expected 789 GeoJSON features.")

gdf.to_file(GEOJSON_FILE, driver="GeoJSON")

# Copy updated GeoJSON to frontend
FRONTEND_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(GEOJSON_FILE, FRONTEND_GEOJSON)

# --------------------------------------------------
# 5. Final validation
# --------------------------------------------------

check = gpd.read_file(GEOJSON_FILE)

print("\nFINAL VALIDATION")
print("----------------")
print("GeoJSON features:", len(check))
print("Community Area values:", check["Community_Area"].nunique())
print("Missing Community Areas:", check["Community_Area"].isna().sum())
print("Duplicate GEOIDs:", check["GEOID"].duplicated().sum())

print("\nExcel sheets updated:")
for sheet_name in TRACT_SHEETS:
    print("-", sheet_name)

print("\nFrontend GeoJSON copied:", FRONTEND_GEOJSON.exists())
print("\nExcel backup:", excel_backup)
print("GeoJSON backup:", geojson_backup)

print("\nCommunity Area integration completed.")
