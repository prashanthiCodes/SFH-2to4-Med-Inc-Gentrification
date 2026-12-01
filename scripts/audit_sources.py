
from pathlib import Path
import pandas as pd
import numpy as np

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. SOURCE FILES
# --------------------------------------------------

DATASETS = {
    "SFH": {
        "actual_file": "SFH_Sales_Merged_ACS_2024 (2).xlsx",
        "prediction_file": "SFH_ACS_Bins_hp_Predictions_CommonPIN (2).xlsx",
        "prediction_sheet": "Final_2029_Predictions",
    },
    "TWOFOUR": {
        "actual_file": "TWOFOUR_Sales_Merged_ACS_2024 (2).xlsx",
        "prediction_file": "2-4_ACS_Bins_hp_Predictions_CommonPIN (1).xlsx",
        "prediction_sheet": "Final_2029_Predictions",
    },
}

# --------------------------------------------------
# 3. HELPER FUNCTIONS
# --------------------------------------------------

def normalize_pin(value):
    """Preserve PIN as a string and restore leading zeros."""
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    # Handle Excel numeric values such as 12345.0
    if value.endswith(".0"):
        value = value[:-2]

    # Reject unexpected non-digit PIN values
    if not value.isdigit():
        return pd.NA

    # PINs in these files are expected to be 14 digits
    if len(value) <= 14:
        return value.zfill(14)

    return pd.NA


def normalize_geoid(value):
    """Convert tract GEOID to an 11-character string."""
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    if not value.isdigit() or len(value) > 11:
        return pd.NA

    return value.zfill(11)


def check_file(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing source file: {path}")


# --------------------------------------------------
# 4. AUDIT EACH PROPERTY CATEGORY
# --------------------------------------------------

summary_rows = []
matched_records = {}
detail_sheets = {}

for category, config in DATASETS.items():

    print("\n" + "=" * 65)
    print(f"PROCESSING: {category}")
    print("=" * 65)

    actual_path = RAW_DIR / config["actual_file"]
    prediction_path = RAW_DIR / config["prediction_file"]

    check_file(actual_path)
    check_file(prediction_path)

    # Read actual 2024 prices
    actual = pd.read_excel(
        actual_path,
        sheet_name="Sheet1",
        usecols=["PIN", "hp", "TRACT_FIPS_2020"],
        dtype={"PIN": "string", "TRACT_FIPS_2020": "string"},
    )

    # Read 2029 predictions
    predictions = pd.read_excel(
        prediction_path,
        sheet_name=config["prediction_sheet"],
        usecols=["PIN", "Prediction_2029"],
        dtype={"PIN": "string"},
    )

    # Normalize identifiers
    actual["PIN"] = actual["PIN"].apply(normalize_pin)
    predictions["PIN"] = predictions["PIN"].apply(normalize_pin)

    actual["GEOID"] = actual["TRACT_FIPS_2020"].apply(
        normalize_geoid
    )

    # Convert price fields to numeric
    actual["hp"] = pd.to_numeric(actual["hp"], errors="coerce")
    predictions["Prediction_2029"] = pd.to_numeric(
        predictions["Prediction_2029"],
        errors="coerce"
    )

    # --------------------------------------------------
    # DUPLICATE CHECKS
    # --------------------------------------------------

    actual_duplicates = actual[
        actual["PIN"].notna()
        & actual["PIN"].duplicated(keep=False)
    ].copy()

    prediction_duplicates = predictions[
        predictions["PIN"].notna()
        & predictions["PIN"].duplicated(keep=False)
    ].copy()

    # --------------------------------------------------
    # MISSING / INVALID VALUE CHECKS
    # --------------------------------------------------

    actual_missing_pin = actual[actual["PIN"].isna()]
    prediction_missing_pin = predictions[
        predictions["PIN"].isna()
    ]

    actual_missing_price = actual[actual["hp"].isna()]
    prediction_missing_price = predictions[
        predictions["Prediction_2029"].isna()
    ]

    actual_nonpositive_price = actual[
        actual["hp"].notna() & (actual["hp"] <= 0)
    ]

    prediction_nonpositive_price = predictions[
        predictions["Prediction_2029"].notna()
        & (predictions["Prediction_2029"] <= 0)
    ]

    missing_geoid = actual[actual["GEOID"].isna()]

    # --------------------------------------------------
    # MATCH PINs
    # --------------------------------------------------

    matched = pd.DataFrame()
    unmatched_actual = pd.DataFrame()
    unmatched_prediction = pd.DataFrame()

    can_match = (
        not actual["PIN"].isna().any()
        and not predictions["PIN"].isna().any()
        and not actual["PIN"].duplicated().any()
        and not predictions["PIN"].duplicated().any()
    )

    if can_match:

        matched = actual.merge(
            predictions,
            on="PIN",
            how="inner",
            validate="one_to_one",
        )

        unmatched_actual = actual[
            ~actual["PIN"].isin(predictions["PIN"])
        ]

        unmatched_prediction = predictions[
            ~predictions["PIN"].isin(actual["PIN"])
        ]

        matched_records[category] = matched.copy()

    else:
        print(
            "WARNING: Matching was not performed because "
            "PINs are missing or duplicated."
        )

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    summary = {
        "Category": category,
        "Actual_Rows": len(actual),
        "Prediction_Rows": len(predictions),
        "Actual_Unique_PINs": actual["PIN"].nunique(),
        "Prediction_Unique_PINs": predictions["PIN"].nunique(),
        "Actual_Duplicate_PIN_Rows": len(actual_duplicates),
        "Prediction_Duplicate_PIN_Rows": len(prediction_duplicates),
        "Actual_Missing_PIN_Rows": len(actual_missing_pin),
        "Prediction_Missing_PIN_Rows": len(prediction_missing_pin),
        "Matched_PINs": len(matched),
        "Unmatched_Actual_PINs": len(unmatched_actual),
        "Unmatched_Prediction_PINs": len(unmatched_prediction),
        "Missing_2024_Prices": len(actual_missing_price),
        "Missing_2029_Predictions": len(prediction_missing_price),
        "Nonpositive_2024_Prices": len(actual_nonpositive_price),
        "Nonpositive_2029_Predictions": len(prediction_nonpositive_price),
        "Missing_GEOIDs": len(missing_geoid),
        "Unique_Tracts_in_Actual": actual["GEOID"].nunique(),
    }

    summary_rows.append(summary)

    # --------------------------------------------------
    # DETAIL SHEETS
    # --------------------------------------------------

    detail_sheets[f"{category}_Matched"] = matched
    detail_sheets[f"{category}_Unmatched_Actual"] = unmatched_actual
    detail_sheets[f"{category}_Unmatched_Pred"] = unmatched_prediction
    detail_sheets[f"{category}_Actual_Duplicates"] = actual_duplicates
    detail_sheets[f"{category}_Pred_Duplicates"] = prediction_duplicates
    detail_sheets[f"{category}_Missing_GEOID"] = missing_geoid
    detail_sheets[f"{category}_Invalid_Actual"] = pd.concat(
        [actual_missing_price, actual_nonpositive_price]
    ).drop_duplicates()
    detail_sheets[f"{category}_Invalid_Pred"] = pd.concat(
        [prediction_missing_price, prediction_nonpositive_price]
    ).drop_duplicates()

    print(f"Actual records: {len(actual):,}")
    print(f"Prediction records: {len(predictions):,}")
    print(f"Matched PINs: {len(matched):,}")
    print(f"Unmatched actual PINs: {len(unmatched_actual):,}")
    print(f"Unmatched prediction PINs: {len(unmatched_prediction):,}")
    print(f"Duplicate actual PIN rows: {len(actual_duplicates):,}")
    print(f"Duplicate prediction PIN rows: {len(prediction_duplicates):,}")
    print(f"Missing 2024 prices: {len(actual_missing_price):,}")
    print(f"Missing 2029 predictions: {len(prediction_missing_price):,}")
    print(f"Missing tract GEOIDs: {len(missing_geoid):,}")


# --------------------------------------------------
# 5. SAVE AUDIT REPORT
# --------------------------------------------------

summary_df = pd.DataFrame(summary_rows)

report_path = OUTPUT_DIR / "source_audit_report.xlsx"

with pd.ExcelWriter(report_path, engine="openpyxl") as writer:

    summary_df.to_excel(
        writer,
        sheet_name="Summary",
        index=False
    )

    for sheet_name, df in detail_sheets.items():

        # Excel worksheet names cannot exceed 31 characters
        safe_name = sheet_name[:31]

        if df.empty:
            pd.DataFrame(
                {"Result": ["No records found"]}
            ).to_excel(
                writer,
                sheet_name=safe_name,
                index=False
            )
        else:
            df.to_excel(
                writer,
                sheet_name=safe_name,
                index=False
            )


# --------------------------------------------------
# 6. SAVE MATCHED PIN DATA
# --------------------------------------------------

for category, df in matched_records.items():

    output_path = (
        OUTPUT_DIR / f"{category}_matched_PIN_records.csv"
    )

    df.to_csv(output_path, index=False)


# --------------------------------------------------
# 7. FINAL OUTPUT
# --------------------------------------------------

print("\n" + "=" * 65)
print("SOURCE DATA AUDIT COMPLETED")
print("=" * 65)

print(summary_df.to_string(index=False))

print(f"\nAudit report saved to:\n{report_path}")

print(f"\nProcessed data folder:\n{OUTPUT_DIR}")
