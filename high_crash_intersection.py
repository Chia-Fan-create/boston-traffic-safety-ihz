import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from shapely.geometry import Point
import warnings
warnings.filterwarnings('ignore')

# ── 載入 crash 點雲當底圖 ─────────────────────────────────
print("Loading crash data...")
df_all = pd.read_csv('output/boston_crashes_2011_2025.csv')
df_bg = df_all[
    (df_all['has_valid_coords'] == True) &
    (df_all['LON'].between(-71.168, -71.075)) &
    (df_all['LAT'].between(42.332, 42.372))
].copy()
print(f"Background points: {len(df_bg)}")

# ── 熱點路口（過濾後 Top 3，真實路口數據）────────────────
intersections = [
    # Fenway
    {'neighborhood': 'Fenway', 'name': 'Charlesgate W &\nCommonwealth Ave',
     'lat': 42.34914, 'lon': -71.09243, 'score': 117, 'fatal': 0},
    {'neighborhood': 'Fenway', 'name': 'Charlesgate E &\nCommonwealth Ave',
     'lat': 42.34880, 'lon': -71.08950, 'score': 63,  'fatal': 0},
    {'neighborhood': 'Fenway', 'name': 'Boylston St &\nCharlesgate Overpass',
     'lat': 42.34556, 'lon': -71.09508, 'score': 54,  'fatal': 0},
    # Brighton
    {'neighborhood': 'Brighton', 'name': 'N Beacon St &\nSoldiers Field Rd',
     'lat': 42.35679, 'lon': -71.15106, 'score': 83,  'fatal': 0},
    {'neighborhood': 'Brighton', 'name': 'Birmingham Pkwy &\nN Beacon St',
     'lat': 42.35400, 'lon': -71.15300, 'score': 45,  'fatal': 0},
    {'neighborhood': 'Brighton', 'name': 'N Beacon St &\nParsons St',
     'lat': 42.35318, 'lon': -71.13887, 'score': 32,  'fatal': 1},
]
df_pts = pd.DataFrame(intersections)

status_map = {
    'N Beacon St &\nSoldiers Field Rd': ('#27AE60', 'Improved'),
    'Charlesgate W &\nCommonwealth Ave': ('#E67E22', 'Planned 2026'),
    'Charlesgate E &\nCommonwealth Ave': ('#C0392B', 'No intervention'),
    'Boylston St &\nCharlesgate Overpass': ('#C0392B', 'No intervention'),
    'Birmingham Pkwy &\nN Beacon St':     ('#C0392B', 'No intervention'),
    'N Beacon St &\nParsons St':          ('#C0392B', 'No intervention'),
}
df_pts['status_color'] = df_pts['name'].map(
    lambda x: status_map.get(x, ('#C0392B', 'No intervention'))[0])
df_pts['status_label'] = df_pts['name'].map(
    lambda x: status_map.get(x, ('#C0392B', 'No intervention'))[1])

# ── 社區邊界（GitHub geojson）────────────────────────────
url = 'https://raw.githubusercontent.com/blackmad/neighborhoods/master/boston.geojson'
try:
    neighborhoods = gpd.read_file(url)
    ihz = neighborhoods[neighborhoods['name'].isin(['Fenway', 'Brighton'])]
    has_boundary = True
    print(f"Boundaries OK — found: {ihz['name'].tolist()}")
except Exception as e:
    has_boundary = False
    print(f"Boundaries failed: {e}")

# ── background crash data ──────────────────────────────────────────
fig, ax = plt.subplots(figsize=(13, 11), facecolor='white')
ax.set_facecolor('white')
# crash data as background (gray points)
ax.scatter(df_bg['LON'], df_bg['LAT'],
           s=1.5, c='#999999', alpha=0.4, zorder=1, linewidths=0)

# 社區邊界
if has_boundary:
    ihz[ihz['name'] == 'Fenway'].plot(
        ax=ax, facecolor='#FDECEA', edgecolor='#C0392B',
        linewidth=2, alpha=0.3, zorder=2)
    ihz[ihz['name'] == 'Brighton'].plot(
        ax=ax, facecolor='#EBF5FB', edgecolor='#2980B9',
        linewidth=2, alpha=0.3, zorder=2)
    ihz[ihz['name'] == 'Fenway'].plot(
        ax=ax, facecolor='none', edgecolor='#C0392B',
        linewidth=2, linestyle='--', zorder=3)
    ihz[ihz['name'] == 'Brighton'].plot(
        ax=ax, facecolor='none', edgecolor='#2980B9',
        linewidth=2, linestyle='--', zorder=3)

# 社區名稱標籤
if has_boundary:
    name_offset = {'Fenway': (0, 0.009), 'Brighton': (0, 0.009)}
    for _, row in ihz.iterrows():
        dx, dy = name_offset.get(row['name'], (0, 0.009))
        color = '#C0392B' if row['name'] == 'Fenway' else '#2980B9'
        ax.text(
            row.geometry.centroid.x + dx,
            row.geometry.centroid.y + dy,
            row['name'].upper(),
            fontsize=12, fontweight='bold', color=color,
            ha='center', zorder=8,
            path_effects=[pe.withStroke(linewidth=3, foreground='white')]
        )

# ── 圖釘 ─────────────────────────────────────────────────
gdf = gpd.GeoDataFrame(
    df_pts,
    geometry=[Point(r.lon, r.lat) for r in df_pts.itertuples()],
    crs='EPSG:4326'
)
size_scale = (gdf['score'] / gdf['score'].max() * 500 + 100).values

ax.scatter(gdf.geometry.x, gdf.geometry.y,
           s=size_scale, c=gdf['status_color'],
           zorder=5, linewidths=1.8, edgecolors='white', alpha=0.95)

# Fatal 白星
fatal_mask = gdf['fatal'] > 0
if fatal_mask.any():
    ax.scatter(
        gdf[fatal_mask].geometry.x, gdf[fatal_mask].geometry.y,
        s=55, c='white', marker='*', zorder=6
    )

# ── 標籤 ─────────────────────────────────────────────────
offsets = {
    'Charlesgate W &\nCommonwealth Ave':   ( 0.008,  0.004),
    'Charlesgate E &\nCommonwealth Ave':   ( 0.008, -0.004),
    'Boylston St &\nCharlesgate Overpass': ( 0.008,  0.003),
    'N Beacon St &\nSoldiers Field Rd':    (-0.010,  0.003),
    'Birmingham Pkwy &\nN Beacon St':      (-0.010,  0.003),
    'N Beacon St &\nParsons St':           ( 0.008,  0.003),
}
for _, row in gdf.iterrows():
    ox_off, oy_off = offsets.get(row['name'], (0.008, 0.003))
    fatal_note = f"  ★ {row['fatal']} fatal" if row['fatal'] > 0 else ""
    ax.annotate(
        f"{row['name']}\nScore: {row['score']}{fatal_note}",
        xy=(row.geometry.x, row.geometry.y),
        xytext=(row.geometry.x + ox_off, row.geometry.y + oy_off),
        fontsize=7.5, color='#2C3E50',
        ha='left' if ox_off > 0 else 'right',
        arrowprops=dict(arrowstyle='-', color='#AAAAAA', lw=0.7),
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                  edgecolor='#CCCCCC', alpha=0.93, linewidth=0.5),
        zorder=7
    )

# ── 凡例 ─────────────────────────────────────────────────
legend_elements = [
    mpatches.Patch(facecolor='#27AE60', edgecolor='white', label='Improved'),
    mpatches.Patch(facecolor='#E67E22', edgecolor='white', label='Planned 2026'),
    mpatches.Patch(facecolor='#C0392B', edgecolor='white', label='No intervention'),
    plt.scatter([], [], s=100, c='#999', alpha=0.8,
                edgecolors='white', label='Lower risk'),
    plt.scatter([], [], s=450, c='#999', alpha=0.8,
                edgecolors='white', label='Higher risk'),
    plt.scatter([], [], s=55, c='#444', marker='*',
                label='Fatal crash recorded'),
]
ax.legend(handles=legend_elements, loc='lower left',
          title='Intervention status & risk scale', title_fontsize=9,
          fontsize=8.5, framealpha=0.96, edgecolor='#CCCCCC',
          bbox_to_anchor=(0.01, 0.01))

ax.set_title(
    'Priority Intersections for Safety Intervention\n'
    'Invisible Hazard Zone Neighborhoods: Fenway & Brighton (2011–2025)',
    fontsize=13, fontweight='bold', pad=14, color='#2C3E50'
)
ax.set_xlim(-71.168, -71.075)
ax.set_ylim(42.332,  42.372)
ax.set_xlabel('Longitude', fontsize=8, color='#AAAAAA')
ax.set_ylabel('Latitude',  fontsize=8, color='#AAAAAA')
ax.tick_params(labelsize=7, colors='#AAAAAA')

plt.tight_layout()
plt.savefig('output/12_ihz_intersection_map.png', dpi=180,
            bbox_inches='tight', facecolor='white')
plt.show()
print("Saved: output/12_ihz_intersection_map.png")