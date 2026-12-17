import csv, shutil
from pathlib import Path

data = Path(__file__).resolve().parent.parent / 'data'
wiki_path = data / 'wikipedia' / 'wikipedia_engagements.csv'
excluded_path = data / 'wikipedia' / 'wikipedia_excluded.csv'
sheridan_path = data / 'sheridan' / 'sheridan_engagements.csv'
for path in (wiki_path, excluded_path, sheridan_path):
    shutil.copy(path, path.with_name(path.stem + '_before_outside_research_2026-12-07.csv'))

def read(path):
    with open(path, encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)

def write(path, fields, rows):
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

placed = {
    's-23b': ('39.1720', '-104.1230', '25.0', "Butterfield Overland Despatch / CCPA (2007) / Palmer Divide Research Project: Reed's Springs on Reed's Creek (trib. of East Bijou Creek) NW of Ramah / near Simla, Elbert County, CO; 25 km radius covers distance-table offset toward Cedar Point"),
    'w-rancheria-tulea-massacre': ('38.2978', '-122.2718', '15.0', 'E. J. Babe, Magistrate of Napa, to Lt. G. W. Harrison at Sonoma, Mar 17, 1847 (NARA RG 98, M210, Reel 2); Madley (2016) places in Napa Valley, Napa County; C. Hart Merriam locates Patwin Tuluka / Rancho Tulucay rancheria SE of Napa (38.2978, -122.2718)'),
    'w-kern-and-sutter-massacres': ('40.0360', '-122.1172', '20.0', "Wikipedia ('sixteen Mill Creek men petitioned US Army captain Edward Kern') & Madley (2016, p. 62: Mill Creek, Tehama County); USGS Los Molinos 7.5' quad lower Mill Creek point, radius covers valley/foothill villages"),
    'w-utter-party-massacre': ('43.1081', '-116.2995', '5.0', "Idaho State Historical Society Ref. Series #233 & HMDB marker 'Utter Wagon Train Disaster' (43° 6.486' N, 116° 17.97' W), near Castle Creek / Henderson Flat, Murphy, Owyhee County, ID"),
    'w-battle-of-pecos-river': ('34.2500', '-104.2250', '8.0', 'Official Records (Civil War Encyclopedia: ~12 mi from Fort Sumner on Pecos River) & Michno pp. 128-129 (~10 mi south of Bosque Redondo along Pecos River); De Baca County, NM'),
}

fields, sheridan = read(sheridan_path)
for row in sheridan:
    if row['sheridan_id'] in placed:
        row['latitude'], row['longitude'], row['uncertainty_km'], row['location_source'] = placed[row['sheridan_id']]
write(sheridan_path, fields, sheridan)

fields, wiki = read(wiki_path)
for row in wiki:
    if row['wikipedia_id'] in placed:
        row['latitude'], row['longitude'], row['uncertainty_km'], row['location_source'] = placed[row['wikipedia_id']]

def new_row(**values):
    row = {field: '' for field in fields}
    row.update(date_basis='start date in the article', match_status='not in Heitman or Sheridan')
    row.update(values)
    row['start_date'] = row['end_date'] = f"{row['year']}-{int(row['month']):02d}-{int(row['day']):02d}"
    return row

rescued = [
    new_row(wikipedia_id='w-canoe-fight', title='Canoe Fight (Creek War)', url='https://en.wikipedia.org/wiki/Canoe_Fight_(Creek_War)',
            year='1813', month='11', day='12', place_as_printed='Alabama River, Mississippi Territory',
            indigenous_side='Creek', other_side='United States', belligerents='United States / Creek', force='militia',
            indigenous_killed='10', other_wounded='1',
            latitude='31.4453', longitude='-87.6443', uncertainty_km='3.0',
            location_source="Clarke County Historical Society marker 'The Canoe Fight' (31.445267, -87.644307), Alabama River near mouth of Randon's Creek, Clarke/Monroe County, AL",
            lead='The Canoe Fight was a skirmish between Mississippi Territory militiamen led by Captain Samuel Dale and Red Stick warriors that took place on November 12, 1813 as part of the Creek War.'),
    new_row(wikipedia_id='w-battle-of-the-sink-hole', title='Battle of the Sink Hole', url='https://en.wikipedia.org/wiki/Battle_of_the_Sink_Hole', wikidata='Q4873014',
            year='1815', month='5', day='24', place_as_printed='Near present-day Old Monroe, Lincoln County, Missouri, US',
            indigenous_side='Sauk Meskwaki', other_side='United States Missouri Rangers', belligerents='Sauk Meskwaki / United States Missouri Rangers', force='militia',
            indigenous_killed='1', other_killed='8', other_wounded='5',
            latitude='38.9334', longitude='-90.6871', uncertainty_km='3.0',
            location_source="Wikipedia & Wikidata Q4873014 ('Battle of the Sink Hole', 38°56'0.18\"N 90°41'13.44\"W), near Old Monroe, Lincoln County, MO",
            lead='Black Hawk led Sauk and Meskwaki warriors against Missouri Rangers under Captain Peter Craig near the mouth of the Cuivre River.'),
    new_row(wikipedia_id='w-battle-of-pea-river', title='Battle of Pea River', url='https://en.wikipedia.org/wiki/Battle_of_Pea_River', wikidata='Q55605039',
            year='1837', month='3', day='27', place_as_printed='Near Louisville, Alabama; near Troy, Alabama',
            indigenous_side='Muscogee Creeks', other_side='United States', belligerents='Muscogee Creeks / United States', force='militia',
            indigenous_killed='50', other_killed='5',
            latitude='31.7884', longitude='-85.5527', uncertainty_km='10.0',
            location_source="Wikipedia ('Battle of Pea River', confluence of Pea River and Pea Creek near Hobdy's Bridge) & HMDB marker (31°47.304'N, 85°33.161'W), Pike/Barbour County, AL",
            lead='The Battle of Pea River was fought between the Alabama Militia and the Creek Indians during the Second Creek War, in the vicinity of the present-day Pike County, Alabama, roughly 17 miles east of Troy, Alabama in the United States.'),
    new_row(wikipedia_id='w-battle-of-williams-station', title='Battle of Williams Station', url='https://en.wikipedia.org/wiki/Battle_of_Williams_Station', wikidata='Q4872737',
            year='1860', month='5', day='29', place_as_printed='On the Overland Road, 10 mi NE of the subsequent Fort Churchill',
            indigenous_side='Paiute', other_side='United States', belligerents='United States / Paiute', force='volunteer',
            indigenous_killed='6', other_killed='2',
            latitude='39.4111', longitude='-119.1633', uncertainty_km='3.0',
            location_source="Wikipedia ('Battle of Williams Station', 39°24'40\"N 119°09'48\"W), Carson River / Lahontan Reservoir, Lyon County, NV",
            lead='The Battle of Williams Station was a minor skirmish during the Pyramid Lake War of 1860. The fight took place following the defeat of Major William Ormsby at the First Battle of Pyramid Lake as U.S. Volunteers entered the war.'),
    new_row(wikipedia_id='w-battle-of-big-mound', title='Battle of Big Mound', url='https://en.wikipedia.org/wiki/Battle_of_Big_Mound', wikidata='Q4870485',
            year='1863', month='7', day='24', place_as_printed='Dakota Territory, present-day Kidder County, North Dakota',
            indigenous_side='Santee Sioux Yankton, Yanktonai and Teton Sioux', other_side='United States of America', belligerents='United States of America / Santee Sioux Yankton, Yanktonai and Teton Sioux', force='volunteer',
            indigenous_killed='9 or more', other_killed='3', other_wounded='4',
            latitude='47.0240', longitude='-99.6290', uncertainty_km='5.0',
            location_source="NPS American Battlefield Protection Program (ND001) & Wikimedia/Wikidata Q4870485 (47°01'26.4\"N 99°37'44.4\"W), Kidder County, ND",
            lead='The Battle of Big Mound was a United States Army victory in July 1863 over the Santee Sioux Indians allied with some Yankton, Yanktonai and Teton Sioux in Dakota Territory.'),
    new_row(wikipedia_id='w-bascom-affair', title='Bascom affair', url='https://en.wikipedia.org/wiki/Bascom_affair', wikidata='Q2825742',
            year='1861', month='2', day='4', place_as_printed='Apache Pass, Arizona Territory',
            indigenous_side='Chiricahua Apache', other_side='United States', force='regular',
            match_status='merged with 427', matched_row_ids='427', lead=''),
]
existing = {row['wikipedia_id'] for row in wiki}
wiki += [row for row in rescued if row['wikipedia_id'] not in existing]
wiki.sort(key=lambda row: (int(row['year']), int(row['month'] or 13), int(row['day'] or 32)))
write(wiki_path, fields, wiki)

fields, excluded = read(excluded_path)
rescued_titles = {'Canoe Fight (Creek War)', 'Battle of the Sink Hole', 'Battle of Pea River', 'Battle of Williams Station', 'Battle of Big Mound', 'Bascom affair'}
write(excluded_path, fields, [row for row in excluded if row['title'] not in rescued_titles])
print('wikipedia rows', len(wiki), 'excluded rows', len(excluded) - sum(row['title'] in rescued_titles for row in excluded))
