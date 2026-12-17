"""Clean location table for the Heitman (1903) Indian engagements, one row per engagement, built from heitman_geocoded.csv.
Usage: python heitman_engagement_locations.py <project>"""
import sys
from pathlib import Path

import pandas as pd

heitman_folder = Path(sys.argv[1]) / 'data/heitman'
geocoded = pd.read_csv(heitman_folder / 'heitman_geocoded.csv', low_memory=False)
engagements = pd.read_csv(heitman_folder / 'heitman_engagements_1790_1902.csv')[['row_id', 'month', 'day', 'date_text', 'state_or_territory', 'troops_engaged', 'book_page']]
locations = geocoded[['row_id', 'year', 'place', 'location_basis', 'location_status', 'reported_latitude', 'reported_longitude', 'uncertainty_km',
                      'geocode_method', 'location_source_citation', 'feature_class']].merge(engagements, on='row_id', how='left')
missing_radius = locations.reported_latitude.notna() & locations.uncertainty_km.isna()
is_post = locations.geocode_method.fillna('').str.contains('post', case=False)
near = locations.place.fillna('').str.contains(r'(?i)\bnear\b')
wide = locations.feature_class.isin(['Range', 'Ridge', 'Area', 'Basin', 'Valley', 'Flat', 'Plain', 'Swamp', 'Island', 'Bay', 'Lake'])
default_radius = pd.Series(5.0, index=locations.index).mask(wide, 20.0).mask(is_post, 3.0).mask(near, 15.0)
locations.loc[missing_radius, 'uncertainty_km'] = default_radius[missing_radius]
locations.loc[missing_radius, 'geocode_method'] = locations.loc[missing_radius, 'geocode_method'] + '; default radius (3 km at a post, 15 km when Heitman says near, 20 km for a range, valley or swamp, otherwise 5 km)'
located = locations.reported_latitude.notna()
identified = locations.location_basis.str.startswith('identified')
locations['location_source'] = locations.location_basis.str.replace('identified: ', '', regex=False)
locations['identification'] = locations.geocode_method.where(identified, '')
locations['location_method'] = locations.geocode_method.where(~identified & located, '')
residue_path = heitman_folder / 'heitman_residue_place_name_points.csv'
residue_reasons = pd.read_csv(residue_path).set_index('row_id').method if residue_path.exists() else pd.Series(dtype=str)
locations['not_located_reason'] = locations.row_id.map(residue_reasons).fillna(locations.location_status).where(~located, '')
locations['location_source_citation'] = locations.location_source_citation.where(located | identified, 'not found')
locations = locations.rename(columns={'place': 'place_as_printed', 'state_or_territory': 'state_as_printed', 'reported_latitude': 'latitude',
                                      'reported_longitude': 'longitude', 'book_page': 'heitman_page'})
locations = locations[['row_id', 'year', 'month', 'day', 'date_text', 'place_as_printed', 'state_as_printed', 'troops_engaged', 'heitman_page',
                       'location_source', 'identification', 'latitude', 'longitude', 'uncertainty_km', 'location_method', 'location_source_citation',
                       'not_located_reason']].sort_values('row_id')
locations.to_csv(heitman_folder / 'heitman_engagement_locations.csv', index=False)
print(locations.location_source.value_counts().to_string())
print('located', int(locations.latitude.notna().sum()), 'of', len(locations), 'located without an uncertainty', int((locations.latitude.notna() & locations.uncertainty_km.isna()).sum()))
