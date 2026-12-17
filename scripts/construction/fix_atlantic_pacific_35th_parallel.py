"""Atlantic and Pacific place limits along the thirty-fifth parallel, 14 Stat. 292 sec. 1.

The act runs the line from Albuquerque by way of the Agua Frio or other suitable pass to the head-waters of the
Colorado Chiquito, "and thence, along the thirty-fifth parallel of latitude, as near as may be found most suitable
for a railway route, to the Colorado River, at such point as may be selected by said company for crossing."
The previous belt anchored on the GNIS source point of the Little Colorado, south of the parallel.
Replaces only the Atlantic and Pacific rows of fixed_corridor_lines and fixed_corridor_belts.
"""
from pathlib import Path
import shutil
import tempfile
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString

project = Path(__file__).resolve().parents[2]
grants = project / 'data/railroad_grants'
corridor_file = grants / 'charter_corridors_fixed.gpkg'
backup_file = grants / 'charter_corridors_fixed_before_ap_35th_parallel.gpkg'
equal_area = 5070
metres_per_mile = 1609.344
parallel_latitude = 35.0
parallel_step_degrees = 0.05
miles_each_side = 40
previous_road = 'Atlantic and Pacific: Colorado Chiquito headwaters to the Colorado crossing'
road = 'Atlantic and Pacific: Albuquerque along the thirty-fifth parallel to the Colorado crossing'
point_sequence = 'albuquerque > ap_35th_parallel_east > ap_35th_parallel_west > ap_colorado_crossing'

if not backup_file.exists():
    shutil.copy2(corridor_file, backup_file)

with tempfile.TemporaryDirectory() as temporary_directory:
    working = Path(temporary_directory) / 'charter_corridors_fixed.gpkg'
    shutil.copy2(corridor_file, working)
    route_points = gpd.read_file(working, layer='route_points').set_index('point_key')
    fixed_points = gpd.read_file(working, layer='fixed_points')
    fixed_lines = gpd.read_file(working, layer='fixed_corridor_lines')
    fixed_belts = gpd.read_file(working, layer='fixed_corridor_belts')

    albuquerque = route_points.loc['albuquerque', 'geometry']
    colorado_river_at_parallel = route_points.loc['colorado_river_at_35n', 'geometry']
    colorado_crossing = fixed_points.set_index('point_key').loc['ap_colorado_crossing', 'geometry']

    parallel_longitudes = np.arange(albuquerque.x, colorado_river_at_parallel.x, -parallel_step_degrees)
    parallel_longitudes = np.append(parallel_longitudes, colorado_river_at_parallel.x)
    line = LineString(
        [(albuquerque.x, albuquerque.y)]
        + [(longitude, parallel_latitude) for longitude in parallel_longitudes]
        + [(colorado_crossing.x, colorado_crossing.y)]
    )

    parallel_points = gpd.GeoDataFrame(
        pd.DataFrame({
            'point_key': ['ap_35th_parallel_east', 'ap_35th_parallel_west'],
            'statute_section': '14 Stat. 292 sec. 1',
            'element': ['Thirty-fifth parallel at the longitude of Albuquerque', 'Thirty-fifth parallel at the Colorado River'],
            'evidence_type': 'statutory rule',
            'fixing_document': 'along the thirty-fifth parallel of latitude, as near as may be found most suitable for a railway route, to the Colorado River',
            'document_date': '1866-07-27',
            'citation': '14 Stat. 292, ch. 278, sec. 1',
            'location_method': 'coordinates',
            'latitude': parallel_latitude,
            'longitude': [albuquerque.x, colorado_river_at_parallel.x],
            'note': [
                'Albuquerque (GNIS 928679) lies on the parallel; the pass to the Colorado Chiquito is not located, so the line follows the parallel from Albuquerque.',
                'Colorado River centerline at 35 degrees north (Natural Earth 10m rivers), as in route point colorado_river_at_35n.',
            ],
            'charter_date': '1866-07-27',
            'fixed_after_charter': False,
        }),
        geometry=gpd.points_from_xy([albuquerque.x, colorado_river_at_parallel.x], [parallel_latitude, parallel_latitude]),
        crs=4326,
    )
    fixed_points = pd.concat([fixed_points.loc[~fixed_points.point_key.isin(parallel_points.point_key)], parallel_points], ignore_index=True)

    line_index = fixed_lines.index[fixed_lines.road.isin([previous_road, road])]
    fixed_lines.loc[line_index, 'road'] = road
    fixed_lines.loc[line_index, 'point_sequence'] = point_sequence
    fixed_lines.loc[line_index, 'fixed_points'] = 3
    fixed_lines.loc[line_index, 'geometry'] = line
    fixed_lines.loc[line_index, 'length_miles'] = round(gpd.GeoSeries([line], crs=4326).to_crs(equal_area).length.iloc[0] / metres_per_mile, 1)

    belt = gpd.GeoSeries([line], crs=4326).to_crs(equal_area).buffer(miles_each_side * metres_per_mile, cap_style='flat').to_crs(4326).iloc[0]
    belt_index = fixed_belts.index[fixed_belts.road.isin([previous_road, road])]
    fixed_belts.loc[belt_index, 'road'] = road
    fixed_belts.loc[belt_index, 'geometry'] = belt

    gpd.GeoDataFrame(fixed_points, crs=4326).to_file(working, layer='fixed_points', driver='GPKG')
    fixed_lines.to_file(working, layer='fixed_corridor_lines', driver='GPKG')
    fixed_belts.to_file(working, layer='fixed_corridor_belts', driver='GPKG')
    shutil.copy2(working, corridor_file)

segments = pd.read_csv(grants / 'fixed_segments.csv', dtype=str)
segments.loc[segments.road.isin([previous_road, road]), ['road', 'point_sequence']] = [road, point_sequence]
segments.to_csv(grants / 'fixed_segments.csv', index=False)

sources = pd.read_csv(grants / 'fixed_points_sources.csv', dtype=str)
sources = pd.concat([
    sources.loc[~sources.point_key.isin(parallel_points.point_key)],
    parallel_points.drop(columns=['geometry', 'charter_date', 'fixed_after_charter']).astype(str),
], ignore_index=True)
sources.to_csv(grants / 'fixed_points_sources.csv', index=False)

print(fixed_lines.loc[line_index, ['road', 'point_sequence', 'length_miles']].to_string())
