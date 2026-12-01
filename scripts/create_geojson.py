
from pathlib import Path
import pandas as pd
import geopandas as gpd
from zipfile import ZipFile

# ============================================================
# 1. PROJECT PATHS
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

EXCEL_FILE = (
    PROCESSED_DIR / "Chicago_Housing_Curated_Tract_Data.xlsx"
)

BOUNDARY_FILE = RAW_DIR / "tl_2020_17_tract (1).zip"

OUTPUT_FILE = (
    PROCESSED_DIR / "chicago_housing_tracts.geojson"
)

# ============================================================
# 2. LOAD CURATED MASTER DATA
# ============================================================

print("\n" + "=" * 65)
print("LOADING CURATED TRACT DATA")
print("=" * 65)

master = pd.read_excel(
    EXCEL_FILE,
    sheet_name="Master_Tract_Data",
    dtype={"GEOID": "string"}
)

master["GEOID"] = master["GEOID"].str.strip()

if master["GEOID"].isna().any():
    raise ValueError("Missing GEOIDs in master dataset.")

if master["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs in master dataset.")

print("Master records:", len(master))
print("Unique GEOIDs:", master["GEOID"].nunique())

# ============================================================
# 3. LOAD 2020 CENSUS BOUNDARIES
# ============================================================

print("\n" + "=" * 65)
print("LOADING CENSUS TRACT BOUNDARIES")
print("=" * 65)

with ZipFile(BOUNDARY_FILE) as archive:
    shapefiles = [
        name for name in archive.namelist()
        if name.lower().endswith(".shp")
    ]

if not shapefiles:
    raise FileNotFoundError(
        "No shapefile found inside the boundary ZIP."
    )

shapefile_name = shapefiles[0]

boundary_path = (
    f"zip://{BOUNDARY_FILE.as_posix()}!{shapefile_name}"
)

boundaries = gpd.read_file(boundary_path)

if "GEOID" not in boundaries.columns:
    raise ValueError("GEOID field missing from boundaries.")

boundaries["GEOID"] = boundaries["GEOID"].astype("string").str.strip()

print("Total Illinois boundary features:", len(boundaries))
print("Boundary CRS:", boundaries.crs)

# ============================================================
# 4. FILTER TO PROJECT TRACTS
# ============================================================

print("\n" + "=" * 65)
print("FILTERING PROJECT TRACTS")
print("=" * 65)

project_geoids = set(master["GEOID"])

project_boundaries = boundaries[
    boundaries["GEOID"].isin(project_geoids)
].copy()

print("Project boundary features:", len(project_boundaries))

missing_boundaries = project_geoids - set(
    project_boundaries["GEOID"]
)

extra_boundaries = set(
    project_boundaries["GEOID"]
) - project_geoids

print("Master GEOIDs without boundaries:", len(missing_boundaries))
print("Unexpected extra boundary GEOIDs:", len(extra_boundaries))

if missing_boundaries:
    raise ValueError(
        f"Some master GEOIDs have no boundaries: {missing_boundaries}"
    )

if extra_boundaries:
    raise ValueError("Unexpected boundary GEOIDs found.")

if project_boundaries["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs in filtered boundaries.")

if len(project_boundaries) != len(master):
    raise ValueError(
        "Master and boundary record counts do not match."
    )

# ============================================================
# 5. JOIN ATTRIBUTES TO GEOMETRIES
# ============================================================

print("\n" + "=" * 65)
print("JOINING MASTER DATA WITH GEOMETRIES")
print("=" * 65)

geo_data = project_boundaries.merge(
    master,
    on="GEOID",
    how="left",
    validate="one_to_one",
    indicator=True
)

unmatched = geo_data[
    geo_data["_merge"] != "both"
]

if not unmatched.empty:
    raise ValueError(
        "Some census polygons did not receive master attributes."
    )

geo_data = geo_data.drop(columns=["_merge"])

print("Joined features:", len(geo_data))
print("Joined attributes:", len(geo_data.columns) - 1)

# ============================================================
# 6. CHECK GEOMETRY QUALITY
# ============================================================

print("\n" + "=" * 65)
print("GEOMETRY VALIDATION")
print("=" * 65)

print(
    "Invalid geometries:",
    (~geo_data.geometry.is_valid).sum()
)

print("Empty geometries:", geo_data.geometry.is_empty.sum())

if (~geo_data.geometry.is_valid).any():
    raise ValueError(
        "Invalid geometries found. Review before export."
    )

if geo_data.geometry.is_empty.any():
    raise ValueError("Empty geometries found.")

# ============================================================
# 7. REPROJECT TO WGS84
# ============================================================

print("\n" + "=" * 65)
print("REPROJECTING TO EPSG:4326")
print("=" * 65)

geo_data = geo_data.to_crs(epsg=4326)

print("Output CRS:", geo_data.crs)

# ============================================================
# 8. ADD TRACT NAME IF AVAILABLE
# ============================================================

if "NAME" in geo_data.columns:
    geo_data = geo_data.rename(
        columns={"NAME": "TRACT_NAME"}
    )

# ============================================================
# 9. EXPORT GEOJSON
# ============================================================

print("\n" + "=" * 65)
print("EXPORTING GEOJSON")
print("=" * 65)

geo_data.to_file(
    OUTPUT_FILE,
    driver="GeoJSON",
    index=False
)

print("GeoJSON saved to:", OUTPUT_FILE)

# ============================================================
# 10. REOPEN AND VERIFY OUTPUT
# ============================================================

print("\n" + "=" * 65)
print("VERIFYING EXPORTED GEOJSON")
print("=" * 65)

verification = gpd.read_file(OUTPUT_FILE)

print("GeoJSON features:", len(verification))
print("Unique GEOIDs:", verification["GEOID"].nunique())
print("GeoJSON CRS:", verification.crs)

if len(verification) != 789:
    raise ValueError("Expected 789 GeoJSON features.")

if verification["GEOID"].nunique() != 789:
    raise ValueError("GeoJSON contains duplicate or missing GEOIDs.")

print("\nMissing values in map attributes:")

check_columns = [
    "SFH_Price_2024",
    "TWOFOUR_Price_2024",
    "HH_Med_Inc_E_2024",
    "Index Category 2024",
    "Change Score",
    "Typology",
]

for column in check_columns:
    print(
        f"{column}: {verification[column].isna().sum()}"
    )

print("\n" + "=" * 65)
print("GEOJSON GENERATION COMPLETED SUCCESSFULLY")
print("=" * 65)
