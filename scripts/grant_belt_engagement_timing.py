"""Engagements (all sources, or regular Army only with the argument army) in Royce polygons, and land taken without one, that railroad grants crossed before cession, by timing relative to grant, cession and railhead."""
from pathlib import Path
import math
import sys
import shutil
import tempfile
import pandas as pd
import geopandas as gpd

project = Path(__file__).resolve().parents[1]
grants = project / 'data/railroad_grants'
sample = sys.argv[1] if len(sys.argv) > 1 else 'all'
suffix = '' if sample == 'all' else f'_{sample}'
equal_area = 5070

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / 'grant_belt_royce_pieces.gpkg'
    shutil.copy2(grants / 'grant_belt_royce_pieces.gpkg', working)
    pieces = gpd.read_file(working, layer='grant_belt_royce_pieces').to_crs(equal_area)
    belts = gpd.read_file(working, layer='grant_belts').to_crs(equal_area)

outstanding = pieces.loc[pieces.title_outstanding_at_grant]
polygons = outstanding.groupby('royce_cession_number').agg(
    first_grant_date=('grant_date', 'min'),
    last_cession_date=('latest_cession_date', 'max'),
    first_track_year_in_grant_belts=('first_track_year_in_piece', 'min'),
    schedule_tribe=('schedule_tribe', 'first'),
    roads=('road', lambda roads: '; '.join(sorted(set(roads)))),
).reset_index()
polygons['first_grant_date'] = pd.to_datetime(polygons.first_grant_date)
polygons['last_cession_date'] = pd.to_datetime(polygons.last_cession_date)

combined = pd.read_csv(project / 'data/engagements_combined.csv', encoding='utf-8-sig', low_memory=False)
if sample == 'army':
    combined = combined.loc[combined.force.fillna('').str.contains('regular')]
geocoded = combined.rename(columns={'id': 'row_id', 'latitude': 'reported_latitude', 'longitude': 'reported_longitude'})
located_engagements = geocoded.loc[geocoded.reported_latitude.notna()]
engagement_points = gpd.GeoDataFrame(located_engagements[['row_id']], geometry=gpd.points_from_xy(located_engagements.reported_longitude, located_engagements.reported_latitude), crs=4326).to_crs(equal_area)

royce_polygons = gpd.read_file(project / 'data/royce_dated_cessions.geojson').to_crs(equal_area)
royce_polygons['royce_cession_number'] = royce_polygons['edw.s_usa.BdyPol_TribalCededLands.cessnum'].astype(str)
royce_polygons = royce_polygons.dissolve('royce_cession_number').reset_index()
allocations = gpd.sjoin(engagement_points, royce_polygons[['royce_cession_number', 'geometry']], how='inner', predicate='within')[['row_id', 'royce_cession_number']].drop_duplicates()

uncovered = gpd.read_file(project / 'data/rail_first_map.gpkg').to_crs(equal_area)
uncovered = uncovered.loc[~uncovered.map_unit.isin(['Federal cession', 'Present-day reservation']) & uncovered.cession_year.notna()]
uncovered = uncovered.dissolve(['map_unit', 'cession_year']).reset_index()
uncovered['royce_cession_number'] = uncovered.map_unit + ' [' + uncovered.cession_year.astype(int).astype(str) + ']'
unassigned_points = engagement_points.loc[~engagement_points.row_id.isin(allocations.row_id)]
uncovered_allocations = gpd.sjoin(unassigned_points, uncovered[['royce_cession_number', 'geometry']], how='inner', predicate='within')[['row_id', 'royce_cession_number']]
print('engagements assigned to land without a Royce polygon:', uncovered_allocations.groupby('royce_cession_number').size().to_dict())
allocations = pd.concat([allocations, uncovered_allocations], ignore_index=True)
usable = geocoded.merge(allocations, on='row_id', validate='one_to_many')
usable['engagement_count'] = 1
usable['row_basis'] = 'unlocated, single candidate polygon'
usable.loc[usable.reported_latitude.notna(), 'row_basis'] = 'located point'
usable['date_precision'] = 'day'
usable.loc[usable.day.isna(), 'date_precision'] = 'month'
usable.loc[usable.month.isna(), 'date_precision'] = 'year'
usable['engagement_date'] = pd.to_datetime(dict(year=usable.year, month=usable.month.fillna(7).astype(int), day=usable.day.fillna(15).where(usable.month.notna(), 1).astype(int)), errors='coerce')
matched = usable.merge(polygons, on='royce_cession_number', validate='many_to_one')
matched['window'] = 'after last cession'
matched.loc[matched.engagement_date <= matched.last_cession_date, 'window'] = 'between grant and last cession'
matched.loc[matched.engagement_date < matched.first_grant_date, 'window'] = 'before grant'
matched['before_first_railhead'] = matched.year < matched.first_track_year_in_grant_belts
matched.loc[matched.first_track_year_in_grant_belts.isna(), 'before_first_railhead'] = True
matched['inside_grant_belt'] = pd.Series(pd.NA, index=matched.index, dtype='boolean')
located = matched.reported_latitude.notna()
points = gpd.GeoSeries(gpd.points_from_xy(matched.loc[located, 'reported_longitude'], matched.loc[located, 'reported_latitude']), crs=4326).to_crs(equal_area)
matched.loc[located, 'inside_grant_belt'] = [bool(len(belts.sindex.query(point, predicate='within'))) for point in points]
matched['count_inside_grant_belt'] = matched.engagement_count.where(matched.inside_grant_belt.fillna(False), 0)
matched['count_belt_membership_unknown'] = matched.engagement_count.where(matched.inside_grant_belt.isna(), 0)
main = matched.loc[matched.row_basis.eq('located point')]
matched.sort_values(['row_id', 'royce_cession_number']).to_csv(grants / f'grant_belt_engagements{suffix}.csv', index=False)
summary = main.groupby('window').agg(engagements=('engagement_count', 'sum'), inside_grant_belt=('count_inside_grant_belt', 'sum'), belt_membership_unknown=('count_belt_membership_unknown', 'sum')).reset_index()
between = main.loc[main.window.eq('between grant and last cession')]
for before, part in between.groupby('before_first_railhead'):
    label = 'before first railhead' if before else 'after first railhead'
    summary.loc[len(summary)] = [f'between grant and last cession, {label}', part.engagement_count.sum(), part.count_inside_grant_belt.sum(), part.count_belt_membership_unknown.sum()]
window_years = []
for polygon in polygons.itertuples():
    window_years.append(dict(
        before_grant=max(0, (polygon.first_grant_date - pd.Timestamp('1850-01-01')).days / 365.25),
        between=(polygon.last_cession_date - polygon.first_grant_date).days / 365.25,
        after=max(0, (pd.Timestamp('1902-12-31') - polygon.last_cession_date).days / 365.25),
    ))
window_years = pd.DataFrame(window_years).sum()
counts = main.loc[main.year >= 1850].groupby('window').engagement_count.sum()
rates = pd.DataFrame({
    'window': ['before grant (from 1850)', 'between grant and last cession', 'after last cession (to 1902)'],
    'engagements': [counts.get('before grant', 0), counts.get('between grant and last cession', 0), counts.get('after last cession', 0)],
    'polygon_years': [window_years['before_grant'], window_years['between'], window_years['after']],
})
rates['engagements_per_100_polygon_years'] = 100 * rates.engagements / rates.polygon_years
basis_counts = matched.loc[matched.year >= 1850].groupby(['row_basis', 'window']).engagement_count.sum().unstack(fill_value=0).reset_index()
basis_counts['distinct_engagements'] = basis_counts.row_basis.map(matched.loc[matched.year >= 1850].groupby('row_basis').row_id.nunique())
basis_counts.to_csv(grants / f'grant_belt_engagement_counts_by_basis{suffix}.csv', index=False)
print(basis_counts.round(1).to_string(index=False))
summary.to_csv(grants / f'grant_belt_engagement_summary{suffix}.csv', index=False)
rates.to_csv(grants / f'grant_belt_engagement_rates{suffix}.csv', index=False)

railhead_dates = pd.to_datetime(polygons.first_track_year_in_grant_belts.astype('Int64').astype(str) + '-01-01', errors='coerce')
between_end_before_railhead = polygons.last_cession_date.where(railhead_dates.isna() | (railhead_dates > polygons.last_cession_date), railhead_dates)
between_start_after_railhead = railhead_dates.where(railhead_dates > polygons.first_grant_date, polygons.first_grant_date)
years_before_railhead = ((between_end_before_railhead - polygons.first_grant_date).dt.days / 365.25).clip(lower=0).sum()
years_after_railhead = ((polygons.last_cession_date - between_start_after_railhead).dt.days / 365.25).where(railhead_dates.notna(), 0).clip(lower=0).sum()
between_counts = main.loc[(main.year >= 1850) & main.window.eq('between grant and last cession')].groupby('before_first_railhead').engagement_count.sum()
railhead_rates = pd.DataFrame({
    'window': ['before grant (from 1850)', 'after grant, before railroad', 'after railroad, before last cession', 'after last cession (to 1902)'],
    'engagements': [rates.engagements.iloc[0], between_counts.get(True, 0), between_counts.get(False, 0), rates.engagements.iloc[2]],
    'polygon_years': [rates.polygon_years.iloc[0], years_before_railhead, years_after_railhead, rates.polygon_years.iloc[2]],
})
railhead_rates['engagements_per_100_polygon_years'] = 100 * railhead_rates.engagements / railhead_rates.polygon_years
railhead_rates.to_csv(grants / f'grant_belt_engagement_rates_by_railhead{suffix}.csv', index=False)
print(railhead_rates.round(2).to_string(index=False))
print('polygons', len(polygons), 'engagements matched', len(matched))
print(summary.to_string(index=False))
print(rates.round(2).to_string(index=False))

all_royce = gpd.read_file(project / 'data/royce_dated_cessions.geojson').to_crs(equal_area)
all_royce['royce_cession_number'] = all_royce['edw.s_usa.BdyPol_TribalCededLands.cessnum']
date_columns = [f'edw.s_usa.BdyPol_TribalCededLandsTable.cessdate{number}' for number in range(1, 6)]
all_royce['last_cession_year'] = pd.to_datetime(all_royce[date_columns].max(axis=1), unit='ms').dt.year
all_royce = all_royce.dissolve('royce_cession_number', aggfunc={'last_cession_year': 'max'}).reset_index()
all_royce = pd.concat([all_royce, uncovered.assign(last_cession_year=uncovered.cession_year.astype(int))[['royce_cession_number', 'last_cession_year', 'geometry']]], ignore_index=True)
all_royce = all_royce.merge(polygons[['royce_cession_number', 'first_grant_date']], on='royce_cession_number', how='left')
all_royce['first_grant_year'] = all_royce.first_grant_date.dt.year
engagements_by_polygon_year = usable.loc[usable.row_basis.eq('located point')].groupby(['royce_cession_number', 'year']).engagement_count.sum().rename('engagements')
polygon_years = pd.DataFrame([(row.royce_cession_number, year, row.first_grant_year, row.last_cession_year)
                              for row in all_royce.itertuples() for year in range(1850, 1903) if year <= row.last_cession_year],
                             columns=['royce_cession_number', 'year', 'first_grant_year', 'last_cession_year'])
polygon_years['status'] = 'unceded, not under a grant'
polygon_years.loc[polygon_years.first_grant_year.notna() & (polygon_years.year >= polygon_years.first_grant_year), 'status'] = 'unceded, under a grant'
polygon_years = polygon_years.merge(engagements_by_polygon_year.reset_index(), on=['royce_cession_number', 'year'], how='left').fillna({'engagements': 0})
polygon_years['decade'] = polygon_years.year // 10 * 10
same_years = polygon_years.groupby(['decade', 'status']).agg(polygon_years=('year', 'size'), engagements=('engagements', 'sum')).reset_index()
same_years['engagements_per_100_polygon_years'] = 100 * same_years.engagements / same_years.polygon_years
overall = polygon_years.groupby('status').agg(polygon_years=('year', 'size'), engagements=('engagements', 'sum')).reset_index()
overall['engagements_per_100_polygon_years'] = 100 * overall.engagements / overall.polygon_years
same_years.to_csv(grants / f'grant_belt_engagement_rates_by_decade{suffix}.csv', index=False)

baseline = polygon_years.loc[polygon_years.status.eq('unceded, not under a grant')].groupby('year').agg(baseline_polygon_years=('year', 'size'), baseline_engagements=('engagements', 'sum')).reset_index()
baseline['baseline_rate'] = 100 * baseline.baseline_engagements / baseline.baseline_polygon_years
grant_polygon_years = pd.DataFrame([(row.royce_cession_number, year, row.first_grant_date.year, row.first_track_year_in_grant_belts)
                                    for row in polygons.itertuples() for year in range(1850, 1903)],
                                   columns=['royce_cession_number', 'year', 'grant_year', 'railroad_year'])
grant_polygon_years = grant_polygon_years.merge(engagements_by_polygon_year.reset_index(), on=['royce_cession_number', 'year'], how='left').fillna({'engagements': 0})
grant_polygon_years = grant_polygon_years.merge(baseline[['year', 'baseline_rate']], on='year', how='left')
event_time = pd.concat([
    grant_polygon_years.assign(event='grant', years_from_event=grant_polygon_years.year - grant_polygon_years.grant_year),
    grant_polygon_years.dropna(subset=['railroad_year']).assign(event='railroad', years_from_event=lambda frame: frame.year - frame.railroad_year),
])
event_time = event_time.loc[event_time.years_from_event.between(-15, 20)]
event_time['years_from_event_bin'] = (event_time.years_from_event // 3 * 3).astype(int)
event_time = event_time.groupby(['event', 'years_from_event_bin']).agg(
    polygon_years=('year', 'size'),
    engagements=('engagements', 'sum'),
    baseline_per_100_polygon_years=('baseline_rate', 'mean'),
).reset_index()
event_time['engagements_per_100_polygon_years'] = 100 * event_time.engagements / event_time.polygon_years
event_time.to_csv(grants / f'grant_belt_engagement_event_time{suffix}.csv', index=False)
print(event_time.round(1).to_string(index=False))
print(overall.round(2).to_string(index=False))
print(same_years.round(2).to_string(index=False))

west_of_98 = all_royce.set_index('royce_cession_number').geometry.to_crs(4326).centroid.x < -98
western = polygon_years.loc[polygon_years.royce_cession_number.map(west_of_98)]
western_decades = western.groupby(['decade', 'status']).agg(polygon_years=('year', 'size'), engagements=('engagements', 'sum')).reset_index()
western_decades['engagements_per_100_polygon_years'] = 100 * western_decades.engagements / western_decades.polygon_years
western_decades.to_csv(grants / f'grant_belt_engagement_rates_by_decade_west_of_98{suffix}.csv', index=False)
print(western_decades.round(2).to_string(index=False))
