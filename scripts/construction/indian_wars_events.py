"""Event-level records for colonial/U.S.-Indigenous armed violence from Wikipedia infoboxes.

pip install pandas requests beautifulsoup4 lxml
python indian_wars_events.py

Discovery: list pages + category crawl. Extraction: infobox only (date, place, sides,
strength, casualties by side) plus the lead paragraph. Figures are Wikipedia's, unverified.
"""
import hashlib
import re
import time
from pathlib import Path
from urllib.parse import unquote, urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

START_YEAR, END_YEAR = 1607, 1924
OUTPUT_DIRECTORY = Path('data/indian_wars')
CACHE_DIRECTORY = OUTPUT_DIRECTORY / 'html_cache'
CACHE_DIRECTORY.mkdir(parents=True, exist_ok=True)
BASE_URL = 'https://en.wikipedia.org'

LIST_PAGES = [
    'List_of_Indian_massacres_in_North_America',
    'List_of_American_Indian_Wars',
    'List_of_massacres_in_the_United_States',
]
SEED_CATEGORIES = [
    'Wars_between_the_United_States_and_Native_Americans',
    'Colonial_American_and_Indian_wars',
    'Massacres_of_Indigenous_North_Americans',
    'Massacres_of_Native_Americans',
    'Massacres_committed_by_Native_Americans',
    'California_genocide',
]
CATEGORY_DEPTH = 3
EXCLUDED_CATEGORY_PATTERN = re.compile(
    r'people|leaders|chiefs|works|films|books|songs|paintings|monuments|memorials|museums|forts?\b|'
    r'treaties|boarding|dawes|lynching|images|sites|historic|cemeteries|veterans|recipients|soldiers|'
    r'units|regiments|novels|depictions|in fiction|television|ships|organizations|reservations', re.I)

COLONIAL_ACTOR_PATTERN = re.compile(
    r'United States|\bU\.\s?S\.|\bUSA\b|\bUnion\b|Confedera|Kingdom|Great Britain|British|England|English|'
    r'France|French|Spain|Spanish|Mexic|Texa|Republic|Colon(?:y|ies|ists?|ial)|settlers?|militia|Rangers|'
    r'\bArmy\b|Dutch|Netherlands|Swed|Russia|Massachusetts|Virginia|Connecticut|Plymouth|Carolina|Georgia|'
    r'Pennsylvania|Maryland|New York|New Jersey|Province|Territor|volunteers|miners|ranchers|vigilantes|'
    r'(?<!Native )Americans?\b|Canad|Mormon|Nauvoo|Utah|Californi|Oregon|Washington|Cavalry|Infantry|'
    r'whites?\b|Euro-?American|civilians', re.I)
INDIGENOUS_ACTOR_PATTERN = re.compile(r'warriors|Indians?\b|tribes?\b|band\b|nation\b|Native|Indigenous|scouts', re.I)

NUMBER = r'(?:~|c\.\s*|ca\.\s*|about\s+|approx(?:imately|\.)?\s*|over\s+|at least\s+|up to\s+)?(\d[\d,]*)\+?(?:\s*(?:–|—|-|to)\s*(\d[\d,]*)\+?)?'
OUTCOME_PATTERNS = {
    'civilians_killed': re.compile(NUMBER + r'\s+(?:[A-Z][\w\-]*\s+){0,3}(?:civilians?|non-?combatants?|women and children|women, children)[^\d]{0,25}?(?:killed|dead|died|murdered)', re.I),
    'killed': re.compile(NUMBER + r'\s*(?:[A-Za-z\-]+\s+){0,3}?(?:killed|dead|deaths?|died|slain|murdered|executed)', re.I),
    'wounded': re.compile(NUMBER + r'\s*(?:[A-Za-z\-]+\s+){0,2}?(?:wounded|injured)', re.I),
    'captured': re.compile(NUMBER + r'\s*(?:[A-Za-z\-]+\s+){0,4}?(?:captured|taken prisoner|prisoners?|captives?|enslaved)', re.I),
}

SESSION = requests.Session()
SESSION.headers.update({'User-Agent': 'HistoricalEventResearch/0.2 (academic research)'})


def fetch_html(url):
    cache_path = CACHE_DIRECTORY / (hashlib.sha1(url.encode()).hexdigest() + '.html')
    if cache_path.exists():
        return cache_path.read_text(encoding='utf-8')
    for attempt in range(5):
        try:
            response = SESSION.get(url, timeout=40)
            if response.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            response.raise_for_status()
            cache_path.write_text(response.text, encoding='utf-8')
            time.sleep(0.3)
            return response.text
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError(f'Rate limited: {url}')


def clean_text(element_or_text):
    text = element_or_text if isinstance(element_or_text, str) else element_or_text.get_text(' ', strip=True)
    text = re.sub(r'\[\s*(?:\d+|[a-z]|note \d+|citation needed)\s*\]', '', text)
    text = re.sub(r'\s*:\s*\d+(?:–\d+)?(?=\s|$)', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def canonical_article_url(href):
    if not href or '/wiki/' not in href:
        return None
    title = unquote(href.split('/wiki/')[-1].split('#')[0])
    if not title or ':' in title or title.startswith('List_of'):
        return None
    return f'{BASE_URL}/wiki/{title}'


def sum_outcome(text, outcome):
    matches = OUTCOME_PATTERNS[outcome].findall(text or '')
    if not matches:
        return pd.NA, pd.NA
    minimum = sum(int(low.replace(',', '')) for low, high in matches)
    maximum = sum(int((high or low).replace(',', '')) for low, high in matches)
    return minimum, maximum


def parse_infobox(soup):
    infobox = soup.select_one('table.infobox')
    if infobox is None:
        return None
    fields, sections, current_section = {}, {}, None
    for row in infobox.find_all('tr'):
        header_cells = row.find_all('th', recursive=False)
        data_cells = row.find_all('td', recursive=False)
        if header_cells and data_cells:
            fields.setdefault(clean_text(header_cells[0]), data_cells[0])
            current_section = None
        elif header_cells and not data_cells:
            current_section = clean_text(header_cells[0])
            sections.setdefault(current_section, [])
        elif data_cells and current_section:
            sections[current_section].append(data_cells)
        elif data_cells and not fields and 'Part of' in clean_text(data_cells[0]):
            fields['Part of'] = data_cells[0]
        if data_cells and clean_text(data_cells[0]).startswith('Part of'):
            fields['Part of'] = data_cells[0]
    return infobox, fields, sections


def section_columns(sections, pattern):
    name = next((key for key in sections if re.search(pattern, key, re.I)), None)
    if name is None:
        return [], []
    rows = sections[name]
    columns = [clean_text(cell) for cell in rows[0]] if rows else []
    shared_notes = [clean_text(cells[0]) for cells in rows[1:] if len(cells) == 1]
    if rows and len(rows[0]) == 1 and len(rows) == 1:
        shared_notes, columns = [columns[0]], []
    for cells in rows[1:]:
        if len(cells) == len(columns) and len(cells) > 1:
            columns = [f'{existing} {clean_text(cell)}' for existing, cell in zip(columns, cells)]
    return columns, shared_notes


def first_date_and_year(date_text):
    match = re.search(r'([A-Z][a-z]+\s+\d{1,2},\s+\d{4}|\d{1,2}\s+[A-Z][a-z]+\s+\d{4}|[A-Z][a-z]+\s+\d{4})', date_text or '')
    start_date = pd.to_datetime(match.group(1), errors='coerce') if match else pd.NaT
    years = [int(year) for year in re.findall(r'(?<!\d)(1[5-9]\d{2})(?!\d)', date_text or '')]
    return start_date, (years[0] if years else pd.NA), (max(years) if years else pd.NA)


# Discovery ---------------------------------------------------------------
discovered = {}

for list_page in LIST_PAGES:
    list_url = f'{BASE_URL}/wiki/{list_page}'
    print('List:', list_page, flush=True)
    soup = BeautifulSoup(fetch_html(list_url), 'lxml')
    for table in soup.select('table.wikitable'):
        header_cells = [clean_text(th) for th in table.select('tr')[0].find_all(['th', 'td'])]
        name_position = next((i for i, h in enumerate(header_cells) if re.match(r'(name|conflict|event|battle)', h, re.I)), None)
        casualty_position = next((i for i, h in enumerate(header_cells) if re.search(r'casualt|deaths|killed', h, re.I)), None)
        for row in table.select('tr')[1:]:
            cells = row.find_all(['td', 'th'], recursive=False)
            offset = len(header_cells) - len(cells)
            name_cell = cells[name_position - offset] if name_position is not None and 0 <= name_position - offset < len(cells) else None
            if name_cell is None:
                continue
            article_url = next((canonical_article_url(a.get('href')) for a in name_cell.select('a[href]') if canonical_article_url(a.get('href'))), None)
            if article_url is None:
                continue
            record = discovered.setdefault(article_url, {'discovered_via': set(), 'list_name_raw': '', 'list_casualties_raw': ''})
            record['discovered_via'].add(list_page)
            row_years = re.findall(r'(?<!\d)(1[5-9]\d{2})(?!\d)', clean_text(row))
            record.setdefault('list_year', int(row_years[0]) if row_years else pd.NA)
            record['list_name_raw'] = record['list_name_raw'] or clean_text(name_cell)
            if casualty_position is not None and 0 <= casualty_position - offset < len(cells):
                record['list_casualties_raw'] = record['list_casualties_raw'] or clean_text(cells[casualty_position - offset])

visited_categories = set()
category_queue = [(category, 0) for category in SEED_CATEGORIES]
while category_queue:
    category, depth = category_queue.pop(0)
    if category in visited_categories:
        continue
    visited_categories.add(category)
    print(f'Category (depth {depth}):', category, flush=True)
    page_url = f'{BASE_URL}/wiki/Category:{category}'
    while page_url:
        try:
            soup = BeautifulSoup(fetch_html(page_url), 'lxml')
        except (requests.RequestException, RuntimeError) as error:
            print('  WARNING', error, flush=True)
            break
        for link in soup.select('#mw-pages li a[href]'):
            article_url = canonical_article_url(link.get('href'))
            if article_url:
                discovered.setdefault(article_url, {'discovered_via': set(), 'list_name_raw': '', 'list_casualties_raw': ''})['discovered_via'].add('Category:' + category)
        if depth < CATEGORY_DEPTH:
            for link in soup.select('#mw-subcategories a[href*="/wiki/Category:"]'):
                subcategory = unquote(link['href'].split('Category:')[-1])
                if not EXCLUDED_CATEGORY_PATTERN.search(subcategory.replace('_', ' ')):
                    category_queue.append((subcategory, depth + 1))
        next_link = soup.find('a', string='next page')
        page_url = urljoin(BASE_URL, next_link['href']) if next_link else None

print(f'Discovered {len(discovered)} candidate articles from {len(visited_categories)} categories.', flush=True)

# Extraction --------------------------------------------------------------
records, skipped = [], []
for index, (article_url, discovery) in enumerate(sorted(discovered.items()), 1):
    if index % 100 == 0:
        print(f'  {index}/{len(discovered)}', flush=True)
    try:
        soup = BeautifulSoup(fetch_html(article_url), 'lxml')
    except (requests.RequestException, RuntimeError) as error:
        skipped.append({'event_url': article_url, 'reason': f'fetch error: {error}'})
        continue
    parsed = parse_infobox(soup)
    title = clean_text(soup.select_one('#firstHeading'))
    lead_paragraph = next((clean_text(p) for p in soup.select('#mw-content-text .mw-parser-output p') if len(clean_text(p)) > 80 and not p.find_parent('table')), '')
    categories = [link.get_text() for link in soup.select('#mw-normal-catlinks li a')]
    category_text = '; '.join(categories)
    if parsed is None:
        title_years = re.findall(r'(?<!\d)(1[5-9]\d{2})(?!\d)', title + ' ' + lead_paragraph[:300])
        fallback_year = discovery.get('list_year', pd.NA)
        if pd.isna(fallback_year) and title_years:
            fallback_year = int(title_years[0])
        if re.search(r'massacre|battle|raid|fight|attack|skirmish|siege|ambush', title, re.I) and pd.notna(fallback_year) and START_YEAR <= fallback_year <= END_YEAR:
            killed_min, killed_max = sum_outcome(discovery['list_casualties_raw'], 'killed')
            if pd.isna(killed_min) and re.fullmatch(NUMBER, discovery['list_casualties_raw'] or ''):
                killed_min, killed_max = sum_outcome(discovery['list_casualties_raw'] + ' killed', 'killed')
            records.append({'event_title': title, 'record_type': 'engagement', 'start_year': fallback_year,
                            'extraction_source': 'no_infobox_list_or_lead', 'side_assignment': 'unassigned',
                            'unassigned_killed_min': killed_min, 'unassigned_killed_max': killed_max,
                            'list_casualties_raw': discovery['list_casualties_raw'],
                            'discovered_via': '; '.join(sorted(discovery['discovered_via'])),
                            'categories': category_text, 'lead_paragraph': lead_paragraph, 'event_url': article_url})
        else:
            skipped.append({'event_url': article_url, 'reason': 'no infobox'})
        continue
    infobox, fields, sections = parsed
    date_text = clean_text(fields['Date']) if 'Date' in fields else ''
    start_date, start_year, end_year = first_date_and_year(date_text)
    if pd.isna(start_year) or end_year < START_YEAR or start_year > END_YEAR:
        skipped.append({'event_url': article_url, 'reason': f'date out of range or missing: {date_text[:80]}'})
        continue

    belligerents, _ = section_columns(sections, r'^(belligerents|participants|combatants)')
    strengths, _ = section_columns(sections, r'^strength')
    casualties, shared_casualty_notes = section_columns(sections, r'^casualties')
    perpetrator_text = clean_text(next((cell for key, cell in fields.items() if re.match(r'perpetrators?$', key, re.I)), ''))
    deaths_text = clean_text(next((cell for key, cell in fields.items() if re.match(r'(deaths|fatalities|killed)$', key, re.I)), ''))
    victims_text = clean_text(next((cell for key, cell in fields.items() if re.match(r'(victims?|targets?)$', key, re.I)), ''))
    if not belligerents and not perpetrator_text and not deaths_text:
        skipped.append({'event_url': article_url, 'reason': 'infobox has no sides or deaths'})
        continue

    settler_side = indigenous_side = settler_strength = indigenous_strength = settler_casualties = indigenous_casualties = ''
    side_one = side_two = side_one_casualties = side_two_casualties = unassigned_casualties = ''
    if len(belligerents) >= 2:
        colonial_columns = [bool(COLONIAL_ACTOR_PATTERN.search(text)) for text in belligerents]
        column_casualties = casualties if len(casualties) == len(belligerents) else [''] * len(belligerents)
        for note in shared_casualty_notes:
            note_words = set(re.findall(r'[A-Za-z]{4,}', note.lower())) - {'killed', 'wounded', 'civilians', 'civilian', 'captured', 'women', 'children', 'total', 'dead'}
            overlaps = [len(note_words & set(re.findall(r'[A-Za-z]{4,}', text.lower()))) for text in belligerents]
            if max(overlaps) > 0 and overlaps.count(max(overlaps)) == 1:
                column_casualties[overlaps.index(max(overlaps))] += ' ' + note
            else:
                unassigned_casualties = f'{unassigned_casualties} {note}'.strip()
        if sum(colonial_columns) == 1:
            settler_index = colonial_columns.index(True)
            indigenous_index = next(i for i in range(len(belligerents)) if i != settler_index)
            side_assignment = 'belligerent_columns'
            settler_side, indigenous_side = belligerents[settler_index], belligerents[indigenous_index]
            settler_casualties, indigenous_casualties = column_casualties[settler_index].strip(), column_casualties[indigenous_index].strip()
            if len(strengths) == len(belligerents):
                settler_strength, indigenous_strength = strengths[settler_index], strengths[indigenous_index]
        else:
            side_assignment = 'ambiguous_both_or_neither_colonial'
            side_one, side_two = belligerents[0], belligerents[1]
            side_one_casualties, side_two_casualties = column_casualties[0].strip(), column_casualties[1].strip()
    elif perpetrator_text:
        colonial_perpetrator = bool(COLONIAL_ACTOR_PATTERN.search(perpetrator_text))
        mixed_perpetrator = colonial_perpetrator and bool(INDIGENOUS_ACTOR_PATTERN.search(perpetrator_text))
        side_assignment = 'perpetrator_mixed' if mixed_perpetrator else 'perpetrator_field'
        if colonial_perpetrator:
            settler_side, indigenous_side, indigenous_casualties = perpetrator_text, victims_text, deaths_text
        else:
            settler_side, indigenous_side, settler_casualties = victims_text, perpetrator_text, deaths_text
    else:
        side_assignment = 'unassigned'
        unassigned_casualties = deaths_text

    indigenous_victim_category = bool(re.search(r'Massacres of (Native Americans|Indigenous)|committed by the United States|genocide', category_text, re.I))
    settler_victim_category = bool(re.search(r'committed by Native Americans', category_text, re.I))
    coordinates = infobox.select_one('span.geo') or soup.select_one('#coordinates span.geo')
    latitude, longitude = (float(value) for value in coordinates.get_text().split(';')) if coordinates else (pd.NA, pd.NA)
    record = {
        'event_title': title,
        'record_type': 'war_or_campaign' if re.search(r'\bWars?\b|Campaign|Rebellion|Uprising|Expedition|Conflict', title) else 'engagement',
        'start_date': start_date.date() if pd.notna(start_date) else pd.NA,
        'start_year': start_year,
        'end_year': end_year,
        'date_raw': date_text,
        'location_raw': re.split(r'\s\d{1,3}°', clean_text(fields['Location']))[0] if 'Location' in fields else '',
        'latitude': latitude,
        'longitude': longitude,
        'part_of': clean_text(fields['Part of']).removeprefix('Part of').strip() if 'Part of' in fields else '',
        'result_raw': clean_text(fields['Result']) if 'Result' in fields else '',
        'extraction_source': 'infobox',
        'side_assignment': side_assignment,
        'settler_side_raw': settler_side,
        'indigenous_side_raw': indigenous_side,
        'settler_strength_raw': settler_strength,
        'indigenous_strength_raw': indigenous_strength,
        'settler_casualties_raw': settler_casualties,
        'indigenous_casualties_raw': indigenous_casualties,
        'side_one_raw': side_one,
        'side_two_raw': side_two,
        'side_one_casualties_raw': side_one_casualties,
        'side_two_casualties_raw': side_two_casualties,
        'unassigned_casualties_raw': unassigned_casualties,
    }
    for side, text in (('settler', settler_casualties), ('indigenous', indigenous_casualties), ('side_one', side_one_casualties), ('side_two', side_two_casualties), ('unassigned', unassigned_casualties)):
        for outcome in ('killed', 'civilians_killed', 'wounded', 'captured'):
            record[f'{side}_{outcome}_min'], record[f'{side}_{outcome}_max'] = sum_outcome(text, outcome)
        if pd.isna(record[f'{side}_killed_min']) and re.fullmatch(NUMBER, text or ''):
            record[f'{side}_killed_min'], record[f'{side}_killed_max'] = sum_outcome(text + ' killed', 'killed')
    record['category_victim_direction'] = (
        'both' if indigenous_victim_category and settler_victim_category else
        'indigenous_victims' if indigenous_victim_category else
        'settler_victims' if settler_victim_category else '')
    record['list_casualties_raw'] = discovery['list_casualties_raw']
    record['discovered_via'] = '; '.join(sorted(discovery['discovered_via']))
    record['categories'] = category_text
    record['lead_paragraph'] = lead_paragraph
    record['event_url'] = article_url
    records.append(record)

events = pd.DataFrame(records).drop_duplicates('event_title').sort_values(['start_year', 'start_date', 'event_title'])
events.to_csv(OUTPUT_DIRECTORY / 'events.csv', index=False)
pd.DataFrame(skipped).to_csv(OUTPUT_DIRECTORY / 'skipped_pages.csv', index=False)
print(f'Wrote {len(events)} events ({(events.record_type == "engagement").sum()} engagements); skipped {len(skipped)} pages.')
