"""
crash_preprocess.py
Purpose: Complete MassDOT Crash Data 2011-2025 preprocessing pipeline

Usage:
1. Place this script in the parent folder containing the crash data
2. Run: python crash_preprocess.py

Expected folder structure:
    your_folder/
    ├── crash_preprocess.py   <- this script
    ├── 2011/
    │   ├── 2011_Crashes.csv
    │   └── ...
    ├── 2012/
    │   ├── 2012_Crashes.csv
    │   └── ...
    └── 2025/
        ├── 2025_Crashes.csv
        └── ...

Output:
    your_folder/output/
    ├── boston_crashes_2011_2025.csv          <- cleaned full dataset
    ├── boston_crashes_by_neighborhood.csv    <- neighborhood-level summary (for invisible hazard zone)
    ├── boston_crashes_by_year.csv            <- yearly summary
    └── crash_cleaning_report.txt           <- cleaning report
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime

# ============ Configuration ============
YEARS = range(2011, 2026)  # 2011 to 2025
OUTPUT_DIR = "output"
# =======================================

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize report logging
report_lines = []
def log(msg):
    print(msg)
    report_lines.append(msg)

log("=" * 70)
log(f"MassDOT Crash Data Preprocessing Pipeline")
log(f"Execution time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
log("=" * 70)

# ============================================================
# STEP 1: Merge all years
# ============================================================
log("\n[STEP 1] Merging CSV files from 2011-2025...")

# Keep only necessary columns to reduce memory usage
KEEP_COLS = [
    'CRASH_NUMB', 'CITY_TOWN_NAME', 'CRASH_DATE_TEXT', 'CRASH_TIME',
    'CRASH_DATETIME', 'CRASH_HOUR', 'CRASH_SEVERITY_DESCR',
    'MAX_INJR_SVRTY_CL', 'NUMB_VEHC', 'NUMB_NONFATAL_INJR',
    'NUMB_FATAL_INJR', 'MANR_COLL_DESCR', 'AMBNT_LIGHT_DESCR',
    'WEATH_COND_DESCR', 'ROAD_SURF_COND_DESCR',
    'RDWY', 'NEAR_INT_RDWY', 'STREET_NUMB',
    'LAT', 'LON', 'YEAR',
    'NON_MTRST_TYPE_CL', 'SPEED_LIMIT',
    'LCLTY_NAME', 'STREETNAME', 'FROMSTREETNAME', 'TOSTREETNAME', 'CITY'
]

all_dfs = []
for year in YEARS:
    # Try multiple possible file names
    candidates = [
        os.path.join(str(year), f"{year}_Crashes.csv"),
        os.path.join(str(year), "Crash.csv"),
        os.path.join(str(year), f"{year}_crashes.csv"),
        os.path.join(str(year), "crash.csv"),
    ]
    csv_path = None
    for c in candidates:
        if os.path.exists(c):
            csv_path = c
            break
    
    if csv_path is None:
        log(f"  [WARNING] No CSV found in {year}/ folder, skipping")
        continue
    
    df = pd.read_csv(csv_path, low_memory=False)
    # Keep only columns that exist in the dataset
    existing_cols = [c for c in KEEP_COLS if c in df.columns]
    df = df[existing_cols]
    all_dfs.append(df)
    log(f"  [OK] {year}: {len(df):,} crashes loaded (from {os.path.basename(csv_path)})")

df_all = pd.concat(all_dfs, ignore_index=True)
log(f"\n  Total records after merge: {len(df_all):,}")

# ============================================================
# STEP 2: Filter Boston only
# ============================================================
log("\n[STEP 2] Filtering crash records for Boston...")

# MassDOT uses CITY_TOWN_NAME, LCLTY_NAME, and CITY to label municipalities
# Apply triple check to capture all Boston records
boston_mask = (
    (df_all['CITY_TOWN_NAME'].str.upper().str.strip() == 'BOSTON') |
    (df_all.get('CITY', pd.Series(dtype=str)).str.upper().str.strip() == 'BOSTON') |
    (df_all.get('LCLTY_NAME', pd.Series(dtype=str)).str.upper().str.strip() == 'BOSTON')
)

df_boston = df_all[boston_mask].copy()
log(f"  Statewide total: {len(df_all):,}")
log(f"  Boston records:  {len(df_boston):,}")
log(f"  Boston share:    {len(df_boston)/len(df_all)*100:.1f}%")

# Free memory
del df_all
del all_dfs

# ============================================================
# STEP 3: Parse coordinates & validate
# ============================================================
log("\n[STEP 3] Cleaning and validating coordinates...")

df_boston['LAT'] = pd.to_numeric(df_boston['LAT'], errors='coerce')
df_boston['LON'] = pd.to_numeric(df_boston['LON'], errors='coerce')

before = len(df_boston)
# Approximate bounding box for Boston: LAT 42.2-42.42, LON -71.2 to -70.9
invalid_coords = (
    df_boston['LAT'].isna() | df_boston['LON'].isna() |
    (df_boston['LAT'] < 42.2) | (df_boston['LAT'] > 42.42) |
    (df_boston['LON'] < -71.2) | (df_boston['LON'] > -70.9)
)
n_invalid = invalid_coords.sum()
log(f"  Invalid/missing/out-of-range coordinates: {n_invalid:,} ({n_invalid/before*100:.1f}%)")
log(f"  Records with valid coordinates: {before - n_invalid:,}")

# Flag invalid coordinates but keep all records
df_boston['has_valid_coords'] = ~invalid_coords

# ============================================================
# STEP 4: Parse datetime & extract time features
# ============================================================
log("\n[STEP 4] Parsing datetime fields...")

# Primary: parse CRASH_DATETIME, then strip timezone to avoid mixing tz-aware and tz-naive
df_boston['crash_datetime'] = pd.to_datetime(df_boston['CRASH_DATETIME'], errors='coerce', utc=True)
df_boston['crash_datetime'] = df_boston['crash_datetime'].dt.tz_localize(None)

# Fallback 1: use CRASH_DATE_TEXT for rows where CRASH_DATETIME failed
if 'CRASH_DATE_TEXT' in df_boston.columns:
    mask_missing = df_boston['crash_datetime'].isna()
    fallback_dt = pd.to_datetime(df_boston.loc[mask_missing, 'CRASH_DATE_TEXT'], errors='coerce')
    df_boston.loc[mask_missing, 'crash_datetime'] = fallback_dt
    n_recovered_1 = mask_missing.sum() - df_boston['crash_datetime'].isna().sum()
    log(f"  Recovered {n_recovered_1:,} rows using CRASH_DATE_TEXT fallback")

df_boston['crash_year'] = df_boston['crash_datetime'].dt.year
df_boston['crash_month'] = df_boston['crash_datetime'].dt.month
df_boston['crash_dayofweek'] = df_boston['crash_datetime'].dt.dayofweek  # 0=Mon, 6=Sun
df_boston['crash_hour_num'] = df_boston['crash_datetime'].dt.hour

# Fallback 2: use YEAR column for rows still missing crash_year
if 'YEAR' in df_boston.columns:
    mask_no_year = df_boston['crash_year'].isna() & df_boston['YEAR'].notna()
    df_boston.loc[mask_no_year, 'crash_year'] = df_boston.loc[mask_no_year, 'YEAR']
    n_recovered_2 = mask_no_year.sum()
    log(f"  Recovered {n_recovered_2:,} rows using YEAR column fallback")

log(f"  Datetime parsed successfully: {df_boston['crash_datetime'].notna().sum():,}")
log(f"  Datetime still missing:       {df_boston['crash_datetime'].isna().sum():,}")
log(f"  Year available (incl. fallback): {df_boston['crash_year'].notna().sum():,}")

# Year distribution
log("\n  Crash count by year:")
year_counts = df_boston['crash_year'].value_counts().sort_index()
for yr, cnt in year_counts.items():
    log(f"    {int(yr)}: {cnt:,}")

# ============================================================
# STEP 5: Standardize severity categories
# ============================================================
log("\n[STEP 5] Standardizing crash severity categories...")

severity_map = {
    'Fatal injury': 'Fatal',
    'Non-fatal injury': 'Non-fatal injury',
    'Property damage only (none injured)': 'Property damage only',
    'Not Reported': 'Unknown',
    'Unknown': 'Unknown'
}

df_boston['severity_clean'] = df_boston['CRASH_SEVERITY_DESCR'].map(severity_map)
df_boston['severity_clean'] = df_boston['severity_clean'].fillna('Unknown')

log("  Severity distribution:")
for sev, cnt in df_boston['severity_clean'].value_counts().items():
    log(f"    {sev}: {cnt:,} ({cnt/len(df_boston)*100:.1f}%)")

# Create numeric severity score for analysis
severity_score = {'Fatal': 3, 'Non-fatal injury': 2, 'Property damage only': 1, 'Unknown': 0}
df_boston['severity_score'] = df_boston['severity_clean'].map(severity_score)

# ============================================================
# STEP 6: Assign neighborhood based on coordinates
# ============================================================
log("\n[STEP 6] Assigning neighborhoods based on coordinates...")

# Approximate bounding boxes for Boston neighborhoods
# Note: This is a simplified approach using rectangular boundaries.
# For precise spatial assignment, use a shapefile with GeoPandas spatial join.
NEIGHBORHOODS = {
    'Downtown/Financial District': {'lat': (42.353, 42.362), 'lon': (-71.065, -71.050)},
    'North End': {'lat': (42.362, 42.370), 'lon': (-71.060, -71.045)},
    'Charlestown': {'lat': (42.370, 42.395), 'lon': (-71.075, -71.048)},
    'Beacon Hill': {'lat': (42.355, 42.362), 'lon': (-71.075, -71.060)},
    'Back Bay': {'lat': (42.347, 42.355), 'lon': (-71.085, -71.065)},
    'South End': {'lat': (42.335, 42.347), 'lon': (-71.080, -71.060)},
    'Fenway': {'lat': (42.340, 42.350), 'lon': (-71.105, -71.085)},
    'South Boston': {'lat': (42.325, 42.345), 'lon': (-71.060, -71.030)},
    'Seaport': {'lat': (42.340, 42.355), 'lon': (-71.055, -71.030)},
    'Chinatown': {'lat': (42.348, 42.355), 'lon': (-71.065, -71.055)},
    'Roxbury': {'lat': (42.310, 42.335), 'lon': (-71.095, -71.065)},
    'Dorchester': {'lat': (42.280, 42.320), 'lon': (-71.085, -71.040)},
    'Mattapan': {'lat': (42.260, 42.280), 'lon': (-71.105, -71.075)},
    'Jamaica Plain': {'lat': (42.295, 42.325), 'lon': (-71.125, -71.095)},
    'Roslindale': {'lat': (42.275, 42.295), 'lon': (-71.140, -71.110)},
    'West Roxbury': {'lat': (42.270, 42.295), 'lon': (-71.170, -71.135)},
    'Hyde Park': {'lat': (42.240, 42.270), 'lon': (-71.135, -71.100)},
    'Brighton': {'lat': (42.340, 42.360), 'lon': (-71.170, -71.130)},
    'Allston': {'lat': (42.350, 42.365), 'lon': (-71.140, -71.120)},
    'East Boston': {'lat': (42.365, 42.395), 'lon': (-71.040, -70.990)},
    'Longwood': {'lat': (42.335, 42.345), 'lon': (-71.110, -71.095)},
}

def assign_neighborhood(lat, lon):
    """Assign a neighborhood based on lat/lon bounding boxes."""
    if pd.isna(lat) or pd.isna(lon):
        return 'Unknown'
    for name, bounds in NEIGHBORHOODS.items():
        if (bounds['lat'][0] <= lat <= bounds['lat'][1] and
            bounds['lon'][0] <= lon <= bounds['lon'][1]):
            return name
    return 'Other Boston'

log("  Assigning neighborhoods (this may take a few minutes)...")
df_boston['neighborhood_assigned'] = df_boston.apply(
    lambda row: assign_neighborhood(row['LAT'], row['LON']), axis=1
)

log("  Neighborhood distribution:")
for nb, cnt in df_boston['neighborhood_assigned'].value_counts().head(25).items():
    log(f"    {nb}: {cnt:,}")

# ============================================================
# STEP 7: Save cleaned dataset
# ============================================================
log("\n[STEP 7] Saving cleaned dataset...")

# Select output columns
output_cols = [
    'CRASH_NUMB', 'crash_datetime', 'crash_year', 'crash_month',
    'crash_dayofweek', 'crash_hour_num',
    'severity_clean', 'severity_score',
    'NUMB_VEHC', 'NUMB_NONFATAL_INJR', 'NUMB_FATAL_INJR',
    'MANR_COLL_DESCR', 'AMBNT_LIGHT_DESCR', 'WEATH_COND_DESCR',
    'ROAD_SURF_COND_DESCR', 'SPEED_LIMIT',
    'LAT', 'LON', 'has_valid_coords',
    'neighborhood_assigned',
    'RDWY', 'STREETNAME', 'NEAR_INT_RDWY',
    'NON_MTRST_TYPE_CL'
]
# Keep only columns that exist
output_cols = [c for c in output_cols if c in df_boston.columns]

df_output = df_boston[output_cols].copy()
out_path = os.path.join(OUTPUT_DIR, "boston_crashes_2011_2025.csv")
df_output.to_csv(out_path, index=False)
log(f"  [OK] Full dataset saved: {out_path} ({len(df_output):,} rows)")

# ============================================================
# STEP 8: Generate summary statistics (for invisible hazard zone analysis)
# ============================================================
log("\n[STEP 8] Generating summary statistics...")

# --- 8a: By neighborhood and year (for merging with 311) ---
df_valid = df_boston[df_boston['has_valid_coords']].copy()

neighborhood_stats = df_valid.groupby(['neighborhood_assigned', 'crash_year']).agg(
    total_crashes=('CRASH_NUMB', 'count'),
    fatal_crashes=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    injury_crashes=('NUMB_NONFATAL_INJR', lambda x: (x > 0).sum()),
    total_fatalities=('NUMB_FATAL_INJR', 'sum'),
    total_injuries=('NUMB_NONFATAL_INJR', 'sum'),
    avg_severity_score=('severity_score', 'mean'),
).reset_index()

out_nb = os.path.join(OUTPUT_DIR, "boston_crashes_by_neighborhood.csv")
neighborhood_stats.to_csv(out_nb, index=False)
log(f"  [OK] Neighborhood summary saved: {out_nb} ({len(neighborhood_stats):,} rows)")

# --- 8b: By year ---
year_stats = df_valid.groupby('crash_year').agg(
    total_crashes=('CRASH_NUMB', 'count'),
    fatal_crashes=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    injury_crashes=('NUMB_NONFATAL_INJR', lambda x: (x > 0).sum()),
    total_fatalities=('NUMB_FATAL_INJR', 'sum'),
    total_injuries=('NUMB_NONFATAL_INJR', 'sum'),
    avg_severity_score=('severity_score', 'mean'),
).reset_index()

out_yr = os.path.join(OUTPUT_DIR, "boston_crashes_by_year.csv")
year_stats.to_csv(out_yr, index=False)
log(f"  [OK] Yearly summary saved: {out_yr}")

log("\n  Yearly trend:")
for _, row in year_stats.iterrows():
    log(f"    {int(row['crash_year'])}: {int(row['total_crashes']):,} crashes, "
        f"{int(row['fatal_crashes'])} fatal, {int(row['injury_crashes'])} injury")

# ============================================================
# Save cleaning report
# ============================================================
report_path = os.path.join(OUTPUT_DIR, "crash_cleaning_report.txt")
with open(report_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(report_lines))
log(f"\n[OK] Cleaning report saved: {report_path}")

log("\n" + "=" * 70)
log("Pipeline complete!")
log(f"Output directory: {OUTPUT_DIR}/")
log("  - boston_crashes_2011_2025.csv       (full cleaned dataset)")
log("  - boston_crashes_by_neighborhood.csv (neighborhood-level summary)")
log("  - boston_crashes_by_year.csv         (yearly summary)")
log("  - crash_cleaning_report.txt         (cleaning report)")
log("")
log("Next step: Merge the neighborhood summary with 311 data")
log("           to construct the invisible hazard zone 2x2 matrix.")
log("=" * 70)
