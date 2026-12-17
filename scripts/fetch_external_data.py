"""Download the external data files from Google Drive to the paths the scripts read, and check each against data_manifest_external.csv.

python scripts/fetch_external_data.py                 files the pipeline reads
python scripts/fetch_external_data.py --construction  also the inputs of scripts/construction/
"""
import argparse
import csv
import hashlib
import sys
from pathlib import Path

import gdown

root = Path(__file__).resolve().parents[1]


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for block in iter(lambda: file.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


parser = argparse.ArgumentParser()
parser.add_argument('--construction', action='store_true')
arguments = parser.parse_args()
wanted_uses = {'pipeline', 'construction'} if arguments.construction else {'pipeline'}

with open(root / 'data_manifest_external.csv', encoding='utf-8') as handle:
    manifest = [row for row in csv.DictReader(handle) if row['used_by'] in wanted_uses]

present, downloaded, problems = 0, 0, []
for row in manifest:
    destination = root / row['path']
    if destination.exists() and sha256_of(destination) == row['sha256']:
        present += 1
        continue
    if not row['drive_id']:
        problems.append(f"no Google Drive id: {row['path']}")
        continue
    destination.parent.mkdir(parents=True, exist_ok=True)
    gdown.download(id=row['drive_id'], output=str(destination), quiet=True)
    if not destination.exists() or sha256_of(destination) != row['sha256']:
        problems.append(f"download failed or checksum mismatch: {row['path']}")
        continue
    downloaded += 1

print(f'{len(manifest)} external files: {present} already present, {downloaded} downloaded, {len(problems)} problems')
for problem in problems:
    print(problem)
sys.exit(1 if problems else 0)
