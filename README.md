# Invisible Hazard Zones: Boston Traffic Safety Analysis
### Identifying Underreported High-Risk Neighborhoods Using 311 and Crash Data (2011–2025)

Some of the most dangerous neighborhoods in Boston are also the quietest ones — not because they are safe, but because residents are not filing complaints. This project identifies **Invisible Hazard Zones (IHZ)**: neighborhoods with high crash rates but low 311 complaint rates, where safety problems go unnoticed by city systems.

Using 15 years of MassDOT crash records (69,274 Boston crashes) merged with Boston 311 complaint data and ACS demographic data, the project classifies every Boston neighborhood into a 2×2 hazard matrix and pinpoints the highest-risk intersections for targeted intervention.

---

## Key Findings

| Finding | Result |
|---|---|
| IHZ neighborhoods identified | **Fenway** and **Brighton** |
| Fenway IHZ persistence | Classified as IHZ in **80% of years** (2011–2025) |
| IHZ fatal crash rate | **0.42%** — lower than the citywide non-IHZ average of 0.61% |
| Highest-risk intersection (Fenway) | Charlesgate W & Commonwealth Ave — risk score **117** |
| Highest-risk intersection (Brighton) | Massachusetts Turnpike — risk score **869** |
| Total crashes analyzed | **69,274** across 15 years and 22 neighborhoods |

> The lower fatal rate in IHZ neighborhoods does not mean they are safer — it reflects that frequent, non-fatal crashes in these areas are systematically under-complained, masking the true risk level.

---

## Visual Results

### The Invisible Hazard Zone Framework
Each neighborhood is plotted by its 311 complaint rate vs. crash rate. Fenway and Brighton sit in the top-left quadrant: high crashes, low complaints.

![IHZ Scatter](output/figures/05_hazard_zone_scatter.png)

---

### IHZ Persistence Over Time (2011–2025)
Fenway has been classified as an Invisible Hazard Zone in 80% of years — this is a structural problem, not a one-time anomaly.

![IHZ Persistence](output/figures/07_invisible_hazard_persistence.png)

---

### Boston Crash Trends (2011–2025)
Total crashes have risen 52% since 2011, with a sharp COVID-19 dip in 2020 followed by a post-pandemic surge that has not receded.

![Yearly Crash Trend](output/figures/04_yearly_crash_trend.png)

---

### Fatal Crash Rate by Neighborhood
IHZ neighborhoods (red) show below-average fatal crash rates — but this is a sign of under-reporting, not safety.

![Fatal Rate by Neighborhood](output/figures/10_fatal_rate_by_neighborhood.png)

---

### Top High-Risk Intersections in IHZ Neighborhoods
Priority intersections ranked by a composite risk score (crash volume × severity weight). Massachusetts Turnpike corridors dominate both Fenway and Brighton.

![Top Intersections](output/figures/11_top_intersections_IHZ.png)

---

### IHZ Intersection Map: Fenway & Brighton
Each circle represents a high-risk intersection, sized by risk score and colored by intervention status. One intersection in Brighton has already been improved; Charlesgate in Fenway is planned for 2026.

![IHZ Map](output/figures/12_ihz_intersection_map.png)

---

## Analysis Pipeline

```
crash_preprocess.py         → Step 1: Clean and filter MassDOT crash data (2011–2025)
merge_and_classify.py       → Step 2: Merge with 311 data, classify IHZ matrix
visualize_all.py            → Step 3: Generate all figures (outputs 01–09)
analysis_1.py               → Fatal crash rate analysis by neighborhood (output 10)
high_crash_intersection.py  → Top intersection risk ranking (output 11)
make_ihz_map.py             → IHZ intersection map with geospatial data (output 12)
```

Run each script in order from the project root:

```bash
pip install pandas geopandas contextily matplotlib numpy seaborn
python crash_preprocess.py
python merge_and_classify.py
python visualize_all.py
python analysis_1.py
python high_crash_intersection.py
python make_ihz_map.py
```

---

## Data Sources

| Dataset | Source | Notes |
|---|---|---|
| MassDOT Crash Records (2011–2025) | [MassDOT IMPACT Portal](https://apps.impact.dot.state.ma.us/cdp/home) | Download by year; file naming varies (`YYYY_Crashes.csv` or `Crash.csv`) |
| Boston 311 Service Requests | [Analyze Boston](https://data.boston.gov/dataset/311-service-requests) | Merged with ACS demographic data by team |
| American Community Survey (ACS) | [U.S. Census Bureau](https://www.census.gov/programs-surveys/acs) | Population and income data by neighborhood |

> The 311 + ACS merged file (`final_acs.csv`, ~2.9 GB) is not included in this repository due to file size. The processed output `neighborhood_year_merged.csv` is included.

### Merged Dataset Schema (`neighborhood_year_merged.csv`)

| Column | Description |
|---|---|
| `neighborhood` | Boston neighborhood name |
| `year` | Year (2011–2025) |
| `total_311_complaints` | Total 311 complaints filed |
| `transport_safety_complaints` | Complaints related to transportation and road safety |
| `pct_on_time` | % of 311 requests resolved on time |
| `avg_population` | Average population (ACS estimate) |
| `avg_median_income` | Average median household income |
| `total_crashes` | Total crashes in that neighborhood-year |
| `fatal_crashes` | Number of fatal crashes |
| `injury_crashes` | Number of injury crashes |
| `total_fatalities` | Total fatalities |
| `total_injuries` | Total injuries |
| `avg_severity_score` | Mean severity score (1 = property damage, 2 = injury, 3 = fatal) |
| `crash_rate_per_10k` | Crash rate per 10,000 residents |
| `complaint_rate_per_10k` | 311 complaint rate per 10,000 residents |
| `transport_complaint_rate_per_10k` | Transport-specific complaint rate per 10,000 residents |
| `hazard_zone` | IHZ classification: `Invisible Hazard Zone`, `Visible Danger`, `Vocal & Safe`, `Quiet & Safe` |

---

## Repository Structure

```
boston-traffic-safety-ihz/
├── output/
│   ├── figures/
│   │   ├── 01_crash_distribution_all_years.png
│   │   ├── 01b_crash_distribution_period_comparison.png
│   │   ├── 02_crash_severity_all_years.png
│   │   ├── 03_monthly_crash_trend_avg.png
│   │   ├── 04_yearly_crash_trend.png
│   │   ├── 05_hazard_zone_scatter.png
│   │   ├── 06_hazard_zone_heatmap.png
│   │   ├── 07_invisible_hazard_persistence.png
│   │   ├── 08_crash_distribution_by_year.png
│   │   ├── 09_yearly_severity_breakdown.png
│   │   ├── 10_fatal_rate_by_neighborhood.png
│   │   ├── 11_top_intersections_IHZ.png
│   │   └── 12_ihz_intersection_map.png
│   ├── neighborhood_year_merged.csv
│   ├── hazard_zone_classification.csv
│   ├── hazard_zone_summary.csv
│   ├── boston_crashes_2011_2025.csv
│   ├── boston_crashes_by_neighborhood.csv
│   ├── boston_crashes_by_year.csv
│   ├── crash_cleaning_report.txt
│   └── merge_report.txt
├── crash_preprocess.py
├── merge_and_classify.py
├── visualize_all.py
├── analysis_1.py
├── high_crash_intersection.py
├── make_ihz_map.py
└── README.md
```

---

## Known Limitations

- **Neighborhood assignment** uses bounding boxes, not official shapefiles. Around 27% of crashes fall into "Other Boston" and are excluded from the merged analysis. A spatial join with official boundary files would improve coverage.
- **2019–2020 injury counts** are anomalously low in the MassDOT source data — likely a recording issue, not a real decline.
- **2025 data** may be incomplete due to partial-year reporting or pending case closures.
- **Chinatown and North End** have crash records but no matching 311 neighborhood label, so they are excluded from the merged analysis.

---

*Project completed April 2026. Transportation data analysis component of a collaborative Boston 311 Safe Streets research project in mini-internship.*