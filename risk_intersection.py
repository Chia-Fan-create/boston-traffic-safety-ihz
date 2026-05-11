import pandas as pd

df = pd.read_csv('output/boston_crashes_2011_2025.csv')

# 只保留有明確路口資料的（STREETNAME 和 NEAR_INT_RDWY 都不是空值）
df_ihz = df[
    (df['has_valid_coords'] == True) &
    (df['neighborhood_assigned'].isin(['Fenway', 'Brighton'])) &
    (df['STREETNAME'].notna()) &
    (df['NEAR_INT_RDWY'].notna()) &
    (df['STREETNAME'] != 'nan') &
    (df['NEAR_INT_RDWY'] != 'nan')
].copy()

print(f"Total IHZ crashes with valid intersection: {len(df_ihz)}")
print(f"Out of total IHZ crashes: {len(df[df['neighborhood_assigned'].isin(['Fenway','Brighton'])])}")
print(f"Coverage: {len(df_ihz)/len(df[df['neighborhood_assigned'].isin(['Fenway','Brighton'])])*100:.1f}%")

# 建立標準化路口名稱
def make_intersection(row):
    s = str(row['STREETNAME']).strip().upper()
    n = str(row['NEAR_INT_RDWY']).strip().upper()
    parts = sorted([s, n])
    return f"{parts[0]} & {parts[1]}"

df_ihz['intersection'] = df_ihz.apply(make_intersection, axis=1)

# 各路口統計
int_stats = df_ihz.groupby(['neighborhood_assigned', 'intersection']).agg(
    total_crashes=('CRASH_NUMB', 'count'),
    fatal_crashes=('NUMB_FATAL_INJR', lambda x: (x > 0).sum()),
    injury_crashes=('NUMB_NONFATAL_INJR', lambda x: (x > 0).sum()),
    avg_lat=('LAT', 'mean'),
    avg_lon=('LON', 'mean')
).reset_index()

int_stats['risk_score'] = (int_stats['total_crashes'] +
                           int_stats['fatal_crashes'] * 5 +
                           int_stats['injury_crashes'] * 2)

# 各社區 Top 10 先看看
for hood in ['Fenway', 'Brighton']:
    top = (int_stats[int_stats['neighborhood_assigned']==hood]
           .sort_values('risk_score', ascending=False)
           .head(10))
    print(f"\n{'='*60}")
    print(f"TOP 10 INTERSECTIONS — {hood}")
    print(f"{'='*60}")
    for _, row in top.iterrows():
        print(f"  {row['intersection']}")
        print(f"    Crashes: {int(row['total_crashes'])} | Fatal: {int(row['fatal_crashes'])} | Injury: {int(row['injury_crashes'])} | Score: {int(row['risk_score'])}")