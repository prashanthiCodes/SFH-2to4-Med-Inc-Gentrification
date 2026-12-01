
import geopandas as gpd
import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]

TRACT_FILE = (
    BASE_DIR / "data" / "processed"
    / "chicago_housing_tracts.geojson"
)

COMMUNITY_FILE = (
    BASE_DIR / "data" / "raw"
    / "chicago_community_areas.geojson"
)

OUTPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "community_area_assignment_audit.csv"
)

# Load datasets
tracts = gpd.read_file(TRACT_FILE)
communities = gpd.read_file(COMMUNITY_FILE)

print("Census tracts:", len(tracts))
print("Community areas:", len(communities))

# Validate required columns
if "GEOID" not in tracts.columns:
    raise ValueError("GEOID column not found in tract data.")

if "community" not in communities.columns:
    raise ValueError("community column not found in community-area data.")

# Reproject both datasets to a projected CRS for spatial operations
tracts_projected = tracts.to_crs("EPSG:26916")
communities_projected = communities.to_crs("EPSG:26916")

# Generate one representative point per tract
tract_points = tracts_projected[["GEOID", "geometry"]].copy()
tract_points["geometry"] = tract_points.geometry.representative_point()

# Spatially assign each point to a Community Area polygon
matched = gpd.sjoin(
    tract_points,
    communities_projected[["community", "geometry"]],
    how="left",
    predicate="within"
)

# Check for duplicate tract assignments
duplicates = matched[matched.duplicated("GEOID", keep=False)]

if not duplicates.empty:
    print("\nWARNING: Duplicate tract assignments found:")
    print(duplicates[["GEOID", "community"]].to_string(index=False))

# Create assignment audit
audit = matched[["GEOID", "community"]].copy()
audit = audit.rename(columns={"community": "Community_Area"})

# Identify unmatched tracts
unmatched = audit[audit["Community_Area"].isna()]

print("\nAssignment results")
print("------------------")
print("Total tracts:", len(audit))
print("Assigned tracts:", audit["Community_Area"].notna().sum())
print("Unmatched tracts:", len(unmatched))
print("Unique assigned community areas:",
      audit["Community_Area"].nunique())
print("Duplicate assignments:", audit["GEOID"].duplicated().sum())

if not unmatched.empty:
    print("\nUnmatched GEOIDs:")
    print(unmatched["GEOID"].to_string(index=False))

# Save audit without modifying the existing curated datasets
audit.to_csv(OUTPUT_FILE, index=False)

print("\nAudit saved to:", OUTPUT_FILE)
