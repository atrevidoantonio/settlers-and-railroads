"""Fetch wikitext, primary coordinates, Wikidata item and categories for a list of titles, 50 per request. Resumable.
Usage: python heitman_fetch_pages.py <titles_file> <work_folder> [seconds]"""
import json
import sys
import time
from pathlib import Path

work_folder = Path(sys.argv[2])
sys.path.insert(0, str(work_folder))
from wiki_client import wikipedia

titles = [line.strip() for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines() if line.strip()]
time_budget_seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 150
start_time = time.time()
pages_folder = work_folder / 'pages'
pages_folder.mkdir(exist_ok=True)
title_map_path = work_folder / 'title_map.json'
title_map = json.loads(title_map_path.read_text()) if title_map_path.exists() else {}
remaining = [title for title in dict.fromkeys(titles) if title not in title_map]
while remaining and time.time() - start_time < time_budget_seconds:
    batch, remaining = remaining[:50], remaining[50:]
    response = wikipedia(action='query', titles='|'.join(batch), prop='revisions|coordinates|pageprops', rvprop='content', rvslots='main',
                         coprimary='primary', coprop='type|dim|name', ppprop='wikibase_item', redirects=1)
    query = response.get('query', {})
    normalized = {item['from']: item['to'] for item in query.get('normalized', [])}
    redirects = {item['from']: item['to'] for item in query.get('redirects', [])}
    page_ids = {}
    for page in query.get('pages', {}).values():
        if 'missing' in page or 'revisions' not in page:
            continue
        page_ids[page['title']] = page['pageid']
        record = {'title': page['title'], 'page_id': page['pageid'], 'wikitext': page['revisions'][0]['slots']['main']['*'],
                  'coordinates': page.get('coordinates', []), 'wikibase_item': page.get('pageprops', {}).get('wikibase_item')}
        (pages_folder / f"{page['pageid']}.json").write_text(json.dumps(record))
    for title in batch:
        resolved = normalized.get(title, title)
        resolved = redirects.get(resolved, resolved)
        title_map[title] = {'resolved_title': resolved, 'page_id': page_ids.get(resolved)}
    title_map_path.write_text(json.dumps(title_map))
print('fetched', len(title_map), 'remaining', len(remaining))
