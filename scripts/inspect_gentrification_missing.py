
from pathlib import Path
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

file_path = RAW_DIR / "change_scores.csv"

df = pd.read_csv(file_path, dtype={"GEOID": "string"})

required_columns = [
    "Index Category 2024",
    "Change Score",
    "Typology"
]

missing_mask = df[required_columns].isna().any(axis=1)

missing_records = df.loc[missing_mask].copy()

print("\nINCOMPLETE GENTRIFICATION RECORDS")
print("=" * 60)

for _, row in missing_records.iterrows():

    print(f"\nGEOID: {row['GEOID']}")

    for column in required_columns:
        value = row[column]
        print(f"{column}: {value}")

    missing_fields = [
        col for col in required_columns
        if pd.isna(row[col])
    ]

    print("Missing fields:", ", ".join(missing_fields))

print("\nSUMMARY")
print("=" * 60)
print("Incomplete records:", len(missing_records))

print("\nMissing values by field:")
print(df[required_columns].isna().sum())

output_path = OUTPUT_DIR / "gentrification_missing_records.xlsx"

missing_records.to_excel(
    output_path,
    index=False
)

print("\nSaved incomplete records to:", output_path)
