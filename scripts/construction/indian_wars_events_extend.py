"""Extend data/indian_wars/events.csv with battle and conflict-site articles found through the MediaWiki API.

Resumable: each stage saves its state under the work folder and stops before the time budget runs out.
Usage: python indian_wars_events_extend.py <project_folder> <work_folder> <stage> [seconds]
Stages: discover, links, fetch, coordinates, build
"""
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

work_folder = Path(sys.argv[2])
sys.path.insert(0, str(work_folder))
from wiki_client import wikidata, wikipedia

project_folder = Path(sys.argv[1])
stage = sys.argv[3]
time_budget_seconds = float(sys.argv[4]) if len(sys.argv) > 4 else 150
start_time = time.time()
state_path = work_folder / 'extend_state.json'
state = json.loads(state_path.read_text()) if state_path.exists() else {}

SEED_CATEGORIES = [
    'Wars between the United States and Native Americans',
    'Battles in the United States by state or territory',
    'Battlefields of the wars between the United States and Native Americans',
    'Massacres of Native Americans',
    'Conflict sites on the National Register of Historic Places by state',
    'Conflict sites on the National Register of Historic Places',
] + [f'Battles involving the {nation}' for nation in [
    'Apache', 'Arapaho', 'Cherokee', 'Cheyenne', 'Comanche', 'Navajo', 'Ojibwe', 'Sioux', 'Haudenosaunee',
    'Mohawk', 'Abenaki', 'Yaqui', 'Métis', 'Republic of Texas']]
CATEGORY_DEPTH = 4
EXCLUDED_CATEGORY_PATTERN = re.compile(
    r'people|leaders|chiefs|works|films|books|songs|paintings|monuments|memorials|museums|treaties|boarding|dawes|'
    r'lynching|images|cemeteries|veterans|recipients|soldiers|units|regiments|formations|novels|depictions|fiction|'
    r'television|ships|organizations|wargames|prisoners|women in|Civil War|Revolutionary|Mexican|Spanish.American|'
    r'Korean|World War|Vietnam|Iraq|Afghanistan|Philippine|Boxer|Barbary|Quasi|forts\b|navigational', re.I)
LINK_SOURCE_PAGES = [
    'List of Indian massacres in North America', 'List of American Indian Wars', 'List of Medal of Honor recipients for the Indian Wars',
    'Timeline of the American Old West', 'List of conflicts in the United States',
    'List of battles fought in Colorado', 'List of battles fought in Illinois', 'List of battles fought in Indiana',
    'List of battles fought in Kansas', 'List of battles fought in Kentucky', 'List of battles fought in Missouri',
    'List of battles fought in Montana', 'List of battles fought in Nebraska', 'List of battles fought in New Mexico',
    'List of battles fought in North Dakota', 'List of battles fought in Ohio', 'List of battles fought in Oklahoma',
    'Apache Wars', 'Comanche campaign', 'Great Sioux War of 1876', 'Navajo Wars', 'Snake War', 'Texas–Indian wars', 'Ute Wars',
    'Yavapai Wars', 'Bald Hills War', 'Bannock War', 'Black Hawk War', "Coeur d'Alene War", 'Colorado War', 'Comanche Wars',
    'Creek War', 'Dakota War of 1862', 'Hualapai War', 'Jicarilla War', 'Mendocino War', 'Modoc War', 'Nez Perce War',
    'Northwest Indian War', 'Owens Valley Indian War', 'Paiute War', "Red Cloud's War", 'Red River War', 'Rogue River Wars',
    'Second Seminole War', 'Seminole Wars', 'Sheepeater Indian War', 'Sioux Wars', "Tecumseh's War", "Victorio's War",
    'Yakima War', 'Geronimo Campaign', 'Klamath River Wars', 'Northern Cheyenne Exodus', 'Powder River Expedition (1865)',
    'Cayuse War', 'Yuma War', 'Pine Ridge Campaign', 'Mescalero', 'First Seminole War', 'Puget Sound War', 'Tintic War',
    'Walker War', 'Black Hawk War (1865–1872)', 'Pit River Massacre', 'Bascom affair', 'Chiricahua', 'Long Walk of the Navajo',
    'Battle of Sugar Point', 'Crazy Snake Rebellion', 'Ute War (1879)', 'Meeker massacre', 'Hancock expedition', 'Sheridan\'s campaign',
    'Winter campaign of 1868–69', 'Powder River Battle (1876)', 'Fetterman Fight', 'Spirit Lake massacre', 'Bear River Massacre',
    'Grattan massacre', 'First Sioux War', 'Punitive Expedition of 1857', 'Kiowa', 'Comanche', 'Apache', 'Yavapai people',
]
EXCLUDED_TITLE_PATTERN = re.compile(r'^(List of|Index of|Timeline of|Outline of)|\b(people|tribe|nation|language|County|Township|\(film\)|\(novel\)|\(TV)', re.I)


def out_of_time():
    return time.time() - start_time > time_budget_seconds


def save():
    state_path.write_text(json.dumps(state))


def category_members(category, member_type, continuation):
    parameters = dict(action='query', list='categorymembers', cmtitle='Category:' + category, cmtype=member_type, cmlimit=500)
    if continuation:
        parameters['cmcontinue'] = continuation
    response = wikipedia(**parameters)
    return response['query']['categorymembers'], response.get('continue', {}).get('cmcontinue')


if stage == 'discover':
    state.setdefault('category_queue', [[category, 0] for category in SEED_CATEGORIES])
    state.setdefault('visited_categories', [])
    state.setdefault('discovered', {})
    visited = set(state['visited_categories'])
    while state['category_queue'] and not out_of_time():
        category, depth = state['category_queue'][0]
        if category not in visited:
            continuation = None
            while True:
                pages, continuation = category_members(category, 'page', continuation)
                for page in pages:
                    if page['ns'] == 0:
                        state['discovered'].setdefault(page['title'], []).append('Category:' + category)
                if not continuation:
                    break
            if depth < CATEGORY_DEPTH:
                continuation = None
                while True:
                    subcategories, continuation = category_members(category, 'subcat', continuation)
                    for subcategory in subcategories:
                        name = subcategory['title'].removeprefix('Category:')
                        if not EXCLUDED_CATEGORY_PATTERN.search(name) and name not in visited:
                            state['category_queue'].append([name, depth + 1])
                    if not continuation:
                        break
            visited.add(category)
            state['visited_categories'] = sorted(visited)
        state['category_queue'].pop(0)
        save()
    print('categories visited', len(visited), 'queue', len(state['category_queue']), 'pages', len(state['discovered']))

elif stage == 'links':
    state.setdefault('link_pages_done', [])
    for source_page in LINK_SOURCE_PAGES:
        if source_page in state['link_pages_done'] or out_of_time():
            continue
        continuation = None
        while True:
            parameters = dict(action='query', titles=source_page, prop='links', plnamespace=0, pllimit=500, redirects=1)
            if continuation:
                parameters['plcontinue'] = continuation
            response = wikipedia(**parameters)
            for page in response['query']['pages'].values():
                for link in page.get('links', []):
                    if not EXCLUDED_TITLE_PATTERN.search(link['title']):
                        state['discovered'].setdefault(link['title'], []).append('Links:' + source_page)
            continuation = response.get('continue', {}).get('plcontinue')
            if not continuation:
                break
        state['link_pages_done'].append(source_page)
        save()
    print('link pages done', len(state['link_pages_done']), 'of', len(LINK_SOURCE_PAGES), 'pages', len(state['discovered']))

elif stage == 'fetch':
    pages_folder = work_folder / 'pages'
    pages_folder.mkdir(exist_ok=True)
    state.setdefault('fetched_titles', [])
    fetched = set(state['fetched_titles'])
    remaining = [title for title in state['discovered'] if title not in fetched and not EXCLUDED_TITLE_PATTERN.search(title)]
    while remaining and not out_of_time():
        batch, remaining = remaining[:50], remaining[50:]
        response = wikipedia(action='query', titles='|'.join(batch), prop='revisions|coordinates|pageprops|categories', rvprop='content',
                             rvslots='main', coprimary='primary', coprop='type|name|dim|globe', ppprop='wikibase_item', cllimit='max',
                             clshow='!hidden', redirects=1)
        redirects = {item['from']: item['to'] for item in response['query'].get('redirects', [])}
        normalized = {item['from']: item['to'] for item in response['query'].get('normalized', [])}
        for page in response['query']['pages'].values():
            if 'missing' in page or 'revisions' not in page:
                continue
            record = {
                'title': page['title'],
                'page_id': page['pageid'],
                'wikitext': page['revisions'][0]['slots']['main']['*'],
                'coordinates': page.get('coordinates', []),
                'wikibase_item': page.get('pageprops', {}).get('wikibase_item'),
                'categories': [category['title'].removeprefix('Category:') for category in page.get('categories', [])],
            }
            (pages_folder / f"{page['pageid']}.json").write_text(json.dumps(record))
        for title in batch:
            target = redirects.get(normalized.get(title, title), normalized.get(title, title))
            state.setdefault('resolved_titles', {})[title] = target
            fetched.add(title)
        state['fetched_titles'] = sorted(fetched)
        save()
    print('fetched', len(fetched), 'remaining', len(remaining))
