
import geopandas as gpd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

TRACT_FILE = BASE_DIR / "data/processed/chicago_housing_tracts.geojson"
COMMUNITY_FILE = BASE_DIR / "data/raw/chicago_community_areas.geojson"
AUDIT_FILE = BASE_DIR / "data/processed/community_area_assignment_audit.csv"

# Load data
tracts = gpd.read_file(TRACT_FILE)
communities = gpd.read_file(COMMUNITY_FILE)

# Identify unmatched GEOIDs from previous audit
import pandas as pd

audit = pd.read_csv(AUDIT_FILE)
unmatched_geoids = audit.loc[
    audit["Community_Area"].isna(), "GEOID"
].astype(str).tolist()

print("Unmatched GEOIDs:", len(unmatched_geoids))

# Project both datasets
tracts_projected = tracts.to_crs("EPSG:26916")
communities_projected = communities.to_crs("EPSG:26916")

# Select unmatched tracts and create representative points
unmatched_tracts = tracts_projected[
    tracts_projected["GEOID"].astype(str).isin(unmatched_geoids)
][["GEOID", "geometry"]].copy()

unmatched_points = unmatched_tracts.copy()
unmatched_points["geometry"] = (
    unmatched_points.geometry.representative_point()
)

# Find nearest Community Area polygon
nearest = gpd.sjoin_nearest(
    unmatched_points,
    communities_projected[["community", "geometry"]],
    how="left",
    distance_col="distance_meters"
)

# Check whether any points intersect a community boundary
intersections = gpd.sjoin(
    unmatched_points,
    communities_projected[["community", "geometry"]],
    how="left",
    predicate="intersects"
)

print("\nNEAREST COMMUNITY AREA")
print("----------------------")

for _, row in nearest.iterrows():
    print(
        f"GEOID: {row['GEOID']} | "
        f"Nearest: {row['community']} | "
        f"Distance: {row['distance_meters']:.2f} meters"
    )

print("\nINTERSECTION CHECK")
print("------------------")
print(
    intersections[["GEOID", "community"]]
    .to_string(index=False)
)
