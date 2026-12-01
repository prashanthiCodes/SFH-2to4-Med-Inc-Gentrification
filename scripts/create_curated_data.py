
from pathlib import Path
import pandas as pd
import numpy as np

# ============================================================
# 1. PROJECT PATHS
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================
# 2. INPUT FILES
# ============================================================

SFH_MATCHED_FILE = PROCESSED_DIR / "SFH_matched_PIN_records.csv"
TWOFOUR_MATCHED_FILE = PROCESSED_DIR / "TWOFOUR_matched_PIN_records.csv"

INCOME_FILE = RAW_DIR / "HH_Med_Inc_Tract_Predictions (2).xlsx"
GENTRIFICATION_FILE = RAW_DIR / "change_scores.csv"

OUTPUT_FILE = PROCESSED_DIR / "Chicago_Housing_Curated_Tract_Data.xlsx"

# ============================================================
# 3. HELPER FUNCTIONS
# ============================================================

def normalize_geoid(value):
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    if not value.isdigit() or len(value) > 11:
        return pd.NA

    return value.zfill(11)


def calculate_percentage_change(df, value_2024, value_2029):
    """
    Calculate percentage change.
    If 2024 value is missing or zero, return NaN.
    """

    valid = (
        df[value_2024].notna()
        & df[value_2029].notna()
        & (df[value_2024] != 0)
    )

    result = pd.Series(np.nan, index=df.index)

    result.loc[valid] = (
        (
            df.loc[valid, value_2029]
            - df.loc[valid, value_2024]
        )
        / df.loc[valid, value_2024]
    ) * 100

    return result


# ============================================================
# 4. AGGREGATE MATCHED PROPERTY PRICES
# ============================================================

def aggregate_property_data(file_path, category):

    print("\n" + "=" * 65)
    print(f"AGGREGATING {category} PROPERTY DATA")
    print("=" * 65)

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    df = pd.read_csv(
        file_path,
        dtype={
            "PIN": "string",
            "GEOID": "string"
        }
    )

    required_columns = [
        "PIN",
        "GEOID",
        "hp",
        "Prediction_2029"
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{category}: Missing columns {missing_columns}"
        )

    df["PIN"] = df["PIN"].astype("string").str.strip()
    df["GEOID"] = df["GEOID"].apply(normalize_geoid)

    df["hp"] = pd.to_numeric(df["hp"], errors="coerce")
    df["Prediction_2029"] = pd.to_numeric(
        df["Prediction_2029"],
        errors="coerce"
    )

    # Validate input before aggregation
    if df["PIN"].isna().any():
        raise ValueError(f"{category}: Missing PINs found.")

    if df["GEOID"].isna().any():
        raise ValueError(f"{category}: Missing GEOIDs found.")

    if df["PIN"].duplicated().any():
        raise ValueError(f"{category}: Duplicate PINs found.")

    if df[["hp", "Prediction_2029"]].isna().any().any():
        raise ValueError(f"{category}: Missing price values found.")

    if (df[["hp", "Prediction_2029"]] <= 0).any().any():
        raise ValueError(f"{category}: Nonpositive prices found.")

    # Each PIN contributes equally to the tract average.
    tract_data = (
        df.groupby("GEOID", as_index=False)
        .agg(
            **{
                f"{category}_Price_2024": ("hp", "mean"),
                f"{category}_Price_2029": (
                    "Prediction_2029", "mean"
                ),
                f"{category}_Matched_PIN_Count": ("PIN", "nunique"),
            }
        )
    )

    # Calculate percentage change from the two tract averages.
    change_column = f"{category}_Price_Change_Pct"

    tract_data[change_column] = calculate_percentage_change(
        tract_data,
        f"{category}_Price_2024",
        f"{category}_Price_2029"
    )

    print("Matched property records:", len(df))
    print("Unique tracts:", tract_data["GEOID"].nunique())
    print("Total matched PINs:", tract_data[
        f"{category}_Matched_PIN_Count"
    ].sum())

    return tract_data, df


# ============================================================
# 5. SINGLE-FAMILY AGGREGATION
# ============================================================

sfh_tract, sfh_matched = aggregate_property_data(
    SFH_MATCHED_FILE,
    "SFH"
)

# ============================================================
# 6. TWO-FOUR UNIT AGGREGATION
# ============================================================

twofour_tract, twofour_matched = aggregate_property_data(
    TWOFOUR_MATCHED_FILE,
    "TWOFOUR"
)

# ============================================================
# 7. LOAD AND VALIDATE INCOME DATA
# ============================================================

print("\n" + "=" * 65)
print("LOADING INCOME DATA")
print("=" * 65)

income = pd.read_excel(
    INCOME_FILE,
    sheet_name="All_Tract_Predictions",
    dtype={"GEOID": "string"}
)

income = income[
    [
        "GEOID",
        "HH_Med_Inc_E_2024",
        "HH_Med_Inc_E_2029"
    ]
].copy()

income["GEOID"] = income["GEOID"].apply(normalize_geoid)

income["HH_Med_Inc_E_2024"] = pd.to_numeric(
    income["HH_Med_Inc_E_2024"],
    errors="coerce"
)

income["HH_Med_Inc_E_2029"] = pd.to_numeric(
    income["HH_Med_Inc_E_2029"],
    errors="coerce"
)

if income["GEOID"].isna().any():
    raise ValueError("Missing GEOIDs in income dataset.")

if income["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs in income dataset.")

income["HH_Med_Inc_Change_Pct"] = calculate_percentage_change(
    income,
    "HH_Med_Inc_E_2024",
    "HH_Med_Inc_E_2029"
)

print("Income records:", len(income))
print("Unique GEOIDs:", income["GEOID"].nunique())

# ============================================================
# 8. LOAD GENTRIFICATION DATA
# ============================================================

print("\n" + "=" * 65)
print("LOADING GENTRIFICATION DATA")
print("=" * 65)

gentrification = pd.read_csv(
    GENTRIFICATION_FILE,
    dtype={"GEOID": "string"}
)

gentrification = gentrification[
    [
        "GEOID",
        "Index Category 2024",
        "Change Score",
        "Typology"
    ]
].copy()

gentrification["GEOID"] = gentrification[
    "GEOID"
].apply(normalize_geoid)

if gentrification["GEOID"].isna().any():
    raise ValueError("Missing GEOIDs in gentrification data.")

if gentrification["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs in gentrification data.")

print("Gentrification records:", len(gentrification))
print(
    "Records with missing gentrification fields:",
    gentrification[
        [
            "Index Category 2024",
            "Change Score",
            "Typology"
        ]
    ].isna().any(axis=1).sum()
)

# ============================================================
# 9. CREATE MASTER TRACT DATASET
# ============================================================

print("\n" + "=" * 65)
print("CREATING MASTER TRACT DATASET")
print("=" * 65)

# Income dataset is the base, preserving all 789 project GEOIDs.
master = income.copy()

master = master.merge(
    sfh_tract,
    on="GEOID",
    how="left",
    validate="one_to_one"
)

master = master.merge(
    twofour_tract,
    on="GEOID",
    how="left",
    validate="one_to_one"
)

master = master.merge(
    gentrification,
    on="GEOID",
    how="left",
    validate="one_to_one"
)

# Sort by GEOID for consistent output.
master = master.sort_values("GEOID").reset_index(drop=True)

# ============================================================
# 10. DATA QUALITY REPORT
# ============================================================

quality_rows = [
    {
        "Check": "Total project tracts",
        "Result": len(master),
        "Notes": "Based on income dataset"
    },
    {
        "Check": "Unique master GEOIDs",
        "Result": master["GEOID"].nunique(),
        "Notes": "Expected one row per tract"
    },
    {
        "Check": "SFH tracts with price data",
        "Result": master["SFH_Price_2024"].notna().sum(),
        "Notes": "Matched PIN aggregation"
    },
    {
        "Check": "2-4 unit tracts with price data",
        "Result": master["TWOFOUR_Price_2024"].notna().sum(),
        "Notes": "Matched PIN aggregation"
    },
    {
        "Check": "Tracts missing SFH prices",
        "Result": master["SFH_Price_2024"].isna().sum(),
        "Notes": "Not replaced with zero"
    },
    {
        "Check": "Tracts missing 2-4 unit prices",
        "Result": master["TWOFOUR_Price_2024"].isna().sum(),
        "Notes": "Not replaced with zero"
    },
    {
        "Check": "Missing 2024 income",
        "Result": master["HH_Med_Inc_E_2024"].isna().sum(),
        "Notes": "Source validation"
    },
    {
        "Check": "Missing 2029 income",
        "Result": master["HH_Med_Inc_E_2029"].isna().sum(),
        "Notes": "Source validation"
    },
    {
        "Check": "Missing 2024 gentrification category",
        "Result": master["Index Category 2024"].isna().sum(),
        "Notes": "Preserved from source"
    },
    {
        "Check": "Missing gentrification change score",
        "Result": master["Change Score"].isna().sum(),
        "Notes": "Preserved from source"
    },
    {
        "Check": "Missing gentrification typology",
        "Result": master["Typology"].isna().sum(),
        "Notes": "Preserved from source"
    },
]

quality = pd.DataFrame(quality_rows)

# ============================================================
# 11. CHECK MERGE COVERAGE
# ============================================================

if len(master) != 789:
    raise ValueError(
        f"Expected 789 master tracts, found {len(master)}."
    )

if master["GEOID"].duplicated().any():
    raise ValueError("Duplicate GEOIDs in master dataset.")

# ============================================================
# 12. ORGANIZE OUTPUT COLUMNS
# ============================================================

master_columns = [
    "GEOID",
    "SFH_Price_2024",
    "SFH_Price_2029",
    "SFH_Price_Change_Pct",
    "SFH_Matched_PIN_Count",
    "TWOFOUR_Price_2024",
    "TWOFOUR_Price_2029",
    "TWOFOUR_Price_Change_Pct",
    "TWOFOUR_Matched_PIN_Count",
    "HH_Med_Inc_E_2024",
    "HH_Med_Inc_E_2029",
    "HH_Med_Inc_Change_Pct",
    "Index Category 2024",
    "Change Score",
    "Typology",
]

master = master[master_columns]

# ============================================================
# 13. SAVE CURATED EXCEL WORKBOOK
# ============================================================

print("\n" + "=" * 65)
print("SAVING CURATED EXCEL WORKBOOK")
print("=" * 65)

with pd.ExcelWriter(
    OUTPUT_FILE,
    engine="openpyxl"
) as writer:

    master.to_excel(
        writer,
        sheet_name="Master_Tract_Data",
        index=False
    )

    sfh_tract.to_excel(
        writer,
        sheet_name="SFH_Tract_Data",
        index=False
    )

    twofour_tract.to_excel(
        writer,
        sheet_name="TwoFour_Tract_Data",
        index=False
    )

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

    quality.to_excel(
        writer,
        sheet_name="Data_Quality_Report",
        index=False
    )

    # Retain PIN-level matched records for traceability.
    sfh_matched.to_excel(
        writer,
        sheet_name="SFH_Matched_PINs",
        index=False
    )

    twofour_matched.to_excel(
        writer,
        sheet_name="TwoFour_Matched_PINs",
        index=False
    )

# ============================================================
# 14. FINAL SUMMARY
# ============================================================

print("\n" + "=" * 65)
print("CURATED DATA GENERATION COMPLETED")
print("=" * 65)

print("\nMaster dataset shape:", master.shape)
print("Unique master tracts:", master["GEOID"].nunique())

print("\nData quality report:")
print(quality.to_string(index=False))

print("\nOutput file:")
print(OUTPUT_FILE)
