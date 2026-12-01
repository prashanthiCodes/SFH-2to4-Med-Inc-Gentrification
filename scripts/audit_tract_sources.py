
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
import geopandas as gpd

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INCOME_FILE = RAW_DIR / "HH_Med_Inc_Tract_Predictions (2).xlsx"
GENTRIFICATION_FILE = RAW_DIR / "change_scores.csv"
BOUNDARY_FILE = RAW_DIR / "tl_2020_17_tract (1).zip"


def normalize_geoid(value):
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    if not value.isdigit() or len(value) > 11:
        return pd.NA

    return value.zfill(11)


# --------------------------------------------------
# 2. CHECK SOURCE FILES
# --------------------------------------------------

for file in [INCOME_FILE, GENTRIFICATION_FILE, BOUNDARY_FILE]:
    if not file.exists():
        raise FileNotFoundError(f"Missing file: {file}")

# --------------------------------------------------
# 3. INCOME DATA AUDIT
# --------------------------------------------------

print("\n" + "=" * 65)
print("INCOME DATA AUDIT")
print("=" * 65)

income = pd.read_excel(
    INCOME_FILE,
    sheet_name="All_Tract_Predictions",
    dtype={"GEOID": "string"}
)

required_income_columns = [
    "GEOID",
    "HH_Med_Inc_E_2024",
    "HH_Med_Inc_E_2029",
]

missing_columns = [
    col for col in required_income_columns
    if col not in income.columns
]

if missing_columns:
    raise ValueError(f"Missing income columns: {missing_columns}")

income["GEOID"] = income["GEOID"].apply(normalize_geoid)

income["HH_Med_Inc_E_2024"] = pd.to_numeric(
    income["HH_Med_Inc_E_2024"], errors="coerce"
)

income["HH_Med_Inc_E_2029"] = pd.to_numeric(
    income["HH_Med_Inc_E_2029"], errors="coerce"
)

income_duplicates = income[
    income["GEOID"].notna()
    & income["GEOID"].duplicated(keep=False)
]

income_missing_geoid = income[income["GEOID"].isna()]

income_missing_2024 = income[
    income["HH_Med_Inc_E_2024"].isna()
]

income_missing_2029 = income[
    income["HH_Med_Inc_E_2029"].isna()
]

print("Income records:", len(income))
print("Unique GEOIDs:", income["GEOID"].nunique())
print("Duplicate GEOID rows:", len(income_duplicates))
print("Missing GEOIDs:", len(income_missing_geoid))
print("Missing 2024 income:", len(income_missing_2024))
print("Missing 2029 income:", len(income_missing_2029))

# --------------------------------------------------
# 4. GENTRIFICATION DATA AUDIT
# --------------------------------------------------

print("\n" + "=" * 65)
print("GENTRIFICATION DATA AUDIT")
print("=" * 65)

gentrification = pd.read_csv(
    GENTRIFICATION_FILE,
    dtype={"GEOID": "string"}
)

required_gent_columns = [
    "GEOID",
    "Index Category 2024",
    "Change Score",
    "Typology",
]

missing_columns = [
    col for col in required_gent_columns
    if col not in gentrification.columns
]

if missing_columns:
    raise ValueError(
        f"Missing gentrification columns: {missing_columns}"
    )

gentrification["GEOID"] = gentrification["GEOID"].apply(
    normalize_geoid
)

gent_duplicates = gentrification[
    gentrification["GEOID"].notna()
    & gentrification["GEOID"].duplicated(keep=False)
]

gent_missing_geoid = gentrification[
    gentrification["GEOID"].isna()
]

gent_missing_fields = gentrification[
    gentrification[
        ["Index Category 2024", "Change Score", "Typology"]
    ].isna().any(axis=1)
]

print("Gentrification records:", len(gentrification))
print("Unique GEOIDs:", gentrification["GEOID"].nunique())
print("Duplicate GEOID rows:", len(gent_duplicates))
print("Missing GEOIDs:", len(gent_missing_geoid))
print("Rows with missing required fields:", len(gent_missing_fields))

# --------------------------------------------------
# 5. CENSUS BOUNDARY AUDIT
# --------------------------------------------------

print("\n" + "=" * 65)
print("CENSUS BOUNDARY AUDIT")
print("=" * 65)

with ZipFile(BOUNDARY_FILE) as archive:
    shapefiles = [
        name for name in archive.namelist()
        if name.lower().endswith(".shp")
    ]

if not shapefiles:
    raise FileNotFoundError("No shapefile found inside boundary ZIP.")

shapefile_name = shapefiles[0]

boundary_path = (
    f"zip://{BOUNDARY_FILE.as_posix()}!{shapefile_name}"
)

boundaries = gpd.read_file(boundary_path)

if "GEOID" not in boundaries.columns:
    raise ValueError(
        "GEOID column not found in census boundaries."
    )

boundaries["GEOID"] = boundaries["GEOID"].apply(
    normalize_geoid
)

boundary_duplicates = boundaries[
    boundaries["GEOID"].notna()
    & boundaries["GEOID"].duplicated(keep=False)
]

boundary_missing_geoid = boundaries[
    boundaries["GEOID"].isna()
]

print("Boundary features:", len(boundaries))
print("Unique boundary GEOIDs:", boundaries["GEOID"].nunique())
print("Boundary CRS:", boundaries.crs)
print("Duplicate boundary GEOID rows:", len(boundary_duplicates))
print("Missing boundary GEOIDs:", len(boundary_missing_geoid))
print("Invalid geometries:", (~boundaries.geometry.is_valid).sum())

# --------------------------------------------------
# 6. GEOID COVERAGE COMPARISON
# --------------------------------------------------

print("\n" + "=" * 65)
print("GEOID COVERAGE COMPARISON")
print("=" * 65)

income_ids = set(income["GEOID"].dropna())
gent_ids = set(gentrification["GEOID"].dropna())
boundary_ids = set(boundaries["GEOID"].dropna())

datasets = {
    "Income": income_ids,
    "Gentrification": gent_ids,
    "Boundaries": boundary_ids,
}

coverage_rows = []

for name, ids in datasets.items():
    coverage_rows.append({
        "Dataset": name,
        "Unique_GEOIDs": len(ids),
        "Missing_From_Income": len(income_ids - ids),
        "Missing_From_Gentrification": len(gent_ids - ids),
        "Missing_From_Boundaries": len(boundary_ids - ids),
    })

coverage = pd.DataFrame(coverage_rows)

print(coverage.to_string(index=False))

print("\nIncome vs Gentrification:")
print("Common GEOIDs:", len(income_ids & gent_ids))
print("Only in Income:", len(income_ids - gent_ids))
print("Only in Gentrification:", len(gent_ids - income_ids))

print("\nIncome vs Boundaries:")
print("Common GEOIDs:", len(income_ids & boundary_ids))
print("Income GEOIDs missing from boundaries:",
      len(income_ids - boundary_ids))

print("\nGentrification vs Boundaries:")
print("Common GEOIDs:", len(gent_ids & boundary_ids))
print("Gentrification GEOIDs missing from boundaries:",
      len(gent_ids - boundary_ids))

# --------------------------------------------------
# 7. SAVE AUDIT OUTPUTS
# --------------------------------------------------

report_path = OUTPUT_DIR / "tract_source_audit.xlsx"

with pd.ExcelWriter(report_path, engine="openpyxl") as writer:

    income.to_excel(
        writer,
        sheet_name="Income_Data",
        index=False
    )

    gentrification.to_excel(
        writer,
        sheet_name="Gentrification_Data",
        index=False
    )

    gent_missing_fields.to_excel(
        writer,
        sheet_name="Gentrification_Missing",
        index=False
    )

    income_duplicates.to_excel(
        writer,
        sheet_name="Income_Duplicates",
        index=False
    )

    gent_duplicates.to_excel(
        writer,
        sheet_name="Gent_Duplicates",
        index=False
    )

    coverage.to_excel(
        writer,
        sheet_name="GEOID_Coverage",
        index=False
    )

print("\n" + "=" * 65)
print("TRACT SOURCE AUDIT COMPLETED")
print("=" * 65)
print("Report saved to:", report_path)
