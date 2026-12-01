
import geopandas as gpd
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

TRACT_FILE = BASE_DIR / "data/processed/chicago_housing_tracts.geojson"
COMMUNITY_FILE = BASE_DIR / "data/raw/chicago_community_areas.geojson"
AUDIT_FILE = BASE_DIR / "data/processed/community_area_assignment_audit.csv"
OUTPUT_FILE = BASE_DIR / "data/processed/community_area_assignment_final.csv"

MAX_DISTANCE_METERS = 200

# Load data
tracts = gpd.read_file(TRACT_FILE)
communities = gpd.read_file(COMMUNITY_FILE)
audit = pd.read_csv(AUDIT_FILE, dtype={"GEOID": str})

# Project to meters
tracts_projected = tracts.to_crs("EPSG:26916")
communities_projected = communities.to_crs("EPSG:26916")

# Create representative points
points = tracts_projected[["GEOID", "geometry"]].copy()
points["geometry"] = points.geometry.representative_point()

# Prepare existing successful assignments
final = audit[["GEOID", "Community_Area"]].copy()
final["Assignment_Method"] = final["Community_Area"].notna().map(
    {True: "Within polygon", False: "Pending"}
)
final["Distance_Meters"] = 0.0

# Identify unmatched records
unmatched_ids = final.loc[
    final["Community_Area"].isna(), "GEOID"
].tolist()

unmatched_points = points[
    points["GEOID"].isin(unmatched_ids)
].copy()

# Find nearest Community Area
nearest = gpd.sjoin_nearest(
    unmatched_points,
    communities_projected[["community", "geometry"]],
    how="left",
    distance_col="Distance_Meters"
)

# Resolve any equal-distance ties deterministically
nearest = (
    nearest.sort_values(["GEOID", "Distance_Meters", "community"])
    .drop_duplicates("GEOID")
)

# Validate fallback distances
too_far = nearest[
    nearest["Distance_Meters"] > MAX_DISTANCE_METERS
]

if not too_far.empty:
    print("ERROR: Some tracts exceed the 200-meter threshold.")
    print(too_far[["GEOID", "community", "Distance_Meters"]])
    raise SystemExit("Review these tracts before proceeding.")

# Apply nearest-area fallback
fallback = nearest[
    ["GEOID", "community", "Distance_Meters"]
].rename(columns={"community": "Community_Area"})

fallback["Assignment_Method"] = "Nearest polygon fallback"

for _, row in fallback.iterrows():
    mask = final["GEOID"] == row["GEOID"]
    final.loc[mask, "Community_Area"] = row["Community_Area"]
    final.loc[mask, "Assignment_Method"] = row["Assignment_Method"]
    final.loc[mask, "Distance_Meters"] = row["Distance_Meters"]

# Final validation
print("\nFINAL VALIDATION")
print("----------------")
print("Total tracts:", len(final))
print("Assigned tracts:", final["Community_Area"].notna().sum())
print("Unassigned tracts:", final["Community_Area"].isna().sum())
print("Unique Community Areas:", final["Community_Area"].nunique())
print("Duplicate GEOIDs:", final["GEOID"].duplicated().sum())
print("\nAssignment methods:")
print(final["Assignment_Method"].value_counts().to_string())

if (
    len(final) != 789
    or final["Community_Area"].isna().any()
    or final["GEOID"].duplicated().any()
    or final["Community_Area"].nunique() != 77
):
    raise SystemExit("Validation failed. Do not update curated data.")

final.to_csv(OUTPUT_FILE, index=False)

print("\nFinal assignment file saved:")
print(OUTPUT_FILE)
