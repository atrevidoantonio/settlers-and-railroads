"""Join Heitman (1903) Indian-engagement rows to the Wikipedia list of Medal of Honor recipients for the Indian Wars.
A match needs the exact date, the state or territory, and Heitman's company and regiment (or the regiment when the list
gives no company). Output: data/heitman/heitman_medal_of_honor_matches.csv.
Usage: python heitman_medal_of_honor_join.py <project> <wikitext_file>"""
import re
import sys
from pathlib import Path

import pandas as pd

project = Path(sys.argv[1])
heitman_folder = project / 'data/heitman'
wikitext = Path(sys.argv[2]).read_text()
engagements = pd.read_csv(heitman_folder / 'heitman_engagements_1790_1902.csv')
locations = pd.read_csv(heitman_folder / 'heitman_engagement_locations.csv')
resolution = pd.read_csv(heitman_folder / 'heitman_element_resolution.csv').set_index('row_id')
MONTHS = {name: number for number, name in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
STATES = {'Arizona': 'AZ', 'New Mexico': 'NM', 'Texas': 'TX', 'Kansas': 'KS', 'Nebraska': 'NE', 'Colorado': 'CO', 'Montana': 'MT', 'Wyoming': 'WY',
          'Dakota': 'ND; SD', 'North Dakota': 'ND', 'South Dakota': 'SD', 'Idaho': 'ID', 'Oregon': 'OR', 'Washington': 'WA', 'California': 'CA',
          'Nevada': 'NV', 'Utah': 'UT', 'Indian Territory': 'OK', 'Oklahoma': 'OK', 'Minnesota': 'MN', 'Florida': 'FL'}
ORDINALS = {'1st': 1, '2d': 2, '2nd': 2, '3d': 3, '3rd': 3}


def clean(text):
    text = re.sub(r'\{\{(?:nowrap|center)\|', '', text)
    text = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', text)
    text = re.sub(r'\{\{Sortname\|([^|}]*)\|([^|}]*)[^}]*\}\}', r'\1 \2', text)
    text = re.sub(r'\{\{Sort\|[^|]*\|([^}]*)\}\}', r'\1', text)
    text = re.sub(r'<ref[^>]*>.*?</ref>|<ref[^>]*/>', '', text)
    return re.sub(r'[{}]', '', text).strip()


records = []
for block in wikitext.split('\n|-')[1:]:
    cells = [cell.strip() for cell in block.strip('\n').split('\n|') if cell.strip()]
    cells = [cell.lstrip('|') for cell in cells]
    if len(cells) < 7:
        continue
    date_match = re.search(r'dts\|(\d{4})\|([A-Z][a-z]{2})\w*\|(\d{1,2})', block)
    if not date_match:
        continue
    name, place, unit = clean(cells[1]), clean(cells[4]), clean(cells[6])
    notes = clean(cells[7]) if len(cells) > 7 else ''
    link = re.search(r'Sortname\|[^|}]*\|[^|}]*\|([^}]+)\}\}', cells[1])
    surname = re.search(r'Sortname\|([^|}]*)\|([^|}]*)', cells[1])
    article = link.group(1) if link else (f'{surname.group(1)} {surname.group(2)}' if surname else name)
    company = re.search(r'(?:Company|Troop)\s+([A-M])\b', unit)
    regiment = re.search(r'(\d{1,2})(?:st|d|nd|rd|th)\s+U\.?S\.?\s+(Cavalry|Infantry|Artillery)', unit)
    state = next((code for label, code in STATES.items() if label in place), '')
    records.append(dict(recipient=name, article_title=article, place_of_action=place, state_codes=state,
                        date=pd.Timestamp(int(date_match.group(1)), MONTHS[date_match.group(2)], int(date_match.group(3))),
                        unit=unit, company=company.group(1) if company else '', regiment_number=int(regiment.group(1)) if regiment else None,
                        arm={'Cavalry': 'cav', 'Infantry': 'inf', 'Artillery': 'art'}.get(regiment.group(2)) if regiment else None, notes=notes))
recipients = pd.DataFrame(records)
recipients.to_csv(heitman_folder / 'medal_of_honor_indian_wars_recipients.csv', index=False)

rows = engagements[engagements.row_id.isin(locations.row_id)].copy()
rows['start'] = pd.to_datetime(dict(year=rows.year, month=rows.month, day=rows.day), errors='coerce')
matches = []
for row in rows.dropna(subset=['start']).itertuples():
    numbers = [int(value) for value in re.findall(r'(?<!\d)(\d{1,2})(?!\d)', str(row.date_text))]
    end = row.start.replace(day=numbers[-1]) if numbers and numbers[-1] >= row.start.day and numbers[-1] <= 31 else row.start
    period_states = set(str(resolution.loc[row.row_id, 'period_states']).split('; ')) if row.row_id in resolution.index else set()
    same_day = recipients[(recipients.date >= row.start) & (recipients.date <= end)]
    troops = str(row.troops_engaged).lower()
    for recipient in same_day.itertuples():
        state_ok = not recipient.state_codes or bool(set(recipient.state_codes.split('; ')) & period_states)
        if not state_ok or pd.isna(recipient.regiment_number):
            continue
        regiment_text = rf'\b{int(recipient.regiment_number)}\s+{recipient.arm}\b'
        regiment_ok = re.search(regiment_text, troops) is not None
        company_ok = bool(recipient.company) and any(re.search(rf'\b{recipient.company.lower()}\b', clause[:clause.find(match.group(0))])
                                                     for clause in troops.split(';') for match in [re.search(regiment_text, clause)] if match)
        if regiment_ok:
            matches.append(dict(row_id=row.row_id, heitman_date_text=row.date_text, heitman_place=row.place, heitman_troops=row.troops_engaged,
                                recipient=recipient.recipient, article_title=recipient.article_title, date_of_action=recipient.date.date(),
                                place_of_action=recipient.place_of_action, unit=recipient.unit, agreement='company and regiment' if company_ok else 'regiment',
                                notes=recipient.notes))
matches = pd.DataFrame(matches, columns=['row_id', 'heitman_date_text', 'heitman_place', 'heitman_troops', 'recipient', 'article_title', 'date_of_action', 'place_of_action', 'unit', 'agreement', 'notes'])
matches = matches.merge(locations[['row_id', 'location_source', 'latitude']], on='row_id', how='left')
matches.to_csv(heitman_folder / 'heitman_medal_of_honor_matches.csv', index=False)
print('recipients parsed', len(recipients), 'with a regiment', int(recipients.regiment_number.notna().sum()))
print('matched rows', matches.row_id.nunique(), 'of which not located', matches[matches.location_source == 'not located'].row_id.nunique(),
      'company and regiment', matches[matches.agreement == 'company and regiment'].row_id.nunique())
