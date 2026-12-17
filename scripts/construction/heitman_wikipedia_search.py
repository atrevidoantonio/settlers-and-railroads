"""Per-row Wikipedia full-text search, Heitman place string plus year. Resumable; results saved per row.
Usage: python heitman_wikipedia_search.py <rows_csv> <work_folder> <shard_index> <shard_count> [seconds]"""
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

work_folder = Path(sys.argv[2])
sys.path.insert(0, str(work_folder))
from wiki_client import wikipedia

rows = pd.read_csv(sys.argv[1])
shard_index, shard_count = int(sys.argv[3]), int(sys.argv[4])
time_budget_seconds = float(sys.argv[5]) if len(sys.argv) > 5 else 150
start_time = time.time()
results_path = work_folder / f'search_results_shard{shard_index}.json'
results = json.loads(results_path.read_text()) if results_path.exists() else {}

STATE_WORDS = r'(Ariz|Tex|N\.? ?Mex|Kans|Fla|Mont|Dak|S Dak|N Dak|Oreg|Ind T|Wyo|Cal|Idaho|Nebr|Colo|Wash T|Nev|Utah|Ala|Ill|Ga|Mich|Ind|Ohio|N\.C|Minn|Mexico|Sonora)'


def search_text(place):
    text = re.sub(r'\([^)]*miles[^)]*\)', ' ', str(place))
    text = re.sub(r',\s*' + STATE_WORDS + r'\.?\s*$', ' ', text.strip())
    text = re.sub(r'\bFt\b\.?', 'Fort', text)
    text = re.sub(r'\b(near|on|at|the|of|and|in|between|from|to|vicinity|head|headwaters|mouth|about|miles?|north|south|east|west|northeast|northwest|southeast|southwest|of the)\b', ' ', text, flags=re.I)
    text = re.sub(r'\d+', ' ', text)
    text = re.sub(r'[^A-Za-z\' -]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


for row in rows.itertuples():
    if row.row_id % shard_count != shard_index or str(row.row_id) in results:
        continue
    if time.time() - start_time > time_budget_seconds:
        break
    core = search_text(row.place)
    if not core:
        results[str(row.row_id)] = {'query': '', 'titles': []}
        continue
    query = f'{core} {int(row.year)}'
    response = wikipedia(action='query', list='search', srsearch=query, srlimit=10, srprop='snippet')
    results[str(row.row_id)] = {'query': query, 'titles': [hit['title'] for hit in response['query']['search']]}
    results_path.write_text(json.dumps(results))
print('shard', shard_index, 'done', len(results))
