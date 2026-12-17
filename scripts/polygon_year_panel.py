"""Royce polygon by year panel, 1850 to 1902: cession, railroad land grant, railroad, settlement and engagements."""
from pathlib import Path
import shutil
import tempfile
import numpy as np
import pandas as pd
import geopandas as gpd

project = Path(__file__).resolve().parents[1]
data = project / 'data'
equal_area = 5070
square_meters_per_square_mile = 2589988.11

with tempfile.TemporaryDirectory() as temporary_directory:
    cessions_copy = Path(temporary_directory) / 'indian_land_cessions.gpkg'
    pieces_copy = Path(temporary_directory) / 'grant_belt_royce_pieces.gpkg'
    shutil.copy2(data / 'indian_land_cessions.gpkg', cessions_copy)
    shutil.copy2(data / 'railroad_grants/grant_belt_royce_pieces.gpkg', pieces_copy)
    cessions = gpd.read_file(cessions_copy)
    pieces = gpd.read_file(pieces_copy, layer='grant_belt_royce_pieces').to_crs(equal_area)

cessions = cessions.loc[cessions.cessdate1.notna()].reset_index(drop=True)
cessions['royce_id'] = cessions.index + 1
cessions = cessions.to_crs(equal_area)
date_columns = [f'cessdate{number}' for number in range(1, 6)]
cessions['first_cession_year'] = cessions[date_columns].apply(lambda row: pd.to_datetime(row).min().year, axis=1)
cessions['last_cession_year'] = cessions[date_columns].apply(lambda row: pd.to_datetime(row).max().year, axis=1)
cessions['area_square_miles'] = cessions.area / square_meters_per_square_mile
cessions['centroid_longitude'] = cessions.geometry.centroid.to_crs(4326).x
cessions['west_of_98th_meridian'] = cessions.centroid_longitude < -98

timing = pd.read_csv(data / 'cession_timing.csv').dropna(subset=['royce_id'])
timing = timing[['royce_id', 'region', 'rail_year', 'settlement_year']].replace([np.inf, -np.inf], np.nan)
timing['royce_id'] = timing.royce_id.astype(int)
polygons = cessions[['royce_id', 'cessnum', 'schdtrb', 'first_cession_year', 'last_cession_year', 'area_square_miles', 'centroid_longitude', 'west_of_98th_meridian', 'geometry']].merge(timing, on='royce_id', how='left')

outstanding = pieces.loc[pieces.title_outstanding_at_grant].copy()
outstanding['piece_square_miles'] = outstanding.area / square_meters_per_square_mile
grants = outstanding.groupby('royce_cession_number').agg(
    grant_year=('grant_date', lambda dates: pd.to_datetime(dates).min().year),
    grant_square_miles=('piece_square_miles', 'sum'),
).reset_index().rename(columns={'royce_cession_number': 'cessnum'})
polygons['cessnum'] = polygons.cessnum.astype(str)
grants['cessnum'] = grants.cessnum.astype(str)
polygons = polygons.merge(grants, on='cessnum', how='left')
polygons['grant_share'] = (polygons.grant_square_miles / polygons.groupby('cessnum').area_square_miles.transform('sum')).fillna(0).clip(upper=1)

engagements = pd.read_csv(data / 'engagements_combined.csv', encoding='utf-8-sig', low_memory=False)
engagements = engagements.loc[engagements.latitude.notna() & engagements.year.between(1850, 1902)]
engagements['regular_army'] = engagements.force.fillna('').str.contains('regular')
points = gpd.GeoDataFrame(engagements[['id', 'year', 'regular_army']], geometry=gpd.points_from_xy(engagements.longitude, engagements.latitude), crs=4326).to_crs(equal_area)
located = gpd.sjoin(points, polygons[['royce_id', 'geometry']], how='inner', predicate='within')
engagement_counts = located.groupby(['royce_id', 'year']).agg(engagements=('id', 'size'), regular_army_engagements=('regular_army', 'sum')).reset_index()

railroads = gpd.read_file(data / 'railroads/RR1826-1911Modified103123.shp')[['InOpBy', 'geometry']].to_crs(equal_area)
railroads['in_operation_by'] = pd.to_numeric(railroads.InOpBy, errors='coerce')
railroads = railroads.loc[railroads.in_operation_by.between(1826, 1911)]
first_track = gpd.sjoin(railroads[['in_operation_by', 'geometry']], polygons[['royce_id', 'geometry']], how='inner', predicate='intersects').groupby('royce_id').in_operation_by.min().rename('first_track_year').reset_index()
polygons = polygons.merge(first_track, on='royce_id', how='left')

polygons = polygons.drop(columns='geometry')
panel = polygons.merge(pd.DataFrame({'year': range(1850, 1903)}), how='cross')
panel = panel.merge(engagement_counts, on=['royce_id', 'year'], how='left').fillna({'engagements': 0, 'regular_army_engagements': 0})
panel.sort_values(['royce_id', 'year']).to_csv(data / 'polygon_year_panel.csv', index=False)
print('polygons', panel.royce_id.nunique(), 'polygon-years', len(panel))
print('with a grant while unceded', polygons.grant_year.notna().sum())
print('engagements in panel', int(panel.engagements.sum()), 'regular army', int(panel.regular_army_engagements.sum()))
print(polygons[['last_cession_year', 'grant_year', 'first_track_year', 'rail_year', 'settlement_year']].describe().round(0).to_string())
