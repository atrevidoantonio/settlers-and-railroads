"""Land inside railroad grant place limits on which Indigenous title was still outstanding at the grant act date (Royce cessions and land taken without a Royce polygon)."""
from pathlib import Path
import shutil
import tempfile
import pandas as pd
import geopandas as gpd

project = Path(__file__).resolve().parents[1]
grants = project / 'data/railroad_grants'
equal_area = 5070
square_metres_per_acre = 4046.8564224

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / 'charter_corridors_fixed.gpkg'
    shutil.copy2(grants / 'charter_corridors_fixed.gpkg', working)
    charter_belts = gpd.read_file(working, layer='corridor_grant_belts')
    fixed_belts = gpd.read_file(working, layer='fixed_corridor_belts')
    fixed_lines = gpd.read_file(working, layer='fixed_corridor_lines')
    route_points = gpd.read_file(working, layer='route_points')
    fixed_points = gpd.read_file(working, layer='fixed_points')

charter_belts = charter_belts.loc[~(charter_belts.citation.eq('14 Stat. 292') & charter_belts.road.str.startswith('Colorado Chiquito'))]
charter_belts['belt_source'] = 'corridor_grant_belts'
fixed_belts = fixed_belts.merge(fixed_lines[['road', 'act_date', 'point_sequence']], on='road', how='left')
fixed_belts['road'] = fixed_belts.road + fixed_belts.portion.map({'all': '', 'states': ' (states)', 'territories': ' (territories)'})
fixed_belts['belt_source'] = 'fixed_corridor_belts'
belts = pd.concat([charter_belts[['act_date', 'citation', 'road', 'point_sequence', 'miles_each_side', 'belt_source', 'geometry']],
                   fixed_belts[['act_date', 'citation', 'road', 'point_sequence', 'miles_each_side', 'belt_source', 'geometry']]], ignore_index=True)
belts = gpd.GeoDataFrame(belts, crs=4326).to_crs(equal_area)
belts['grant_date'] = pd.to_datetime(belts.act_date).dt.date
belts['belt_acres'] = belts.area / square_metres_per_acre

points = pd.concat([route_points[['point_key', 'geometry']], fixed_points[['point_key', 'geometry']]]).drop_duplicates('point_key')
points = gpd.GeoDataFrame(points, crs=4326).to_crs(equal_area).set_index('point_key')

royce = gpd.read_file(project / 'data/royce_dated_cessions.geojson').to_crs(equal_area)
date_columns = [f'edw.s_usa.BdyPol_TribalCededLandsTable.cessdate{number}' for number in range(1, 6)]
royce['earliest_cession_date'] = pd.to_datetime(royce[date_columns].min(axis=1), unit='ms').dt.date
royce['latest_cession_date'] = pd.to_datetime(royce[date_columns].max(axis=1), unit='ms').dt.date
royce['royce_cession_number'] = royce['edw.s_usa.BdyPol_TribalCededLands.cessnum']
royce['schedule_tribe'] = royce['edw.s_usa.BdyPol_TribalCededLandsTable.schdtrb']
royce = royce[['royce_cession_number', 'schedule_tribe', 'earliest_cession_date', 'latest_cession_date', 'geometry']].copy()
royce['geometry'] = royce.make_valid()

# Land taken without a Royce polygon (California, Dakota, Texas and the older eastern classes), dated as in cession_timing_data.R.
# Years only; set to July 1.
uncovered = gpd.read_file(project / 'data/rail_first_map.gpkg').to_crs(equal_area)
uncovered = uncovered.loc[~uncovered.map_unit.isin(['Federal cession', 'Present-day reservation']) & uncovered.cession_year.notna()]
uncovered = uncovered.dissolve(['map_unit', 'cession_year']).reset_index()
uncovered_dates = pd.to_datetime(uncovered.cession_year.astype(int).astype(str) + '-07-01').dt.date
uncovered = gpd.GeoDataFrame(dict(
    royce_cession_number=uncovered.map_unit + ' [' + uncovered.cession_year.astype(int).astype(str) + ']',
    schedule_tribe=None,
    earliest_cession_date=uncovered_dates,
    latest_cession_date=uncovered_dates,
), geometry=uncovered.make_valid().values, crs=equal_area)
royce = pd.concat([royce, uncovered], ignore_index=True)

pieces = gpd.overlay(belts.reset_index(names='belt_id'), royce, how='intersection', keep_geom_type=True)
pieces['intersection_acres'] = pieces.area / square_metres_per_acre
pieces['title_outstanding_at_grant'] = pieces.latest_cession_date > pieces.grant_date
pieces['no_cession_before_grant'] = pieces.earliest_cession_date > pieces.grant_date
pieces['years_from_grant_to_last_cession'] = (pd.to_datetime(pieces.latest_cession_date) - pd.to_datetime(pieces.grant_date)).dt.days / 365.25

def statutory_point_inside(row):
    keys = [key.strip() for key in str(row.point_sequence).split('>') if key.strip() in points.index]
    polygon = royce.loc[royce.royce_cession_number.eq(row.royce_cession_number), 'geometry'].union_all()
    return any(polygon.contains(points.loc[key, 'geometry']) for key in keys)

pieces['contains_statutory_point'] = pieces.apply(statutory_point_inside, axis=1)

track = gpd.read_file(project / 'data/railroads/RR1826-1911Modified103123.shp').to_crs(equal_area)[['InOpBy', 'geometry']]
track_in_pieces = gpd.overlay(track, pieces[['belt_id', 'royce_cession_number', 'geometry']], how='intersection', keep_geom_type=True)
track_in_pieces = track_in_pieces.loc[track_in_pieces.length > 0]
pieces = pieces.merge(track_in_pieces.groupby(['belt_id', 'royce_cession_number']).InOpBy.min().rename('first_track_year_in_piece').reset_index(), on=['belt_id', 'royce_cession_number'], how='left')
track_in_polygons = gpd.sjoin(track, royce[['royce_cession_number', 'geometry']], how='inner', predicate='intersects')
pieces = pieces.merge(track_in_polygons.groupby('royce_cession_number').InOpBy.min().rename('first_track_year_in_polygon').reset_index(), on='royce_cession_number', how='left')
pieces['grant_year'] = pd.to_datetime(pieces.grant_date).dt.year
pieces['last_cession_year'] = pd.to_datetime(pieces.latest_cession_date).dt.year
pieces['sequence_in_piece'] = 'no track in piece through 1916'
pieces.loc[pieces.first_track_year_in_piece > pieces.last_cession_year, 'sequence_in_piece'] = 'grant, cession, then track'
pieces.loc[pieces.first_track_year_in_piece == pieces.last_cession_year, 'sequence_in_piece'] = 'grant, then cession and track in the same year'
pieces.loc[pieces.first_track_year_in_piece < pieces.last_cession_year, 'sequence_in_piece'] = 'grant, track, then cession'
pieces['sequence_in_polygon'] = 'no track in polygon through 1916'
pieces.loc[pieces.first_track_year_in_polygon > pieces.last_cession_year, 'sequence_in_polygon'] = 'grant, cession, then track'
pieces.loc[pieces.first_track_year_in_polygon == pieces.last_cession_year, 'sequence_in_polygon'] = 'grant, then cession and track in the same year'
pieces.loc[pieces.first_track_year_in_polygon < pieces.last_cession_year, 'sequence_in_polygon'] = 'grant, track, then cession'
pieces['years_from_last_cession_to_track_in_piece'] = pieces.first_track_year_in_piece - pieces.last_cession_year
pieces.drop(columns='geometry').sort_values(['grant_date', 'road', 'earliest_cession_date']).to_csv(grants / 'grant_belt_royce_intersections.csv', index=False)
with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / 'grant_belt_royce_pieces.gpkg'
    belts.to_crs(4326)[['act_date', 'citation', 'road', 'miles_each_side', 'geometry']].to_file(working, layer='grant_belts', driver='GPKG')
    pieces.to_crs(4326).to_file(working, layer='grant_belt_royce_pieces', driver='GPKG')
    shutil.copy2(working, grants / 'grant_belt_royce_pieces.gpkg')

summary_rows = []
for belt_id, belt in belts.iterrows():
    belt_pieces = pieces.loc[pieces.belt_id.eq(belt_id)]
    outstanding = belt_pieces.loc[belt_pieces.title_outstanding_at_grant]
    outstanding_determinate = outstanding.loc[outstanding.contains_statutory_point]
    never_ceded_before = belt_pieces.loc[belt_pieces.no_cession_before_grant]
    summary_rows.append(dict(
        act_date=belt.act_date, citation=belt.citation, road=belt.road, miles_each_side=belt.miles_each_side, belt_source=belt.belt_source,
        belt_acres=belt.belt_acres,
        acres_in_royce_polygons=belt_pieces.union_all().area / square_metres_per_acre if len(belt_pieces) else 0.0,
        acres_title_outstanding_at_grant=outstanding.union_all().area / square_metres_per_acre if len(outstanding) else 0.0,
        acres_no_cession_before_grant=never_ceded_before.union_all().area / square_metres_per_acre if len(never_ceded_before) else 0.0,
        acres_outstanding_in_polygons_with_statutory_point=outstanding_determinate.union_all().area / square_metres_per_acre if len(outstanding_determinate) else 0.0,
        royce_polygons_outstanding='; '.join(sorted(outstanding.royce_cession_number.astype(str).unique())),
        latest_cession_after_grant=outstanding.latest_cession_date.max() if len(outstanding) else None,
    ))
summary = pd.DataFrame(summary_rows)
summary['share_title_outstanding_at_grant'] = summary.acres_title_outstanding_at_grant / summary.belt_acres
summary.sort_values('act_date').to_csv(grants / 'grant_belt_cession_timing_summary.csv', index=False)

all_belts = belts.union_all()
outstanding_union = pieces.loc[pieces.title_outstanding_at_grant].union_all()
determinate_union = pieces.loc[pieces.title_outstanding_at_grant & pieces.contains_statutory_point].union_all()
totals = dict(
    belts=len(belts),
    acres_within_place_limits_union=all_belts.area / square_metres_per_acre,
    acres_title_outstanding_at_grant_union=outstanding_union.area / square_metres_per_acre,
    acres_outstanding_in_polygons_with_statutory_point_union=determinate_union.area / square_metres_per_acre,
)
southwest_statute_dated = pieces.royce_cession_number.astype(str).isin(['684', '685', '686', '687', '688', '689'])
totals['acres_title_outstanding_at_grant_excluding_royce_684_689_union'] = pieces.loc[pieces.title_outstanding_at_grant & ~southwest_statute_dated].union_all().area / square_metres_per_acre
outstanding_pieces = pieces.loc[pieces.title_outstanding_at_grant].sort_values('years_from_grant_to_last_cession')
totals['area_weighted_median_years_from_grant_to_last_cession'] = outstanding_pieces.years_from_grant_to_last_cession[outstanding_pieces.intersection_acres.cumsum() >= outstanding_pieces.intersection_acres.sum() / 2].iloc[0]
totals['share_title_outstanding_at_grant'] = totals['acres_title_outstanding_at_grant_union'] / totals['acres_within_place_limits_union']
outstanding_pieces = pieces.loc[pieces.title_outstanding_at_grant]
for scope in ['piece', 'polygon']:
    shares = outstanding_pieces.groupby(f'sequence_in_{scope}').intersection_acres.sum() / outstanding_pieces.intersection_acres.sum()
    for sequence, share in shares.items():
        totals[f'share_of_outstanding_acres_{scope}: {sequence}'] = share
reliable_dates = outstanding_pieces.loc[~outstanding_pieces.royce_cession_number.astype(str).isin(['684', '685', '686', '687', '688', '689'])]
shares = reliable_dates.groupby('sequence_in_piece').intersection_acres.sum() / reliable_dates.intersection_acres.sum()
for sequence, share in shares.items():
    totals[f'share_of_outstanding_acres_piece_excluding_royce_684_689: {sequence}'] = share
with_track = outstanding_pieces.dropna(subset=['first_track_year_in_piece']).sort_values('years_from_last_cession_to_track_in_piece')
totals['area_weighted_median_years_from_last_cession_to_track_in_piece'] = with_track.years_from_last_cession_to_track_in_piece[with_track.intersection_acres.cumsum() >= with_track.intersection_acres.sum() / 2].iloc[0]
pd.Series(totals).to_csv(grants / 'grant_belt_cession_timing_totals.csv', header=['value'])
print(pd.Series(totals).to_string())
