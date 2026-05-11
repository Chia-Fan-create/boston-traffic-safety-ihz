"""
merge_and_classify.py
Purpose: Merge 311 complaint data with MassDOT crash data at the neighborhood-year level,
         then classify neighborhoods into the Invisible Hazard Zone 2x2 matrix.

Framework:
    The 2x2 matrix classifies neighborhoods by:
    - X-axis: 311 complaint rate (high / low)
    - Y-axis: Crash rate (high / low)

    Quadrants:
    ┌─────────────────────────┬─────────────────────────┐
    │  HIGH crash, LOW 311    │  HIGH crash, HIGH 311   │
    │  = INVISIBLE HAZARD     │  = VISIBLE DANGER       │
    │    ZONE                 │    (known hotspot)       │
    ├─────────────────────────┼─────────────────────────┤
    │  LOW crash, LOW 311     │  LOW crash, HIGH 311    │
    │  = QUIET & SAFE         │  = VOCAL & SAFE         │
    │    (low risk)           │    (civic engagement)   │
    └─────────────────────────┴─────────────────────────┘

Usage:
1. Update the file paths in the Configuration section below
2. Run: python merge_and_classify.py

Input files:
    - final_acs.csv           (311 + ACS merged data from S2)
    - boston_crashes_by_neighborhood.csv  (crash summary from crash_preprocess.py)

Output:
    output/
    ├── neighborhood_year_merged.csv        <- full merged dataset
    ├── hazard_zone_classification.csv      <- 2x2 classification results
    ├── hazard_zone_summary.csv             <- summary statistics per quadrant
    └── merge_report.txt                    <- processing report
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime

# ============ Configuration ============
# Update these paths to match your file locations

# Path to S2's merged 311 + ACS file
PATH_311 = "final_acs.csv"

# Path to crash neighborhood summary (output from crash_preprocess.py)
PATH_CRASH = "output/boston_crashes_by_neighborhood.csv"

# Output directory
OUTPUT_DIR = "output"

# Threshold method: 'median' or 'mean'
THRESHOLD_METHOD = "median"
# =======================================

os.makedirs(OUTPUT_DIR, exist_ok=True)

report_lines = []
def log(msg):
    print(msg)
    report_lines.append(msg)

log("=" * 70)
log("311 x Crash Merge & Invisible Hazard Zone Classification")
log(f"Execution time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
log("=" * 70)

# ============================================================
# STEP 1: Aggregate 311 data by neighborhood and year
# ============================================================
log("\n[STEP 1] Aggregating 311 data by neighborhood and year...")
log("  (Reading 3M+ rows in chunks, this may take a few minutes...)")

# Define which 311 categories are transportation/safety-related
TRANSPORT_SAFETY_SUBJECTS = [
    'Transportation - Traffic Division',
    'Transportation - Loss of Use',
]
TRANSPORT_SAFETY_REASONS = [
    'Enforcement & Abandoned Vehicles',
    'Highway Maintenance',
    'Street Cleaning',
    'Street Lights',
    'Sidewalk Cover / Manhole',
    'Signs & Signals',
    'Traffic Signal',
    'Pothole',
]
TRANSPORT_SAFETY_TYPES = [
    'Pothole',
    'Request for Pothole Repair',
    'Street Light Outages',
    'Traffic Signal',
    'Sidewalk Repair',
    'Sign Repair',
    'Abandoned Vehicles',
    'Parking Enforcement',
    'Roadway Repair',
]

# Read in chunks to handle large file
cols_needed = [
    'case_enquiry_id', 'open_dt', 'subject', 'reason', 'type',
    'neighborhood', 'location_zipcode', 'latitude', 'longitude',
    'on_time', 'case_status',
    'EST_POP', 'EST_MEDIAN_HOUSEHOLD_INCOME',
    'EST_RACE_WHITE', 'EST_RACE_BLACK_AFRICAN', 'EST_RACE_ASIAN',
    'EST_RACE_TOTAL',
]

neighborhood_311_records = []
chunk_count = 0
total_rows = 0

for chunk in pd.read_csv(PATH_311, chunksize=100000, low_memory=False, usecols=cols_needed):
    chunk_count += 1
    total_rows += len(chunk)
    
    # Force numeric conversion for ACS columns (some values may be stored as strings)
    chunk['EST_POP'] = pd.to_numeric(chunk['EST_POP'], errors='coerce')
    chunk['EST_MEDIAN_HOUSEHOLD_INCOME'] = pd.to_numeric(chunk['EST_MEDIAN_HOUSEHOLD_INCOME'], errors='coerce')
    
    # Parse year from open_dt
    chunk['year'] = pd.to_datetime(chunk['open_dt'], errors='coerce').dt.year
    
    # Flag transportation/safety-related complaints
    chunk['is_transport_safety'] = (
        chunk['subject'].isin(TRANSPORT_SAFETY_SUBJECTS) |
        chunk['reason'].isin(TRANSPORT_SAFETY_REASONS) |
        chunk['type'].isin(TRANSPORT_SAFETY_TYPES)
    )
    
    # Aggregate by neighborhood and year
    agg = chunk.groupby(['neighborhood', 'year']).agg(
        total_311_complaints=('case_enquiry_id', 'count'),
        transport_safety_complaints=('is_transport_safety', 'sum'),
        pct_on_time=('on_time', lambda x: (x == 'ONTIME').mean()),
        avg_population=('EST_POP', 'mean'),
        avg_median_income=('EST_MEDIAN_HOUSEHOLD_INCOME', 'mean'),
    ).reset_index()
    
    neighborhood_311_records.append(agg)
    
    if chunk_count % 5 == 0:
        log(f"  Processed {total_rows:,} rows...")

log(f"  Total 311 rows processed: {total_rows:,}")

# Combine all chunk aggregations and re-aggregate
df_311 = pd.concat(neighborhood_311_records, ignore_index=True)
df_311 = df_311.groupby(['neighborhood', 'year']).agg(
    total_311_complaints=('total_311_complaints', 'sum'),
    transport_safety_complaints=('transport_safety_complaints', 'sum'),
    pct_on_time=('pct_on_time', 'mean'),
    avg_population=('avg_population', 'mean'),
    avg_median_income=('avg_median_income', 'mean'),
).reset_index()

log(f"  Unique neighborhoods in 311 data: {df_311['neighborhood'].nunique()}")
log(f"  Year range: {int(df_311['year'].min())} - {int(df_311['year'].max())}")

# Show neighborhood names for reference
log("\n  311 neighborhood names:")
for nb in sorted(df_311['neighborhood'].dropna().unique()):
    log(f"    - {nb}")

# ============================================================
# STEP 2: Load crash neighborhood summary
# ============================================================
log("\n[STEP 2] Loading crash neighborhood summary...")

df_crash = pd.read_csv(PATH_CRASH)
log(f"  Crash summary rows: {len(df_crash):,}")
log(f"  Columns: {list(df_crash.columns)}")

# Show crash neighborhood names for reference
log("\n  Crash neighborhood names:")
for nb in sorted(df_crash['neighborhood_assigned'].dropna().unique()):
    log(f"    - {nb}")

# ============================================================
# STEP 3: Harmonize neighborhood names between 311 and crash
# ============================================================
log("\n[STEP 3] Harmonizing neighborhood names...")

# 311 data uses specific neighborhood names; crash data uses bounding-box-assigned names
# Create a mapping from 311 names to crash names
NEIGHBORHOOD_MAP_311_TO_CRASH = {
    # Direct matches
    'Allston': 'Allston',
    'Back Bay': 'Back Bay',
    'Beacon Hill': 'Beacon Hill',
    'Brighton': 'Brighton',
    'Charlestown': 'Charlestown',
    'Chinatown': 'Chinatown',
    'Dorchester': 'Dorchester',
    'Downtown / Financial District': 'Downtown/Financial District',
    'East Boston': 'East Boston',
    'Hyde Park': 'Hyde Park',
    'Jamaica Plain': 'Jamaica Plain',
    'Mattapan': 'Mattapan',
    'North End': 'North End',
    'Roslindale': 'Roslindale',
    'Roxbury': 'Roxbury',
    'South Boston': 'South Boston',
    'South End': 'South End',
    'West Roxbury': 'West Roxbury',
    # Compound / alternate 311 names -> crash neighborhood
    'Allston / Brighton': 'Allston/Brighton',  # will be split below
    'South Boston / South Boston Waterfront': 'South Boston',
    'Fenway / Kenmore / Audubon Circle / Longwood': 'Fenway',
    'Greater Mattapan': 'Mattapan',
    'Mission Hill': 'Roxbury',
    'Longwood Medical Area': 'Longwood',
    'South Boston Waterfront': 'Seaport',
    'Leather District': 'Chinatown',
    'Bay Village': 'South End',
    'West End': 'Beacon Hill',
    'Chestnut Hill': 'Brighton',  # Chestnut Hill (Boston side) borders Brighton
    'Boston': 'Downtown/Financial District',  # generic "Boston" -> Downtown as best guess
}

# Apply mapping to 311 data
df_311['neighborhood_matched'] = df_311['neighborhood'].map(NEIGHBORHOOD_MAP_311_TO_CRASH)

# Handle "Allston / Brighton" by splitting its counts evenly between Allston and Brighton
allston_brighton_mask = df_311['neighborhood_matched'] == 'Allston/Brighton'
if allston_brighton_mask.any():
    ab_rows = df_311[allston_brighton_mask].copy()
    
    # Create Allston copy
    allston_copy = ab_rows.copy()
    allston_copy['neighborhood_matched'] = 'Allston'
    allston_copy['total_311_complaints'] = allston_copy['total_311_complaints'] / 2
    allston_copy['transport_safety_complaints'] = allston_copy['transport_safety_complaints'] / 2
    
    # Create Brighton copy
    brighton_copy = ab_rows.copy()
    brighton_copy['neighborhood_matched'] = 'Brighton'
    brighton_copy['total_311_complaints'] = brighton_copy['total_311_complaints'] / 2
    brighton_copy['transport_safety_complaints'] = brighton_copy['transport_safety_complaints'] / 2
    
    # Remove original "Allston/Brighton" rows and add split rows
    df_311 = df_311[~allston_brighton_mask]
    df_311 = pd.concat([df_311, allston_copy, brighton_copy], ignore_index=True)
    log(f"  Split 'Allston / Brighton' ({len(ab_rows)} rows) evenly into Allston and Brighton")

# Drop rows with blank/invalid neighborhood names or still unmapped
df_311 = df_311[df_311['neighborhood'].str.strip().astype(bool)]  # remove blank names

# Log mapping results
n_mapped = df_311['neighborhood_matched'].notna().sum()
n_total = len(df_311)
log(f"  311 rows successfully mapped: {n_mapped:,} / {n_total:,} ({n_mapped/n_total*100:.1f}%)")

# Show unmapped neighborhoods
unmapped = df_311[df_311['neighborhood_matched'].isna()]['neighborhood'].unique()
if len(unmapped) > 0:
    log(f"  Unmapped 311 neighborhoods ({len(unmapped)}):")
    for nb in sorted(unmapped, key=str):
        count = len(df_311[df_311['neighborhood'] == nb])
        log(f"    - '{nb}' ({count:,} rows)")

# Drop unmapped rows for merge
df_311_mapped = df_311[df_311['neighborhood_matched'].notna()].copy()

# Re-aggregate after mapping (some 311 neighborhoods merge into one crash neighborhood)
df_311_final = df_311_mapped.groupby(['neighborhood_matched', 'year']).agg(
    total_311_complaints=('total_311_complaints', 'sum'),
    transport_safety_complaints=('transport_safety_complaints', 'sum'),
    pct_on_time=('pct_on_time', 'mean'),
    avg_population=('avg_population', 'mean'),
    avg_median_income=('avg_median_income', 'mean'),
).reset_index()
df_311_final.rename(columns={'neighborhood_matched': 'neighborhood'}, inplace=True)

# ============================================================
# STEP 4: Merge 311 and crash data
# ============================================================
log("\n[STEP 4] Merging 311 and crash data...")

df_crash.rename(columns={
    'neighborhood_assigned': 'neighborhood',
    'crash_year': 'year'
}, inplace=True)

# Consolidate crash neighborhoods to match 311 mapping
# Longwood crash data -> Fenway (since 311 combines them)
CRASH_NEIGHBORHOOD_CONSOLIDATE = {
    'Longwood': 'Fenway',
}
df_crash['neighborhood'] = df_crash['neighborhood'].replace(CRASH_NEIGHBORHOOD_CONSOLIDATE)

# Re-aggregate crash data after consolidation
df_crash = df_crash.groupby(['neighborhood', 'year']).agg(
    total_crashes=('total_crashes', 'sum'),
    fatal_crashes=('fatal_crashes', 'sum'),
    injury_crashes=('injury_crashes', 'sum'),
    total_fatalities=('total_fatalities', 'sum'),
    total_injuries=('total_injuries', 'sum'),
    avg_severity_score=('avg_severity_score', 'mean'),
).reset_index()

# Exclude "Other Boston" and "Unknown" from crash data (cannot be matched)
df_crash = df_crash[~df_crash['neighborhood'].isin(['Other Boston', 'Unknown'])]
log(f"  Crash data after consolidation: {len(df_crash):,} rows, {df_crash['neighborhood'].nunique()} neighborhoods")

# Merge on neighborhood + year
df_merged = pd.merge(
    df_311_final,
    df_crash,
    on=['neighborhood', 'year'],
    how='outer',
    indicator=True
)

log(f"  Merge results:")
log(f"    Both (matched):    {(df_merged['_merge'] == 'both').sum():,}")
log(f"    311 only:          {(df_merged['_merge'] == 'left_only').sum():,}")
log(f"    Crash only:        {(df_merged['_merge'] == 'right_only').sum():,}")

# Keep only matched rows for classification
df_matched = df_merged[df_merged['_merge'] == 'both'].copy()
df_matched.drop(columns=['_merge'], inplace=True)

# Fill NaN counts with 0
df_matched['total_crashes'] = df_matched['total_crashes'].fillna(0)
df_matched['total_311_complaints'] = df_matched['total_311_complaints'].fillna(0)
df_matched['transport_safety_complaints'] = df_matched['transport_safety_complaints'].fillna(0)

log(f"\n  Matched dataset: {len(df_matched):,} neighborhood-year combinations")

# ============================================================
# STEP 5: Compute per-capita rates
# ============================================================
log("\n[STEP 5] Computing per-capita rates...")

# Per-capita rates (per 10,000 population)
df_matched['crash_rate_per_10k'] = np.where(
    df_matched['avg_population'] > 0,
    df_matched['total_crashes'] / df_matched['avg_population'] * 10000,
    np.nan
)
df_matched['complaint_rate_per_10k'] = np.where(
    df_matched['avg_population'] > 0,
    df_matched['total_311_complaints'] / df_matched['avg_population'] * 10000,
    np.nan
)
df_matched['transport_complaint_rate_per_10k'] = np.where(
    df_matched['avg_population'] > 0,
    df_matched['transport_safety_complaints'] / df_matched['avg_population'] * 10000,
    np.nan
)

log(f"  Crash rate per 10k (median): {df_matched['crash_rate_per_10k'].median():.1f}")
log(f"  311 complaint rate per 10k (median): {df_matched['complaint_rate_per_10k'].median():.1f}")
log(f"  Transport complaint rate per 10k (median): {df_matched['transport_complaint_rate_per_10k'].median():.1f}")

# ============================================================
# STEP 6: Classify Invisible Hazard Zones (2x2 matrix)
# ============================================================
log("\n[STEP 6] Classifying Invisible Hazard Zones...")

# Calculate thresholds
if THRESHOLD_METHOD == "median":
    crash_threshold = df_matched['crash_rate_per_10k'].median()
    complaint_threshold = df_matched['transport_complaint_rate_per_10k'].median()
elif THRESHOLD_METHOD == "mean":
    crash_threshold = df_matched['crash_rate_per_10k'].mean()
    complaint_threshold = df_matched['transport_complaint_rate_per_10k'].mean()

log(f"  Threshold method: {THRESHOLD_METHOD}")
log(f"  Crash rate threshold: {crash_threshold:.1f} per 10k")
log(f"  Transport complaint rate threshold: {complaint_threshold:.1f} per 10k")

# Classify into quadrants
def classify_hazard_zone(row):
    if pd.isna(row['crash_rate_per_10k']) or pd.isna(row['transport_complaint_rate_per_10k']):
        return 'Insufficient data'
    
    high_crash = row['crash_rate_per_10k'] >= crash_threshold
    high_complaint = row['transport_complaint_rate_per_10k'] >= complaint_threshold
    
    if high_crash and not high_complaint:
        return 'Invisible Hazard Zone'
    elif high_crash and high_complaint:
        return 'Visible Danger'
    elif not high_crash and high_complaint:
        return 'Vocal & Safe'
    else:
        return 'Quiet & Safe'

df_matched['hazard_zone'] = df_matched.apply(classify_hazard_zone, axis=1)

# Classification distribution
log("\n  Overall classification distribution:")
for zone, cnt in df_matched['hazard_zone'].value_counts().items():
    log(f"    {zone}: {cnt:,} ({cnt/len(df_matched)*100:.1f}%)")

# ============================================================
# STEP 7: Generate summary by neighborhood (across all years)
# ============================================================
log("\n[STEP 7] Generating neighborhood-level summary...")

neighborhood_summary = df_matched.groupby('neighborhood').agg(
    total_years=('year', 'count'),
    avg_crash_rate=('crash_rate_per_10k', 'mean'),
    avg_complaint_rate=('transport_complaint_rate_per_10k', 'mean'),
    avg_total_complaints=('complaint_rate_per_10k', 'mean'),
    total_crashes=('total_crashes', 'sum'),
    total_fatalities=('total_fatalities', 'sum'),
    total_injuries=('total_injuries', 'sum'),
    avg_population=('avg_population', 'mean'),
    avg_median_income=('avg_median_income', 'mean'),
    pct_invisible_hazard=('hazard_zone', lambda x: (x == 'Invisible Hazard Zone').mean()),
    most_common_zone=('hazard_zone', lambda x: x.mode().iloc[0] if len(x.mode()) > 0 else 'N/A'),
).reset_index()

neighborhood_summary = neighborhood_summary.sort_values('pct_invisible_hazard', ascending=False)

log("\n  Neighborhoods ranked by % of years classified as Invisible Hazard Zone:")
for _, row in neighborhood_summary.iterrows():
    log(f"    {row['neighborhood']:30s} | "
        f"Invisible: {row['pct_invisible_hazard']*100:5.1f}% | "
        f"Crash rate: {row['avg_crash_rate']:6.1f} | "
        f"Complaint rate: {row['avg_complaint_rate']:6.1f} | "
        f"Most common: {row['most_common_zone']}")

# ============================================================
# STEP 8: Save outputs
# ============================================================
log("\n[STEP 8] Saving outputs...")

# Full merged dataset
out_merged = os.path.join(OUTPUT_DIR, "neighborhood_year_merged.csv")
df_matched.to_csv(out_merged, index=False)
log(f"  [OK] Full merged data: {out_merged} ({len(df_matched):,} rows)")

# Hazard zone classification (per neighborhood-year)
out_hazard = os.path.join(OUTPUT_DIR, "hazard_zone_classification.csv")
hazard_cols = [
    'neighborhood', 'year', 'total_crashes', 'total_311_complaints',
    'transport_safety_complaints', 'crash_rate_per_10k',
    'complaint_rate_per_10k', 'transport_complaint_rate_per_10k',
    'avg_population', 'avg_median_income', 'hazard_zone',
    'total_fatalities', 'total_injuries'
]
hazard_cols = [c for c in hazard_cols if c in df_matched.columns]
df_matched[hazard_cols].to_csv(out_hazard, index=False)
log(f"  [OK] Hazard zone classification: {out_hazard}")

# Neighborhood summary
out_summary = os.path.join(OUTPUT_DIR, "hazard_zone_summary.csv")
neighborhood_summary.to_csv(out_summary, index=False)
log(f"  [OK] Neighborhood summary: {out_summary}")

# Save report
report_path = os.path.join(OUTPUT_DIR, "merge_report.txt")
with open(report_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(report_lines))
log(f"\n[OK] Report saved: {report_path}")

log("\n" + "=" * 70)
log("Pipeline complete!")
log(f"\nOutput directory: {OUTPUT_DIR}/")
log("  - neighborhood_year_merged.csv      (full merged dataset)")
log("  - hazard_zone_classification.csv    (2x2 classification per neighborhood-year)")
log("  - hazard_zone_summary.csv           (neighborhood-level summary)")
log("  - merge_report.txt                  (processing report)")
log("")
log("Key outputs for your research:")
log("  1. hazard_zone_classification.csv -> Use for maps and temporal analysis")
log("  2. hazard_zone_summary.csv -> Use for identifying persistent invisible hazard zones")
log("  3. Neighborhoods with high 'pct_invisible_hazard' are your key findings")
log("=" * 70)