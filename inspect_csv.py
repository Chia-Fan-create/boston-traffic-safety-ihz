"""
inspect_csv.py
Purpose: Quickly inspect the structure of a large CSV file and optionally split it
         into smaller files that can be opened in Excel.

Usage:
1. Place this script in the same folder as final_acs.csv
2. Run: python inspect_csv.py
"""

import pandas as pd
import os

# ============ Configuration ============
FILE_NAME = "final_acs.csv"
ROWS_PER_CHUNK = 100000  # Rows per split file (Excel limit is ~1,048,576)
# =======================================

print("=" * 60)
print(f"Reading {FILE_NAME} ...")
print("=" * 60)

# File size
file_size_mb = os.path.getsize(FILE_NAME) / (1024 * 1024)
print(f"\nFile size: {file_size_mb:.1f} MB")

# Read first 5 rows to inspect structure
df_preview = pd.read_csv(FILE_NAME, nrows=5, low_memory=False)
print(f"\nNumber of columns: {len(df_preview.columns)}")
print(f"\n===== All column names =====")
for i, col in enumerate(df_preview.columns, 1):
    print(f"  {i:3d}. {col}")

print(f"\n===== First 5 rows =====")
print(df_preview.to_string())

# Count total rows using chunked reading (avoids loading entire file into memory)
print(f"\nCounting total rows (this may take a few seconds)...")
total_rows = 0
for chunk in pd.read_csv(FILE_NAME, chunksize=50000, low_memory=False):
    total_rows += len(chunk)
print(f"Total rows: {total_rows:,}")

# Check date range (if date-related columns exist)
print(f"\nChecking data year range...")
df_sample = pd.read_csv(FILE_NAME, nrows=1000, low_memory=False)
date_cols = [c for c in df_sample.columns if any(kw in c.lower() for kw in ['date', 'year', 'open_dt', 'closed_dt'])]
if date_cols:
    print(f"Date-related columns found: {date_cols}")
    # Use chunked reading to find year range
    years_found = set()
    for chunk in pd.read_csv(FILE_NAME, chunksize=50000, usecols=[date_cols[0]], low_memory=False):
        col = chunk[date_cols[0]].dropna().astype(str)
        for val in col.head(100):  # Sample first 100 values per chunk
            try:
                yr = pd.to_datetime(val).year
                years_found.add(yr)
            except:
                pass
    if years_found:
        print(f"Data year range: {min(years_found)} ~ {max(years_found)}")
else:
    print("No obvious date columns found")

# Ask whether to split
print(f"\n{'=' * 60}")
print(f"Total rows: {total_rows:,}, rows per split file: {ROWS_PER_CHUNK:,}")
num_chunks = (total_rows // ROWS_PER_CHUNK) + (1 if total_rows % ROWS_PER_CHUNK else 0)
print(f"This will produce {num_chunks} files")

answer = input("\nSplit into smaller files? (y/n): ").strip().lower()
if answer == 'y':
    print("\nSplitting...")
    for i, chunk in enumerate(pd.read_csv(FILE_NAME, chunksize=ROWS_PER_CHUNK, low_memory=False)):
        out_name = f"final_acs_part{i+1}.csv"
        chunk.to_csv(out_name, index=False)
        print(f"  Created: {out_name} ({len(chunk):,} rows)")
    print(f"\nDone! {num_chunks} files created")
else:
    print("\nSkipped splitting.")

print("\n===== Complete =====")
print("Please paste the 'All column names' and 'First 5 rows' output to Claude!")
