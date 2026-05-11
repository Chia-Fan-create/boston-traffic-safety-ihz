"""
visualize_all.py
Purpose: Generate all visualizations for the Boston 311 Safe Streets research project.

Figures produced:
  1. Crash distribution map (all years, with year slider option)
  2. Crash severity map (all years)
  3. Monthly crash trend (all years stacked or averaged)
  4. Yearly crash trend (2011-2025)
  5. 2x2 Invisible Hazard Zone scatter plot
  6. Hazard zone temporal heatmap
  7. Neighborhood hazard zone classification bar chart

Usage:
  1. Update file paths in the Configuration section
  2. Run: python visualize_all.py
  3. All figures are saved to the output/ folder

Required packages (install if missing):
  pip install geopandas contextily matplotlib pandas numpy seaborn
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import contextily as cx
import pandas as pd
import numpy as np
import os
from matplotlib.lines import Line2D

# Suppress warnings for cleaner output
import warnings
warnings.filterwarnings('ignore')

# ============ Configuration ============
# Path to cleaned crash CSV (output from crash_preprocess.py)
PATH_CRASH = "output/boston_crashes_2011_2025.csv"

# Path to hazard zone classification (output from merge_and_classify.py)
PATH_HAZARD = "output/hazard_zone_classification.csv"

# Path to hazard zone summary (output from merge_and_classify.py)
PATH_SUMMARY = "output/hazard_zone_summary.csv"

# Output directory for figures
OUTPUT_DIR = "output/figures"

# Figure style
plt.rcParams.update({
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'font.size': 11,
    'axes.titlesize': 16,
    'axes.labelsize': 12,
})
# =======================================

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 70)
print("Loading data...")
print("=" * 70)

# Load crash data
df_crash = pd.read_csv(PATH_CRASH, low_memory=False)
df_crash['crash_datetime'] = pd.to_datetime(df_crash['crash_datetime'], errors='coerce')
print(f"  Crash data: {len(df_crash):,} rows")

# Load hazard zone data
df_hazard = pd.read_csv(PATH_HAZARD, low_memory=False)
print(f"  Hazard zone classification: {len(df_hazard):,} rows")

df_summary = pd.read_csv(PATH_SUMMARY, low_memory=False)
print(f"  Hazard zone summary: {len(df_summary):,} rows")

# Filter to valid coordinates only for maps
df_map = df_crash[df_crash['has_valid_coords'] == True].copy()
print(f"  Records with valid coordinates: {len(df_map):,}")

# Create GeoDataFrame for mapping
gdf = gpd.GeoDataFrame(
    df_map,
    geometry=gpd.points_from_xy(df_map['LON'], df_map['LAT']),
    crs='EPSG:4326'
)
gdf_mercator = gdf.to_crs(epsg=3857)

print("\nGenerating figures...\n")


# ============================================================
# FIGURE 1: Crash Distribution Map (All Years)
# ============================================================
print("[Figure 1] Crash distribution map (all years)...")

fig, ax = plt.subplots(figsize=(12, 12))
gdf_mercator.plot(ax=ax, markersize=2, alpha=0.15, color='red')
cx.add_basemap(ax, source=cx.providers.CartoDB.Positron)
ax.set_title("Boston Crash Distribution (2011–2025)", fontsize=16)
ax.set_axis_off()
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '01_crash_distribution_all_years.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 01_crash_distribution_all_years.png")


# ============================================================
# FIGURE 1b: Crash Distribution by Period (before/after comparison)
# ============================================================
print("[Figure 1b] Crash distribution comparison (early vs recent)...")

fig, axes = plt.subplots(1, 2, figsize=(22, 12))

# Period 1: 2011-2017
period1 = gdf_mercator[gdf_mercator['crash_year'].between(2011, 2017)]
period1.plot(ax=axes[0], markersize=2, alpha=0.2, color='red')
cx.add_basemap(axes[0], source=cx.providers.CartoDB.Positron)
axes[0].set_title("2011–2017", fontsize=16)
axes[0].set_axis_off()

# Period 2: 2018-2025
period2 = gdf_mercator[gdf_mercator['crash_year'].between(2018, 2025)]
period2.plot(ax=axes[1], markersize=2, alpha=0.2, color='red')
cx.add_basemap(axes[1], source=cx.providers.CartoDB.Positron)
axes[1].set_title("2018–2025", fontsize=16)
axes[1].set_axis_off()

fig.suptitle("Boston Crash Distribution: Early Period vs Recent Period", fontsize=18, y=0.98)
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '01b_crash_distribution_period_comparison.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 01b_crash_distribution_period_comparison.png")


# ============================================================
# FIGURE 2: Crash Severity Map (All Years)
# ============================================================
print("[Figure 2] Crash severity map (all years)...")

color_map = {
    'Fatal': 'red',
    'Non-fatal injury': 'orange',
    'Property damage only': 'dodgerblue',
    'Unknown': 'gray'
}

# Plot order: least severe first so fatal dots appear on top
plot_order = ['Property damage only', 'Unknown', 'Non-fatal injury', 'Fatal']

fig, ax = plt.subplots(figsize=(12, 12))

for severity in plot_order:
    subset = gdf_mercator[gdf_mercator['severity_clean'] == severity]
    size = 15 if severity == 'Fatal' else 3
    alpha = 0.8 if severity == 'Fatal' else 0.2
    subset.plot(ax=ax, markersize=size, alpha=alpha,
                color=color_map[severity], label=severity)

cx.add_basemap(ax, source=cx.providers.CartoDB.Positron)
ax.set_title("Boston Crashes by Severity (2011–2025)", fontsize=16)
ax.legend(loc='lower left', fontsize=10, markerscale=3)
ax.set_axis_off()
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '02_crash_severity_all_years.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 02_crash_severity_all_years.png")


# ============================================================
# FIGURE 3: Monthly Crash Trend (All Years Averaged)
# ============================================================
print("[Figure 3] Monthly crash trend...")

df_monthly = df_crash[df_crash['crash_month'].notna()].copy()
monthly_by_year = df_monthly.groupby(['crash_year', 'crash_month']).size().reset_index(name='count')
monthly_avg = monthly_by_year.groupby('crash_month')['count'].agg(['mean', 'std']).reset_index()

month_labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

fig, ax = plt.subplots(figsize=(10, 6))
bars = ax.bar(monthly_avg['crash_month'], monthly_avg['mean'],
              yerr=monthly_avg['std'], capsize=3,
              color='darkblue', edgecolor='white', alpha=0.85)
ax.set_title("Average Monthly Crash Count in Boston (2011–2025)", fontsize=16)
ax.set_xlabel("Month", fontsize=12)
ax.set_ylabel("Average Number of Crashes", fontsize=12)
ax.set_xticks(range(1, 13))
ax.set_xticklabels(month_labels)

# Add value labels on bars
for bar, val in zip(bars, monthly_avg['mean']):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5,
            f'{val:.0f}', ha='center', va='bottom', fontsize=9)

plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '03_monthly_crash_trend_avg.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 03_monthly_crash_trend_avg.png")


# ============================================================
# FIGURE 4: Yearly Crash Trend (2011-2025)
# ============================================================
print("[Figure 4] Yearly crash trend...")

yearly = df_crash.groupby('crash_year').agg(
    total=('CRASH_NUMB', 'count'),
    fatal=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    injury=('NUMB_NONFATAL_INJR', lambda x: (x > 0).sum()),
).reset_index()

fig, ax1 = plt.subplots(figsize=(12, 6))

# Total crashes (bar)
ax1.bar(yearly['crash_year'], yearly['total'], color='steelblue',
        alpha=0.7, label='Total crashes')
ax1.set_xlabel("Year", fontsize=12)
ax1.set_ylabel("Total Crashes", fontsize=12, color='steelblue')
ax1.tick_params(axis='y', labelcolor='steelblue')

# Fatal crashes (line on secondary axis)
ax2 = ax1.twinx()
ax2.plot(yearly['crash_year'], yearly['fatal'], color='red',
         marker='o', linewidth=2, label='Fatal crashes')
ax2.plot(yearly['crash_year'], yearly['injury'], color='orange',
         marker='s', linewidth=2, label='Injury crashes')
ax2.set_ylabel("Fatal / Injury Crashes", fontsize=12)

# Combined legend
lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10)

ax1.set_title("Boston Crash Trends (2011–2025)", fontsize=16)
ax1.set_xticks(yearly['crash_year'])
ax1.set_xticklabels(yearly['crash_year'].astype(int), rotation=45)

# Annotate COVID dip
ax1.annotate('COVID-19', xy=(2020, yearly[yearly['crash_year']==2020]['total'].values[0]),
             xytext=(2020, yearly['total'].max() * 0.9),
             arrowprops=dict(arrowstyle='->', color='gray'),
             fontsize=10, color='gray', ha='center')

plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '04_yearly_crash_trend.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 04_yearly_crash_trend.png")


# ============================================================
# FIGURE 5: 2x2 Invisible Hazard Zone Scatter Plot
# ============================================================
print("[Figure 5] 2x2 Invisible Hazard Zone scatter plot...")

# Use the summary (one point per neighborhood, averaged across years)
df_plot = df_summary.copy()
df_plot = df_plot[df_plot['avg_crash_rate'].notna() & df_plot['avg_complaint_rate'].notna()]

# Color by most common zone
zone_colors = {
    'Invisible Hazard Zone': '#d62728',  # red
    'Visible Danger': '#ff7f0e',          # orange
    'Vocal & Safe': '#2ca02c',            # green
    'Quiet & Safe': '#1f77b4',            # blue
}

fig, ax = plt.subplots(figsize=(12, 9))

# Calculate thresholds (median of the per-neighborhood averages)
crash_thresh = df_plot['avg_crash_rate'].median()
complaint_thresh = df_plot['avg_complaint_rate'].median()

# Draw quadrant backgrounds
xlim_max = df_plot['avg_complaint_rate'].max() * 1.15
ylim_max = df_plot['avg_crash_rate'].max() * 1.15

# Invisible Hazard Zone (top-left): high crash, low complaint
ax.axhspan(crash_thresh, ylim_max, xmin=0,
           xmax=complaint_thresh/xlim_max,
           alpha=0.08, color='red')
ax.axhspan(crash_thresh, ylim_max,
           xmin=complaint_thresh/xlim_max, xmax=1,
           alpha=0.08, color='orange')
ax.axhspan(0, crash_thresh, xmin=0,
           xmax=complaint_thresh/xlim_max,
           alpha=0.08, color='blue')
ax.axhspan(0, crash_thresh,
           xmin=complaint_thresh/xlim_max, xmax=1,
           alpha=0.08, color='green')

# Threshold lines
ax.axhline(y=crash_thresh, color='gray', linestyle='--', alpha=0.5)
ax.axvline(x=complaint_thresh, color='gray', linestyle='--', alpha=0.5)

# Plot each neighborhood
for _, row in df_plot.iterrows():
    color = zone_colors.get(row['most_common_zone'], 'gray')
    size = 60 + row.get('total_crashes', 0) / 50
    ax.scatter(row['avg_complaint_rate'], row['avg_crash_rate'],
               c=color, s=min(size, 500), alpha=0.8, edgecolors='black', linewidth=0.5)
    
    # Label
    offset_x = 50
    offset_y = 2
    ax.annotate(row['neighborhood'],
                (row['avg_complaint_rate'], row['avg_crash_rate']),
                textcoords="offset points", xytext=(offset_x, offset_y),
                fontsize=8, alpha=0.9,
                arrowprops=dict(arrowstyle='-', color='gray', alpha=0.3))

# Quadrant labels
ax.text(complaint_thresh * 0.3, ylim_max * 0.92,
        'INVISIBLE\nHAZARD ZONE', fontsize=13, fontweight='bold',
        color='#d62728', alpha=0.6, ha='center')
ax.text(xlim_max * 0.75, ylim_max * 0.92,
        'VISIBLE\nDANGER', fontsize=13, fontweight='bold',
        color='#ff7f0e', alpha=0.6, ha='center')
ax.text(complaint_thresh * 0.3, crash_thresh * 0.3,
        'QUIET &\nSAFE', fontsize=13, fontweight='bold',
        color='#1f77b4', alpha=0.6, ha='center')
ax.text(xlim_max * 0.75, crash_thresh * 0.3,
        'VOCAL &\nSAFE', fontsize=13, fontweight='bold',
        color='#2ca02c', alpha=0.6, ha='center')

ax.set_xlabel("Transport-Related 311 Complaint Rate (per 10k population)", fontsize=12)
ax.set_ylabel("Crash Rate (per 10k population)", fontsize=12)
ax.set_title("Invisible Hazard Zone Classification\nBoston Neighborhoods (2011–2025 Average)", fontsize=16)
ax.set_xlim(0, xlim_max)
ax.set_ylim(0, ylim_max)

# Legend
legend_elements = [Line2D([0], [0], marker='o', color='w', markerfacecolor=c,
                          markersize=10, label=z)
                   for z, c in zone_colors.items()]
ax.legend(handles=legend_elements, loc='center right', fontsize=10)

plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '05_hazard_zone_scatter.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 05_hazard_zone_scatter.png")


# ============================================================
# FIGURE 6: Hazard Zone Temporal Heatmap
# ============================================================
print("[Figure 6] Hazard zone temporal heatmap...")

# Create a pivot: neighborhood x year, value = hazard zone
zone_to_num = {
    'Invisible Hazard Zone': 3,
    'Visible Danger': 2,
    'Vocal & Safe': 1,
    'Quiet & Safe': 0,
    'Insufficient data': -1
}

df_heatmap = df_hazard.copy()
df_heatmap['zone_num'] = df_heatmap['hazard_zone'].map(zone_to_num)

# Sort neighborhoods by average crash rate (most dangerous on top)
nb_order = df_summary.sort_values('avg_crash_rate', ascending=True)['neighborhood'].tolist()
df_heatmap['neighborhood'] = pd.Categorical(df_heatmap['neighborhood'],
                                             categories=nb_order, ordered=True)

pivot = df_heatmap.pivot_table(index='neighborhood', columns='year',
                                values='zone_num', aggfunc='first')

# Custom colormap
from matplotlib.colors import ListedColormap, BoundaryNorm
cmap = ListedColormap(['lightgray', '#1f77b4', '#2ca02c', '#ff7f0e', '#d62728'])
bounds = [-1.5, -0.5, 0.5, 1.5, 2.5, 3.5]
norm = BoundaryNorm(bounds, cmap.N)

fig, ax = plt.subplots(figsize=(16, 8))
im = ax.imshow(pivot.values, cmap=cmap, norm=norm, aspect='auto')

# Labels
ax.set_xticks(range(len(pivot.columns)))
ax.set_xticklabels([int(y) for y in pivot.columns], rotation=45)
ax.set_yticks(range(len(pivot.index)))
ax.set_yticklabels(pivot.index)

ax.set_title("Hazard Zone Classification Over Time\nBoston Neighborhoods (2011–2025)", fontsize=16)
ax.set_xlabel("Year", fontsize=12)

# Legend
legend_elements = [
    mpatches.Patch(facecolor='lightgray', label='Insufficient data'),
    mpatches.Patch(facecolor='#1f77b4', label='Quiet & Safe'),
    mpatches.Patch(facecolor='#2ca02c', label='Vocal & Safe'),
    mpatches.Patch(facecolor='#ff7f0e', label='Visible Danger'),
    mpatches.Patch(facecolor='#d62728', label='Invisible Hazard Zone'),
]
ax.legend(handles=legend_elements, loc='upper left', bbox_to_anchor=(1.01, 1),
          fontsize=10)

plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '06_hazard_zone_heatmap.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 06_hazard_zone_heatmap.png")


# ============================================================
# FIGURE 7: Neighborhood Hazard Zone Summary Bar Chart
# ============================================================
print("[Figure 7] Neighborhood hazard zone summary bar chart...")

df_bar = df_summary.sort_values('pct_invisible_hazard', ascending=True).copy()

fig, ax = plt.subplots(figsize=(10, 8))

colors = [zone_colors.get(z, 'gray') for z in df_bar['most_common_zone']]
bars = ax.barh(df_bar['neighborhood'], df_bar['pct_invisible_hazard'] * 100,
               color=colors, edgecolor='white')

ax.set_xlabel("% of Years Classified as Invisible Hazard Zone", fontsize=12)
ax.set_title("Persistence of Invisible Hazard Zone Status\nBoston Neighborhoods (2011–2025)", fontsize=16)

# Add percentage labels
for bar, val in zip(bars, df_bar['pct_invisible_hazard'] * 100):
    if val > 0:
        ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                f'{val:.0f}%', va='center', fontsize=9)

# Legend
legend_elements = [Line2D([0], [0], marker='s', color='w', markerfacecolor=c,
                          markersize=10, label=z)
                   for z, c in zone_colors.items()]
ax.legend(handles=legend_elements, loc='lower right', fontsize=9)

ax.set_xlim(0, 100)
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '07_invisible_hazard_persistence.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 07_invisible_hazard_persistence.png")


# ============================================================
# FIGURE 8: Per-Year Crash Distribution (small multiples)
# ============================================================
print("[Figure 8] Per-year crash distribution (small multiples)...")

years = sorted(gdf_mercator['crash_year'].dropna().unique())
n_years = len(years)
n_cols = 5
n_rows = int(np.ceil(n_years / n_cols))

fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 5 * n_rows))
axes_flat = axes.flatten()

for i, year in enumerate(years):
    ax = axes_flat[i]
    subset = gdf_mercator[gdf_mercator['crash_year'] == year]
    subset.plot(ax=ax, markersize=1, alpha=0.3, color='red')
    cx.add_basemap(ax, source=cx.providers.CartoDB.Positron)
    ax.set_title(f"{int(year)}\n(n={len(subset):,})", fontsize=11)
    ax.set_axis_off()

# Hide unused subplots
for j in range(i + 1, len(axes_flat)):
    axes_flat[j].set_visible(False)

fig.suptitle("Boston Crash Distribution by Year (2011–2025)", fontsize=18, y=1.01)
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '08_crash_distribution_by_year.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 08_crash_distribution_by_year.png")


# ============================================================
# FIGURE 9: Per-Year Severity Breakdown (stacked bar)
# ============================================================
print("[Figure 9] Per-year severity breakdown...")

severity_order = ['Fatal', 'Non-fatal injury', 'Property damage only', 'Unknown']
severity_colors = ['#d62728', '#ff7f0e', '#1f77b4', '#999999']

yearly_severity = df_crash.groupby(['crash_year', 'severity_clean']).size().unstack(fill_value=0)
# Reorder columns
yearly_severity = yearly_severity[[c for c in severity_order if c in yearly_severity.columns]]

fig, ax = plt.subplots(figsize=(12, 6))
yearly_severity.plot(kind='bar', stacked=True, ax=ax,
                     color=[severity_colors[severity_order.index(c)]
                            for c in yearly_severity.columns],
                     edgecolor='white', linewidth=0.5)

ax.set_title("Boston Crashes by Severity and Year (2011–2025)", fontsize=16)
ax.set_xlabel("Year", fontsize=12)
ax.set_ylabel("Number of Crashes", fontsize=12)
ax.set_xticklabels([int(y) for y in yearly_severity.index], rotation=45)
ax.legend(title='Severity', fontsize=9, loc='upper left')

plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, '09_yearly_severity_breakdown.png'),
            dpi=300, bbox_inches='tight')
plt.close()
print("  [OK] Saved 09_yearly_severity_breakdown.png")


# ============================================================
# Done
# ============================================================
print("\n" + "=" * 70)
print(f"All figures saved to: {OUTPUT_DIR}/")
print("  01 - Crash distribution (all years)")
print("  01b - Crash distribution period comparison")
print("  02 - Crash severity map (all years)")
print("  03 - Monthly crash trend (averaged)")
print("  04 - Yearly crash trend")
print("  05 - 2x2 Hazard zone scatter plot")
print("  06 - Hazard zone temporal heatmap")
print("  07 - Invisible hazard persistence bar chart")
print("  08 - Per-year crash distribution (small multiples)")
print("  09 - Yearly severity breakdown (stacked bar)")
print("=" * 70)
