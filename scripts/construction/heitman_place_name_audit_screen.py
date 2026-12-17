"""Step 1 screen of the place-name matches in heitman_engagement_locations.csv for wrong-place errors.
Output: data/heitman/heitman_place_name_audit_screen.csv. Usage: python heitman_place_name_audit_screen.py <project>"""
import re
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

project = Path(sys.argv[1])
heitman_folder = project / 'data/heitman'
locations = pd.read_csv(heitman_folder / 'heitman_engagement_locations.csv')
geocoded = pd.read_csv(heitman_folder / 'heitman_geocoded.csv', low_memory=False).set_index('row_id')
posts = pd.read_csv(heitman_folder / 'army_posts_gazetteer.csv')
gnis = pd.read_pickle('/tmp/gnis_all.pkl').drop_duplicates('FEATURE_ID')
gnis['PRIM_LAT_DEC'] = pd.to_numeric(gnis.PRIM_LAT_DEC, errors='coerce')
gnis['PRIM_LONG_DEC'] = pd.to_numeric(gnis.PRIM_LONG_DEC, errors='coerce')
gnis = gnis[gnis.PRIM_LAT_DEC.abs() > 1].set_index('FEATURE_ID')
variants = pd.read_pickle('/tmp/gnis_variants.pkl').dropna()
variants = variants[variants.feature_id.isin(gnis.index)]
modern_states = gpd.read_file(project / 'data/boundaries/cb_2018_us_state_20m.shp')[['STUSPS', 'geometry']]
adjacent_states = {row.STUSPS: set(modern_states[modern_states.geometry.touches(row.geometry)].STUSPS) for row in modern_states.itertuples()}
counties = gpd.read_file('/tmp/newberry_audit.gpkg', columns=['STATE_TERR', 'START_N', 'END_N'])

sys.path.insert(0, str(project / 'scripts'))
ARM = {'inf': 'inf', 'cav': 'cav', 'dragoons': 'dragoons', 'art': 'art', 'arty': 'art', 'mtd rifles': 'rifles', 'mounted rifles': 'rifles', 'mounted riflemen': 'rifles'}


def company_tokens(troops):
    tokens, regiments = set(), set()
    for clause in str(troops).lower().split(';'):
        for segment in re.split(r'(?<=inf|cav|art)\b\.?', clause):
            match = re.search(r'(\d{1,2})\s+(mtd rifles|mounted rifles|mounted riflemen|dragoons|arty|inf|cav|art)\b', segment)
            if not match:
                continue
            regiment = f'{match.group(1)} {ARM[match.group(2)]}'
            regiments.add(regiment)
            letters = re.findall(r'\b([a-m])\b', segment[:match.start()].replace('detachs', '').replace('detach', ''))
            tokens |= {f'{letter.upper()} {regiment}' for letter in letters if letter != 'j'}
    return tokens, regiments


def haversine_km(latitude_a, longitude_a, latitude_b, longitude_b):
    radians = np.pi / 180
    return 12742 * np.arcsin(np.sqrt(np.sin((latitude_b - latitude_a) * radians / 2) ** 2 + np.cos(latitude_a * radians) * np.cos(latitude_b * radians) * np.sin((longitude_b - longitude_a) * radians / 2) ** 2))


locations['event_date'] = pd.to_datetime(dict(year=locations.year, month=locations.month.fillna(6), day=locations.day.fillna(15)), errors='coerce')
parsed = locations.troops_engaged.map(company_tokens)
locations['company_tokens'] = parsed.map(lambda value: value[0])
locations['regiment_tokens'] = parsed.map(lambda value: value[1])
matches = locations[locations.location_source == 'place-name match'].copy()
reference = locations[locations.latitude.notna() & (locations.location_source != 'place-name match')].copy()

PERIOD_NAMES = {'Ariz': {'Arizona Territory', 'Arizona', 'New Mexico Territory'}, 'N Mex': {'New Mexico Territory', 'New Mexico'}, 'N. Mex': {'New Mexico Territory', 'New Mexico'},
                'Dak': {'Dakota Territory'}, 'S Dak': {'South Dakota', 'Dakota Territory'}, 'N Dak': {'North Dakota', 'Dakota Territory'}, 'Tex': {'Texas', 'Texas Republic'},
                'Fla': {'Florida', 'Florida Territory'}, 'Kans': {'Kansas', 'Kansas Territory'}, 'Oreg': {'Oregon', 'Oregon Territory', 'Oregon Country'},
                'Mont': {'Montana', 'Montana Territory'}, 'Ind T': {'Indian Territory', 'Oklahoma Territory', 'Unorganized Federal Territory'}, 'Wyo': {'Wyoming', 'Wyoming Territory'},
                'Nebr': {'Nebraska', 'Nebraska Territory'}, 'Cal': {'California'}, 'Colo': {'Colorado', 'Colorado Territory'}, 'Idaho': {'Idaho', 'Idaho Territory'},
                'Nev': {'Nevada', 'Utah Territory'}, 'Wash T': {'Washington Territory'}, 'Utah': {'Utah', 'Utah Territory'}, 'Ill': {'Illinois'}, 'Ga': {'Georgia'}, 'Ohio': {'Ohio', 'Indiana'}}


def period_modern_states(label, year):
    accepted = {'Ariz': {'AZ'} | ({'NV'} if year < 1867 else set()), 'N Mex': {'NM'} | ({'AZ', 'CO'} if year < 1864 else set()), 'N. Mex': {'NM'},
                'Dak': {'SD', 'ND'} | ({'WY', 'MT', 'NE'} if year <= 1868 else set()), 'S Dak': {'SD'}, 'N Dak': {'ND'}, 'Tex': {'TX'}, 'Fla': {'FL'},
                'Kans': {'KS'} | ({'CO'} if year < 1862 else set()), 'Oreg': {'OR'} | ({'WA', 'ID'} if year < 1854 else set()), 'Mont': {'MT'}, 'Ind T': {'OK'},
                'Wyo': {'WY'}, 'Nebr': {'NE'} | ({'WY', 'MT', 'SD', 'ND', 'CO'} if year < 1862 else set()), 'Cal': {'CA'}, 'Colo': {'CO'},
                'Idaho': {'ID'} | ({'MT', 'WY'} if year < 1869 else set()), 'Nev': {'NV'}, 'Wash T': {'WA'} | ({'ID', 'MT'} if year < 1864 else set()),
                'Utah': {'UT'} | ({'NV', 'CO', 'WY'} if year < 1869 else set()), 'Ill': {'IL'}, 'Ga': {'GA'}, 'Ohio': {'OH', 'IN'}}
    return accepted.get(label, set())


points = gpd.GeoDataFrame(matches[['row_id']], geometry=gpd.points_from_xy(matches.longitude, matches.latitude), crs=4326)
points['modern_state'] = gpd.sjoin(points, modern_states.to_crs(4326), how='left', predicate='within').groupby(level=0).STUSPS.first()
county_hits = gpd.sjoin(points, counties.to_crs(4326), how='left', predicate='within')
county_hits['event_number'] = county_hits.row_id.map(matches.set_index('row_id').event_date.dt.strftime('%Y%m%d').astype(float))
county_hits = county_hits[(county_hits.START_N <= county_hits.event_number) & (county_hits.END_N >= county_hits.event_number)]
period_territory = county_hits.groupby('row_id').STATE_TERR.agg(lambda values: '; '.join(sorted(set(values))))
matches['modern_state_of_point'] = matches.row_id.map(points.set_index('row_id').modern_state)
matches['period_territory_of_point'] = matches.row_id.map(period_territory)


def state_check(row):
    if pd.isna(row.state_as_printed):
        return 'no state printed'
    if pd.isna(row.modern_state_of_point):
        return 'outside'
    if pd.notna(row.period_territory_of_point) and set(row.period_territory_of_point.split('; ')) & PERIOD_NAMES.get(row.state_as_printed, set()):
        return 'inside (period county)'
    if row.modern_state_of_point in period_modern_states(row.state_as_printed, row.year):
        return 'inside (period territory extent)'
    return 'outside'


matches['printed_state_check'] = matches.apply(state_check, axis=1)

feature_id_pattern = re.compile(r'\((\d+), ([A-Za-z /]+), ([A-Z]{2})\)')
coordinate_index = gnis.assign(coordinate_key=gnis.PRIM_LAT_DEC.round(5).astype(str) + ',' + gnis.PRIM_LONG_DEC.round(5).astype(str)).reset_index()
coordinate_index = coordinate_index.drop_duplicates('coordinate_key').set_index('coordinate_key').FEATURE_ID


def matched_feature(row):
    found = feature_id_pattern.search(str(row.location_method))
    if found and found.group(1) in gnis.index:
        return found.group(1)
    if row.row_id in geocoded.index:
        geocoded_id = geocoded.at[row.row_id, 'gnis_feature_id']
        if pd.notna(geocoded_id) and str(int(geocoded_id)) in gnis.index:
            return str(int(geocoded_id))
    return coordinate_index.get(f'{round(row.latitude, 5)},{round(row.longitude, 5)}')


matches['matched_feature_id'] = matches.apply(matched_feature, axis=1)
is_post = matches.location_method.str.startswith('documented post location')
matches['matched_feature_name'] = matches.matched_feature_id.map(gnis.FEATURE_NAME)
matches.loc[is_post, 'matched_feature_name'] = matches.loc[is_post, 'location_method'].str.extract(r'chosen by engagement date: (.+?) \(', expand=False)
matches['matched_feature_class'] = matches.matched_feature_id.map(gnis.FEATURE_CLASS)
matches.loc[is_post, 'matched_feature_class'] = 'Military (post gazetteer)'
matches['matched_feature_state'] = matches.matched_feature_id.map(gnis.STATE_ALPHA)


def normalized(name):
    return re.sub(r'\s+', ' ', re.sub(r'\(historical\)|[^a-z ]', ' ', str(name).lower())).strip()


gnis['normalized_name'] = gnis.FEATURE_NAME.map(normalized)
variants['normalized_name'] = variants.feature_name.map(normalized)
variants['STATE_ALPHA'] = variants.feature_id.map(gnis.STATE_ALPHA)
name_states = pd.concat([gnis.reset_index()[['FEATURE_ID', 'normalized_name', 'STATE_ALPHA']].rename(columns={'FEATURE_ID': 'feature_id'}),
                         variants[['feature_id', 'normalized_name', 'STATE_ALPHA']]]).drop_duplicates(['feature_id', 'normalized_name'])
name_groups = name_states.groupby('normalized_name')
posts['normalized_name'] = posts.name.map(normalized)


def candidate_count(row):
    if pd.isna(row.matched_feature_name):
        return np.nan
    name = normalized(row.matched_feature_name)
    if row.matched_feature_class == 'Military (post gazetteer)':
        return int(posts.normalized_name.eq(name).sum())
    region = period_modern_states(row.state_as_printed, row.year) if pd.notna(row.state_as_printed) else {row.matched_feature_state}
    region = region | set().union(*[adjacent_states.get(state, set()) for state in region]) if region else {row.matched_feature_state}
    if name not in name_groups.groups:
        return 1
    group = name_groups.get_group(name)
    return int(group[group.STATE_ALPHA.isin(region)].feature_id.nunique())


matches['candidate_count'] = matches.apply(candidate_count, axis=1)


def itinerary_anchor(row):
    window_30 = reference[(reference.event_date - row.event_date).abs() <= pd.Timedelta(days=30)]
    same_companies = window_30[window_30.company_tokens.map(lambda tokens: bool(tokens & row.company_tokens))]
    if not same_companies.empty:
        return 'same companies within 30 days', same_companies
    window_60 = reference[(reference.event_date - row.event_date).abs() <= pd.Timedelta(days=60)]
    same_regiment = window_60[window_60.regiment_tokens.map(lambda tokens: bool(tokens & row.regiment_tokens))]
    if not same_regiment.empty:
        return 'same regiment within 60 days', same_regiment
    same_year = reference[(reference.year == row.year) & reference.regiment_tokens.map(lambda tokens: bool(tokens & row.regiment_tokens))]
    if not same_year.empty:
        return 'same regiment in the same year', same_year
    return 'no anchor', None


anchor_rows = []
for row in matches.itertuples():
    basis, shared = itinerary_anchor(row)
    if shared is None:
        anchor_rows.append((basis, np.nan, np.nan, np.nan, np.nan, 0, ''))
        continue
    anchor_latitude, anchor_longitude = shared.latitude.median(), shared.longitude.median()
    anchor_rows.append((basis, anchor_latitude, anchor_longitude, float(haversine_km(row.latitude, row.longitude, anchor_latitude, anchor_longitude)),
                        float(haversine_km(row.latitude, row.longitude, shared.latitude.values, shared.longitude.values).min()), len(shared),
                        '; '.join(str(value) for value in shared.row_id.head(8))))
matches[['anchor_basis', 'anchor_latitude', 'anchor_longitude', 'anchor_distance_km', 'nearest_anchor_engagement_km', 'anchor_engagement_count', 'anchor_row_ids']] = pd.DataFrame(anchor_rows, index=matches.index)

CLASSES_FOR_GENERIC = {generic: {'Stream', 'Arroyo'} for generic in ('creek', 'river', 'fork', 'wash', 'branch', 'run', 'arroyo')}
CLASSES_FOR_GENERIC.update({generic: {'Summit', 'Range', 'Ridge', 'Cliff', 'Pillar', 'Bench', 'Slope'} for generic in ('mountain', 'mountains', 'peak', 'butte', 'buttes', 'hill', 'hills', 'mesa', 'bluff', 'bluffs', 'range', 'ridge', 'sierra')})
CLASSES_FOR_GENERIC.update({'canyon': {'Valley', 'Gap'}, 'canon': {'Valley', 'Gap'}, 'pass': {'Gap'}, 'valley': {'Valley', 'Basin', 'Flat', 'Plain'}, 'spring': {'Spring', 'Well'},
                            'springs': {'Spring', 'Well'}, 'well': {'Well', 'Spring'}, 'lake': {'Lake', 'Swamp'}, 'swamp': {'Swamp', 'Area'}, 'hammock': {'Swamp', 'Island', 'Woods', 'Area'},
                            'cave': {'Cave'}, 'prairie': {'Flat', 'Plain', 'Area'}, 'inlet': {'Bay', 'Channel'}, 'island': {'Island'}, 'basin': {'Basin', 'Valley'}})
MODERN_CLASSES = {'Reservoir', 'Dam', 'Park', 'School', 'Church', 'Building', 'Post Office', 'Census', 'Civil', 'Airport', 'Hospital', 'Tower', 'Bridge', 'Tunnel',
                  'Oilfield', 'Mine', 'Canal', 'Levee', 'Cemetery', 'Forest', 'Reserve', 'Harbor'}
MODERN_NAME = re.compile(r'(?i)\b(?:estates|subdivision|mobile home|trailer|acres|heights|ranchettes|addition|manor|terrace)\b')
POST_WORDS = re.compile(r'(?i)\b(ft|fort|camp|cantonment|post|agency|station|depot|barracks)\b')


def feature_class_fits(row):
    if row.matched_feature_class == 'Military (post gazetteer)' or pd.isna(row.matched_feature_class):
        return True
    words = set(re.findall(r'[a-z]+', str(row.place_as_printed).lower().replace('cañon', 'canon')))
    feature_words = set(re.findall(r'[a-z]+', str(row.matched_feature_name).lower()))
    generics = [word for word in words if word in CLASSES_FOR_GENERIC]
    if not generics:
        return not (row.matched_feature_class in {'Populated Place', 'Locale'} and False)
    allowed = set().union(*[CLASSES_FOR_GENERIC[word] for word in generics])
    if row.matched_feature_class in allowed:
        return True
    if row.matched_feature_class in {'Military', 'Locale', 'Populated Place'} and POST_WORDS.search(str(row.place_as_printed)) and not (feature_words & set(generics)):
        return True
    return False


matches['feature_class_fits'] = matches.apply(feature_class_fits, axis=1)
matches['modern_feature'] = matches.matched_feature_class.isin(MODERN_CLASSES) | matches.matched_feature_name.fillna('').str.contains(MODERN_NAME)

matches['flag_anchor_over_150_km'] = matches.anchor_distance_km > 150
matches['flag_outside_printed_state'] = matches.printed_state_check == 'outside'
matches['flag_multiple_candidates_no_anchor'] = (matches.candidate_count > 1) & (matches.anchor_basis == 'no anchor')
matches['flag_feature_class'] = ~matches.feature_class_fits
matches['flag_modern_feature'] = matches.modern_feature
flag_columns = ['flag_anchor_over_150_km', 'flag_outside_printed_state', 'flag_multiple_candidates_no_anchor', 'flag_feature_class', 'flag_modern_feature']
matches['flagged'] = matches[flag_columns].any(axis=1)
matches['flag_reasons'] = matches[flag_columns].apply(lambda flags: '; '.join(name.removeprefix('flag_') for name, value in flags.items() if value), axis=1)

output_columns = ['row_id', 'year', 'month', 'day', 'place_as_printed', 'state_as_printed', 'troops_engaged', 'heitman_page', 'latitude', 'longitude', 'uncertainty_km',
                  'location_method', 'matched_feature_id', 'matched_feature_name', 'matched_feature_class', 'matched_feature_state', 'modern_state_of_point',
                  'period_territory_of_point', 'printed_state_check', 'candidate_count', 'anchor_basis', 'anchor_engagement_count', 'anchor_row_ids', 'anchor_latitude',
                  'anchor_longitude', 'anchor_distance_km', 'nearest_anchor_engagement_km'] + flag_columns + ['flagged', 'flag_reasons']
matches[output_columns].round({'anchor_latitude': 5, 'anchor_longitude': 5, 'anchor_distance_km': 1, 'nearest_anchor_engagement_km': 1}).to_csv(
    heitman_folder / 'heitman_place_name_audit_screen.csv', index=False)
print(len(matches), 'screened;', int(matches.flagged.sum()), 'flagged')
print(matches[flag_columns].sum().to_string())
print(matches.anchor_basis.value_counts().to_string())
print(matches.printed_state_check.value_counts().to_string())
print(matches.matched_feature_name.isna().sum(), 'rows without a matched feature name')
