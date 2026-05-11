import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from shapely.geometry import Point
import glob
import os
import warnings
warnings.filterwarnings('ignore')

# ── load geojson files ───────────────
print("Loading geojson files...")
# Geojson files are generated from raw MassDOT crash data.
# Make sure to run crash_preprocess.py first before running this script.
base = os.path.join(os.path.dirname(__file__), 'data', 'geojson')
geojson_files = glob.glob(os.path.join(base, '**', '*.geojson'), recursive=True)
print(f"Found {len(geojson_files)} geojson files")

gdfs = []
for f in geojson_files:
    try:
        g = gpd.read_file(f)
        if 'geometry' in g.columns:
            gdfs.append(g[['geometry']])
    except:
        pass

bg_gdf = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), crs='EPSG:4326')

# only grab Fenway + Brighton's points to speed up plotting
bbox_mask = (
    (bg_gdf.geometry.x.between(-71.168, -71.075)) &
    (bg_gdf.geometry.y.between(42.332, 42.372))
)
bg_gdf = bg_gdf[bbox_mask]
print(f"Background points in range: {len(bg_gdf)}")

# ── high-risk intersections ──────────────────────────────────────────────
intersections = [
    {'neighborhood': 'Fenway',   'name': 'Mass Turnpike',      'lat': 42.34814, 'lon': -71.09653, 'score': 446, 'fatal': 0},
    {'neighborhood': 'Fenway',   'name': 'Commonwealth Ave',   'lat': 42.34914, 'lon': -71.09243, 'score': 211, 'fatal': 0},
    {'neighborhood': 'Fenway',   'name': 'Boylston Street',    'lat': 42.34556, 'lon': -71.09508, 'score': 178, 'fatal': 0},
    {'neighborhood': 'Fenway',   'name': 'Park Drive',         'lat': 42.34319, 'lon': -71.10069, 'score': 141, 'fatal': 0},
    {'neighborhood': 'Brighton', 'name': 'Mass Turnpike',  'lat': 42.3555, 'lon': -71.1390, 'score': 869, 'fatal': 3},
    {'neighborhood': 'Brighton', 'name': 'Commonwealth Ave',   'lat': 42.34585, 'lon': -71.14212, 'score': 294, 'fatal': 0},
    {'neighborhood': 'Brighton', 'name': 'North Beacon St',    'lat': 42.35679, 'lon': -71.15106, 'score': 234, 'fatal': 0},
    {'neighborhood': 'Brighton', 'name': 'Cambridge Street',   'lat': 42.35318, 'lon': -71.13887, 'score': 193, 'fatal': 2},
    {'neighborhood': 'Brighton', 'name': 'Washington Street',  'lat': 42.34709, 'lon': -71.15266, 'score': 175, 'fatal': 0},
]
df_pts = pd.DataFrame(intersections)

status_map = {
    'North Beacon St':    ('#27AE60', 'Improved'),
    'Commonwealth Ave':   ('#E67E22', 'Planned 2026'),
    'Mass Turnpike':      ('#7F8C8D', 'State-managed'),
    'Cambridge Street':   ('#C0392B', 'No intervention'),
    'Boylston Street':    ('#C0392B', 'No intervention'),
    'Park Drive':         ('#C0392B', 'No intervention'),
    'Washington Street':  ('#C0392B', 'No intervention'),
}
df_pts['status_color'] = df_pts['name'].map(lambda x: status_map.get(x, ('#C0392B','No intervention'))[0])
df_pts['status_label'] = df_pts['name'].map(lambda x: status_map.get(x, ('#C0392B','No intervention'))[1])

# ── load crash data ─────────────────────────
# use original crash data 's neighborhood column to filter out Fenway + Brighton points, 
# then create convex hulls to define neighborhood boundaries
df_all = pd.read_csv('output/boston_crashes_2011_2025.csv')

fenway_pts  = df_all[(df_all['has_valid_coords']==True) & (df_all['neighborhood_assigned']=='Fenway')]
brighton_pts = df_all[(df_all['has_valid_coords']==True) & (df_all['neighborhood_assigned']=='Brighton')]

from shapely.geometry import MultiPoint
fenway_hull   = MultiPoint(list(zip(fenway_pts['LON'],  fenway_pts['LAT']))).convex_hull
brighton_hull = MultiPoint(list(zip(brighton_pts['LON'], brighton_pts['LAT']))).convex_hull

fenway_gdf   = gpd.GeoDataFrame(geometry=[fenway_hull],   crs='EPSG:4326')
brighton_gdf = gpd.GeoDataFrame(geometry=[brighton_hull], crs='EPSG:4326')
print("Convex hull boundaries created")

# ── create map ─────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(13, 11), facecolor='white')
ax.set_facecolor('#F4F1EC')

# background: all crash points (gray)
df_focus = df_all[
    (df_all['has_valid_coords']==True) &
    (df_all['neighborhood_assigned'].isin(['Fenway','Brighton','Allston',
     'South End','Back Bay','Jamaica Plain','Charlestown']))
]
ax.scatter(df_focus['LON'], df_focus['LAT'],
           s=1.5, c='#BBBBBB', alpha=0.3, zorder=1, linewidths=0)

# neighborhood convex hulls
fenway_gdf.plot(ax=ax,   facecolor='#FDECEA', edgecolor='#C0392B',
                linewidth=2, alpha=0.35, zorder=2)
brighton_gdf.plot(ax=ax, facecolor='#EBF5FB', edgecolor='#2980B9',
                  linewidth=2, alpha=0.35, zorder=2)
fenway_gdf.plot(ax=ax,   facecolor='none', edgecolor='#C0392B',
                linewidth=2, linestyle='--', zorder=3)
brighton_gdf.plot(ax=ax, facecolor='none', edgecolor='#2980B9',
                  linewidth=2, linestyle='--', zorder=3)

# neighborhood labels
for name, gdf_h, color in [('FENWAY', fenway_gdf, '#C0392B'), ('BRIGHTON', brighton_gdf, '#2980B9')]:
    cx = gdf_h.geometry.centroid.x.values[0]
    cy = gdf_h.geometry.centroid.y.values[0] + 0.007
    ax.text(cx, cy, name, fontsize=12, fontweight='bold', color=color,
            ha='center', zorder=8,
            path_effects=[pe.withStroke(linewidth=3, foreground='white')])

# intersections (colored by intervention status, sized by risk score)
gdf = gpd.GeoDataFrame(
    df_pts,
    geometry=[Point(r.lon, r.lat) for r in df_pts.itertuples()],
    crs='EPSG:4326'
)
size_scale = (gdf['score'] / gdf['score'].max() * 600 + 80).values

ax.scatter(gdf.geometry.x, gdf.geometry.y,
           s=size_scale, c=gdf['status_color'],
           zorder=5, linewidths=1.8, edgecolors='white', alpha=0.95)

# Fatal crashes overlay (star marker)
fatal_mask = gdf['fatal'] > 0
ax.scatter(gdf[fatal_mask].geometry.x, gdf[fatal_mask].geometry.y,
           s=55, c='white', marker='*', zorder=6)

# labels with dynamic offsets to avoid overlap (manually tweaked for each intersection)
offsets = {
    'Mass Turnpike':    ( 0.007,  0.004),
    'Commonwealth Ave': ( 0.007, -0.004),
    'Boylston Street':  ( 0.007,  0.003),
    'Park Drive':       (-0.009,  0.003),
    'North Beacon St':  (-0.010,  0.003),
    'Cambridge Street': ( 0.007,  0.003),
    'Washington Street':(-0.010, -0.003),
}
for _, row in gdf.iterrows():
    ox_off, oy_off = offsets.get(row['name'], (0.007, 0.003))
    fatal_note = f"  ★ {row['fatal']} fatal" if row['fatal'] > 0 else ""
    ax.annotate(
        f"{row['name']}\nScore: {row['score']}{fatal_note}",
        xy=(row.geometry.x, row.geometry.y),
        xytext=(row.geometry.x + ox_off, row.geometry.y + oy_off),
        fontsize=8, color='#2C3E50',
        ha='left' if ox_off > 0 else 'right',
        arrowprops=dict(arrowstyle='-', color='#AAAAAA', lw=0.7),
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                  edgecolor='#CCCCCC', alpha=0.93, linewidth=0.5),
        zorder=7
    )

# take care of legend (using custom patches and dummy scatter points for size legend)
legend_elements = [
    mpatches.Patch(facecolor='#27AE60', edgecolor='white', label='Improved'),
    mpatches.Patch(facecolor='#E67E22', edgecolor='white', label='Planned 2026'),
    mpatches.Patch(facecolor='#7F8C8D', edgecolor='white', label='State-managed (no city action)'),
    mpatches.Patch(facecolor='#C0392B', edgecolor='white', label='No intervention'),
    plt.scatter([], [], s=80,  c='#999', alpha=0.8, edgecolors='white', label='Lower risk'),
    plt.scatter([], [], s=400, c='#999', alpha=0.8, edgecolors='white', label='Higher risk'),
    plt.scatter([], [], s=55,  c='#444', marker='*', label='Fatal crash recorded'),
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