import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from collections import Counter

df = pd.read_csv('output/boston_crashes_2011_2025.csv')

# ── 只用有效座標的資料 ──────────────────────────────
df_valid = df[df['has_valid_coords'] == True].copy()

# ── IHZ 社區定義（從你的四象限分析）──────────────────
IHZ_NEIGHBORHOODS = ['Fenway', 'Brighton']
ALL_NEIGHBORHOODS = df_valid['neighborhood_assigned'].unique()

# ═══════════════════════════════════════════════════
# 分析 1：高致死路段 × IHZ 社區
# ═══════════════════════════════════════════════════

# 各社區 fatal crash 統計
fatal_by_hood = df_valid.groupby('neighborhood_assigned').agg(
    total_crashes=('CRASH_NUMB', 'count'),
    fatal_crashes=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    total_fatalities=('NUMB_FATAL_INJR', 'sum')
).reset_index()

fatal_by_hood['fatal_rate_pct'] = (
    fatal_by_hood['fatal_crashes'] / fatal_by_hood['total_crashes'] * 100
)
fatal_by_hood['is_IHZ'] = fatal_by_hood['neighborhood_assigned'].isin(IHZ_NEIGHBORHOODS)
fatal_by_hood = fatal_by_hood.sort_values('fatal_rate_pct', ascending=True)

# 圖表
fig, ax = plt.subplots(figsize=(10, 8))
colors = ['#C0392B' if ihz else '#95A5A6' for ihz in fatal_by_hood['is_IHZ']]
bars = ax.barh(fatal_by_hood['neighborhood_assigned'],
               fatal_by_hood['fatal_rate_pct'], color=colors)

# 標註數值
for bar, (_, row) in zip(bars, fatal_by_hood.iterrows()):
    ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height()/2,
            f"{row['fatal_rate_pct']:.1f}%  ({int(row['fatal_crashes'])} crashes)",
            va='center', fontsize=9)

# 計算 IHZ vs 非 IHZ 平均
ihz_avg = fatal_by_hood[fatal_by_hood['is_IHZ']]['fatal_rate_pct'].mean()
non_ihz_avg = fatal_by_hood[~fatal_by_hood['is_IHZ']]['fatal_rate_pct'].mean()
ax.axvline(ihz_avg, color='#C0392B', linestyle='--', alpha=0.7, label=f'IHZ avg: {ihz_avg:.2f}%')
ax.axvline(non_ihz_avg, color='#7F8C8D', linestyle='--', alpha=0.7, label=f'Non-IHZ avg: {non_ihz_avg:.2f}%')

ax.set_xlabel('Fatal Crash Rate (% of all crashes in neighborhood)')
ax.set_title('Fatal Crash Rate by Neighborhood\nAre Invisible Hazard Zones Disproportionately Deadly?', fontsize=13)
red_patch = mpatches.Patch(color='#C0392B', label='Invisible Hazard Zone')
gray_patch = mpatches.Patch(color='#95A5A6', label='Other neighborhoods')
ax.legend(handles=[red_patch, gray_patch,
                   plt.Line2D([0],[0], color='#C0392B', linestyle='--', label=f'IHZ avg: {ihz_avg:.2f}%'),
                   plt.Line2D([0],[0], color='#7F8C8D', linestyle='--', label=f'Non-IHZ avg: {non_ihz_avg:.2f}%')],
          loc='lower right', fontsize=9)
plt.tight_layout()
plt.savefig('output/10_fatal_rate_by_neighborhood.png', dpi=150)
plt.show()
print(f"\nIHZ fatal crash rate: {ihz_avg:.2f}% | Non-IHZ: {non_ihz_avg:.2f}%")
print(fatal_by_hood[['neighborhood_assigned','total_crashes','fatal_crashes','fatal_rate_pct','is_IHZ']].to_string())

# ═══════════════════════════════════════════════════
# 分析 2：IHZ 社區熱點路口
# ═══════════════════════════════════════════════════

df_ihz = df_valid[df_valid['neighborhood_assigned'].isin(IHZ_NEIGHBORHOODS)].copy()

# 建立路口標識符：STREETNAME + NEAR_INT_RDWY
def make_intersection(row):
    s = str(row['STREETNAME']).strip() if pd.notna(row['STREETNAME']) else ''
    n = str(row['NEAR_INT_RDWY']).strip() if pd.notna(row['NEAR_INT_RDWY']) else ''
    if s and n and s != 'nan' and n != 'nan':
        parts = sorted([s.upper(), n.upper()])
        return f"{parts[0]} & {parts[1]}"
    elif s and s != 'nan':
        return s.upper()
    return None

df_ihz['intersection'] = df_ihz.apply(make_intersection, axis=1)
df_ihz_int = df_ihz[df_ihz['intersection'].notna()].copy()

# 各路口統計
int_stats = df_ihz_int.groupby(['neighborhood_assigned', 'intersection']).agg(
    total_crashes=('CRASH_NUMB', 'count'),
    fatal_crashes=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    total_fatalities=('NUMB_FATAL_INJR', 'sum'),
    injury_crashes=('NUMB_NONFATAL_INJR', lambda x: (x > 0).sum()),
    avg_lat=('LAT', 'mean'),
    avg_lon=('LON', 'mean')
).reset_index()

# 複合風險分數：total + fatal*5 + injury*2
int_stats['risk_score'] = (int_stats['total_crashes'] +
                            int_stats['fatal_crashes'] * 5 +
                            int_stats['injury_crashes'] * 2)

# 各社區 Top 5
top_intersections = (int_stats
    .sort_values('risk_score', ascending=False)
    .groupby('neighborhood_assigned')
    .head(5)
    .sort_values(['neighborhood_assigned', 'risk_score'], ascending=[True, False])
    .reset_index(drop=True))

print("\n" + "="*70)
print("TOP 5 HIGH-RISK INTERSECTIONS IN IHZ NEIGHBORHOODS")
print("="*70)
for hood in IHZ_NEIGHBORHOODS:
    subset = top_intersections[top_intersections['neighborhood_assigned'] == hood]
    print(f"\n📍 {hood}:")
    for i, row in subset.iterrows():
        print(f"  {row['intersection']}")
        print(f"    Total: {int(row['total_crashes'])} crashes | "
              f"Fatal: {int(row['fatal_crashes'])} | "
              f"Injury: {int(row['injury_crashes'])} | "
              f"Risk score: {int(row['risk_score'])}")
        print(f"    Coords: ({row['avg_lat']:.5f}, {row['avg_lon']:.5f})")

# 圖表：Top 5 路口長條圖（分兩個 subplot）
fig, axes = plt.subplots(1, 2, figsize=(16, 6))
severity_colors = {'fatal': '#C0392B', 'injury': '#E67E22', 'property': '#BDC3C7'}

for ax, hood in zip(axes, IHZ_NEIGHBORHOODS):
    subset = top_intersections[top_intersections['neighborhood_assigned'] == hood].copy()
    subset = subset.sort_values('risk_score', ascending=True)

    # 短化路口名稱（避免太長）
    subset['int_short'] = subset['intersection'].apply(
        lambda x: x[:45] + '…' if len(x) > 45 else x)

    property_only = subset['total_crashes'] - subset['fatal_crashes'] - subset['injury_crashes']

    b1 = ax.barh(subset['int_short'], property_only, color='#BDC3C7', label='Property damage')
    b2 = ax.barh(subset['int_short'], subset['injury_crashes'],
                 left=property_only, color='#E67E22', label='Injury')
    b3 = ax.barh(subset['int_short'], subset['fatal_crashes'],
                 left=property_only + subset['injury_crashes'], color='#C0392B', label='Fatal')

    for j, (_, row) in enumerate(subset.iterrows()):
        ax.text(row['total_crashes'] + 0.3, j,
                f"Score: {int(row['risk_score'])}", va='center', fontsize=8)

    ax.set_title(f'{hood}\nTop 5 High-Risk Intersections', fontsize=12, fontweight='bold')
    ax.set_xlabel('Number of Crashes (2011–2025)')
    ax.legend(loc='lower right', fontsize=8)

plt.suptitle('Priority Intersections for Safety Intervention in Invisible Hazard Zones',
             fontsize=13, fontweight='bold', y=1.02)
plt.tight_layout()
plt.savefig('output/11_top_intersections_IHZ.png', dpi=150, bbox_inches='tight')
plt.show()

# ── 存成 CSV 方便查閱 ──────────────────────────────
top_intersections.to_csv('output/top_intersections_IHZ.csv', index=False)
print("\nSaved: output/10_fatal_rate_by_neighborhood.png")
print("Saved: output/11_top_intersections_IHZ.png")
print("Saved: output/top_intersections_IHZ.csv")