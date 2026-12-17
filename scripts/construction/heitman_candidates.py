"""Candidate events for each Heitman Indian-engagement row: date overlap and state agreement only.
Place or unit agreement is tested later against the article text; this table is not a match list."""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

data_folder = Path(sys.argv[1])
work_folder = Path(sys.argv[2])

engagements = pd.read_csv(data_folder / 'heitman/heitman_engagements_1790_1902.csv')
geocoded = pd.read_csv(data_folder / 'heitman/heitman_geocoded.csv', low_memory=False, usecols=['row_id'])
resolution = pd.read_csv(data_folder / 'heitman/heitman_element_resolution.csv', usecols=['row_id', 'period_states', 'heitman_state_label'])
engagements = engagements[engagements.row_id.isin(geocoded.row_id)].merge(resolution, on='row_id', how='left')

MONTHS = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12}
month_pattern = re.compile(r'(jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\.?\s*(\d{1,2})?', re.I)


def heitman_interval(row):
    text = str(row.date_text)
    mentions = []
    for match in month_pattern.finditer(text):
        mentions.append((MONTHS[match.group(1).lower()[:4] if match.group(1).lower().startswith(('june', 'july')) else match.group(1).lower()[:3]], match.end()))
    numbers = [int(number) for number in re.findall(r'(?<!\d)(\d{1,2})(?!\d)', text)]
    year = int(row.year)
    if pd.isna(row.month):
        return None
    start_month = int(row.month)
    if pd.isna(row.day) or not numbers:
        start = pd.Timestamp(year, start_month, 1)
        return start, start + pd.offsets.MonthEnd(0), 'month'
    start = pd.Timestamp(year, start_month, int(row.day))
    end_month = mentions[-1][0] if mentions else start_month
    end_day = numbers[-1]
    end_year = year + 1 if end_month < start_month else year
    try:
        end = pd.Timestamp(end_year, end_month, end_day)
    except ValueError:
        end = start
    if end < start or (end - start).days > 120:
        end = start
    return start, end, 'day'


intervals = engagements.apply(heitman_interval, axis=1)
engagements['heitman_start'] = [interval[0] if interval else pd.NaT for interval in intervals]
engagements['heitman_end'] = [interval[1] if interval else pd.NaT for interval in intervals]
engagements['heitman_date_precision'] = [interval[2] if interval else 'none' for interval in intervals]

sparql = json.loads((data_folder / 'indian_wars/wikidata_battles_1790_1902.json').read_text())['results']['bindings']
records = []
for binding in sparql:
    value = {key: item['value'] for key, item in binding.items()}
    coordinate = re.match(r'Point\(([-\d.eE]+) ([-\d.eE]+)\)', value.get('coordinate', ''))
    records.append({
        'wikidata_item': value['item'].rsplit('/', 1)[-1],
        'event_url': value['article'],
        'event_title': value.get('itemLabel', ''),
        'event_date': value['eventDate'][:10].lstrip('+'),
        'date_precision': int(value['datePrecision']),
        'end_date': value.get('endTime', '')[:10].lstrip('+'),
        'end_precision': int(value['endPrecision']) if value.get('endPrecision') else pd.NA,
        'longitude': float(coordinate.group(1)) if coordinate else pd.NA,
        'latitude': float(coordinate.group(2)) if coordinate else pd.NA,
        'location_label': value.get('locationLabel', ''),
        'part_of_label': value.get('partOfLabel', ''),
        'country': value.get('country', '').rsplit('/', 1)[-1],
        'candidate_source': 'Wikidata battle, massacre, siege or raid item',
    })
candidates = pd.DataFrame(records)
candidates = (candidates.groupby(['wikidata_item', 'event_url', 'event_title', 'event_date', 'date_precision'], as_index=False)
              .agg(end_date=('end_date', 'first'), end_precision=('end_precision', 'first'), latitude=('latitude', 'first'),
                   longitude=('longitude', 'first'), location_label=('location_label', lambda values: '; '.join(sorted({v for v in values if v}))),
                   part_of_label=('part_of_label', lambda values: '; '.join(sorted({v for v in values if v}))),
                   country=('country', lambda values: '; '.join(sorted({v for v in values if v}))), candidate_source=('candidate_source', 'first')))

existing_events = pd.read_csv(data_folder / 'indian_wars/events.csv', low_memory=False)
existing_events = existing_events[existing_events.start_date.notna() & existing_events.event_url.notna()]
existing_events = existing_events[~existing_events.event_url.isin(candidates.event_url)]
existing_records = pd.DataFrame({
    'wikidata_item': '', 'event_url': existing_events.event_url, 'event_title': existing_events.event_title,
    'event_date': existing_events.start_date, 'date_precision': 11, 'end_date': '', 'end_precision': pd.NA,
    'latitude': existing_events.latitude, 'longitude': existing_events.longitude, 'location_label': existing_events.location_raw.fillna(''),
    'part_of_label': existing_events.part_of.fillna(''), 'country': '', 'candidate_source': 'data/indian_wars/events.csv infobox record'})
candidates = pd.concat([candidates, existing_records], ignore_index=True)

crawl_candidates_path = work_folder / 'crawl_candidates.csv'
if crawl_candidates_path.exists():
    crawl_candidates = pd.read_csv(crawl_candidates_path)
    crawl_candidates = crawl_candidates[~crawl_candidates.event_url.isin(candidates.event_url)]
    candidates = pd.concat([candidates, crawl_candidates], ignore_index=True)

candidates['start'] = pd.to_datetime(candidates.event_date, errors='coerce')
candidates['end'] = pd.to_datetime(candidates.end_date, errors='coerce')
candidates = candidates[candidates.start.notna()].copy()
month_precision = candidates.date_precision == 10
candidates.loc[month_precision, 'end'] = candidates.loc[month_precision, 'start'] + pd.offsets.MonthEnd(0)
candidates['end'] = candidates.end.where(candidates.end.notna() & (candidates.end >= candidates.start), candidates.start)
candidates = candidates[candidates.date_precision >= 10]
candidates['span_days'] = (candidates.end - candidates.start).dt.days

states = gpd.read_file(data_folder / 'boundaries/cb_2018_us_state_20m.shp')[['STUSPS', 'geometry']].to_crs(4326)
located = candidates.dropna(subset=['latitude', 'longitude'])
points = gpd.GeoDataFrame(located, geometry=gpd.points_from_xy(located.longitude.astype(float), located.latitude.astype(float)), crs=4326)
in_state = gpd.sjoin(points, states, how='left', predicate='within')
candidates['point_state'] = in_state.groupby(level=0).STUSPS.first().reindex(candidates.index)
candidates.to_csv(work_folder / 'candidate_events.csv', index=False)

pairs = []
for row in engagements.dropna(subset=['heitman_start']).itertuples():
    period_states = set(str(row.period_states).split('; ')) if isinstance(row.period_states, str) else set()
    tolerance = pd.Timedelta(days=1)
    overlap = candidates[(candidates.start <= row.heitman_end + tolerance) & (candidates.end >= row.heitman_start - tolerance)]
    for candidate in overlap.itertuples():
        if row.heitman_date_precision == 'day' and candidate.date_precision < 11:
            date_agreement = 'month only'
        elif row.heitman_date_precision == 'month' and candidate.date_precision >= 10:
            date_agreement = 'month only'
        else:
            date_agreement = 'day'
        state_agreement = 'point in period state' if candidate.point_state in period_states else (
            'point outside period states' if isinstance(candidate.point_state, str) else 'no point; test location text')
        if state_agreement == 'point outside period states':
            continue
        pairs.append({'row_id': row.row_id, 'heitman_date_text': row.date_text, 'heitman_year': row.year, 'heitman_place': row.place,
                      'heitman_troops': row.troops_engaged, 'period_states': row.period_states, 'heitman_start': row.heitman_start.date(),
                      'heitman_end': row.heitman_end.date(), 'event_title': candidate.event_title, 'event_url': candidate.event_url,
                      'wikidata_item': candidate.wikidata_item, 'event_start': candidate.start.date(), 'event_end': candidate.end.date(),
                      'event_span_days': candidate.span_days, 'date_agreement': date_agreement, 'state_agreement': state_agreement,
                      'point_state': candidate.point_state, 'latitude': candidate.latitude, 'longitude': candidate.longitude,
                      'location_label': candidate.location_label, 'part_of_label': candidate.part_of_label, 'candidate_source': candidate.candidate_source})
pairs = pd.DataFrame(pairs)
pairs.to_csv(work_folder / 'date_state_pairs.csv', index=False)
engagements.to_csv(work_folder / 'heitman_rows_with_intervals.csv', index=False)
print('candidates', len(candidates), 'pairs', len(pairs), 'rows with any pair', pairs.row_id.nunique() if len(pairs) else 0)
print(pairs.state_agreement.value_counts().to_string() if len(pairs) else '')
