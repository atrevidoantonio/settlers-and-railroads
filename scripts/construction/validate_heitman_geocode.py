import csv, re, math, sys, pathlib
import pandas as pd

project = pathlib.Path(sys.argv[1])
heitman_folder = project / "data/heitman"
source_url = "https://archive.org/details/outlinedescripti00unitrich"
source_citation = "Quartermaster General's Office, Outline Description of U.S. Military Posts and Stations in the Year 1871 (Washington: GPO, 1872)"

def degrees(text):
    if not text or text == "not found":
        return None
    numbers = re.findall(r"(\d+)(½)?", text)
    parts = [int(n) + (0.5 if half else 0) for n, half in numbers]
    while len(parts) < 3:
        parts.append(0)
    return parts[0] + parts[1] / 60 + parts[2] / 3600

def distance_km(lat1, lon1, lat2, lon2):
    r = math.pi / 180
    a = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))

def post_key(text):
    text = re.sub(r"\(.*?\)|,.*$", "", text.upper())
    text = re.sub(r"^(POST OF |FORT |FOKT |PORT |CAMP |CANTONMENT )", "", text.strip())
    return re.sub(r"[^A-Z]", "", text.replace("MC", "MC"))

transcribed = list(csv.DictReader(open(heitman_folder / "outline_1871_location_transcribed.csv", encoding="utf-8")))
established_by_crop = {r["crop_index"]: r for r in csv.DictReader(open(heitman_folder / "outline_1871_established_transcribed.csv", encoding="utf-8"))}

entries = {}
for row in transcribed:
    latitude, longitude_west = degrees(row["latitude_printed"]), degrees(row["longitude_printed"])
    unusable = row["longitude_meridian_printed"] == "Washington" or "unusable" in row["transcription_note"].lower() or longitude_west is None
    key = post_key(row["post_heading_printed"])
    entries.setdefault(key, []).append({"row": row, "latitude": latitude, "longitude": None if unusable else -longitude_west,
                                        "supplement": "supplement" in row["post_heading_printed"]})

posts = []
for key, group in entries.items():
    main = next((g for g in group if not g["supplement"]), group[0])
    usable = [g for g in group if g["longitude"] is not None]
    conflict = ""
    if len(usable) > 1:
        spread = max(distance_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"]) for a in usable for b in usable)
        if spread > 25:
            conflict = f"printed values disagree by {spread:.0f} km"
    record = next((established_by_crop[g["row"]["crop_index"]] for g in group if g["row"]["crop_index"] in established_by_crop), {})
    established_text = record.get("established_text_printed", "")
    heading = main["row"]["post_heading_printed"]
    posts.append({
        "post_name": re.sub(r"\s*\(.*?\)|,.*$", "", heading).title().replace("Mc", "Mc"),
        "variant_names": "; ".join(sorted({g["row"]["post_heading_printed"] for g in group})),
        "latitude": round(main["latitude"], 5) if main["longitude"] is not None else "",
        "longitude": round(main["longitude"], 5) if main["longitude"] is not None else "",
        "coordinate_status": "unusable as printed" if main["longitude"] is None else (conflict or "usable"),
        "printed_qualifier": main["row"]["qualifier_printed"],
        "active_from": record.get("established_year") or "not found",
        "established_text_printed": established_text,
        "abandoned_year": record.get("abandoned_year", ""), "reoccupied_year": record.get("reoccupied_year", ""),
        "active_to": "not found (post listed as active in 1871)",
        "source_url": source_url,
        "source_citation": f"{source_citation}; crop index {main['row']['crop_index']}, transcribed from the page image",
        "post_key": key,
    })
sites = pd.read_csv(heitman_folder / "army_posts_sites.csv")
sites = sites[sites.latitude.notna() & ~sites.status.astype(str).str.startswith("check")]
site_by_name = {row.post_name: row for row in sites.itertuples()}
for post in posts:
    site = site_by_name.get(post["post_name"])
    if site is not None and post["coordinate_status"] == "usable":
        post["army_1871_latitude"], post["army_1871_longitude"] = post["latitude"], post["longitude"]
        post["latitude"], post["longitude"] = round(float(site.latitude), 6), round(float(site.longitude), 6)
        post["source_citation"] = post["source_citation"] + f"; site coordinates: {site.coordinate_source}, {site.status}"
posts_frame = pd.DataFrame(posts)
posts_frame.drop(columns="post_key").to_csv(heitman_folder / "army_posts.csv", index=False)
usable_posts = {p["post_key"]: p for p in posts if p["coordinate_status"] == "usable"}

geocoded = pd.read_csv(heitman_folder / "heitman_geocoded.csv", dtype={"row_id": str})
engagements = pd.read_csv(heitman_folder / "heitman_engagements_1790_1902.csv", dtype={"row_id": str})
geocoded = geocoded.merge(engagements[["row_id", "month", "day"]], on="row_id", how="left")

place_type_by_generic = {"military": "fort", "stream": "stream", "settlement": "town", "spring": "other", "lake": "other",
                         "pass": "other", "bare": "other", "terrain": "other", "valley": "other", "swamp": "other", "lava": "other"}
gnis = pd.read_pickle("/tmp/gnis_all.pkl")[["FEATURE_ID", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC"]].drop_duplicates("FEATURE_ID")
gnis["FEATURE_ID"] = gnis["FEATURE_ID"].astype(str)
geocoded["gnis_feature_id"] = geocoded["gnis_feature_id"].astype(str).str.replace(r"\.0$", "", regex=True)
geocoded = geocoded.merge(gnis, left_on="gnis_feature_id", right_on="FEATURE_ID", how="left")

place_types, methods, uncertainties, report_lat, report_lon = [], [], [], [], []
for row in geocoded.itertuples():
    place_types.append(place_type_by_generic.get(row.generic, "unmatched") if pd.notna(row.generic) else "unmatched")
    if pd.isna(row.latitude):
        methods.append("no geocode"); uncertainties.append(""); report_lat.append(""); report_lon.append(""); continue
    has_source = pd.notna(row.SOURCE_LAT_DEC) and float(row.SOURCE_LAT_DEC or 0) != 0
    if row.generic == "stream" and has_source:
        length = distance_km(row.latitude, row.longitude, float(row.SOURCE_LAT_DEC), float(row.SOURCE_LONG_DEC))
        methods.append("GNIS stream mouth-to-source line midpoint; NHD flowline not downloaded; not clipped to state")
        uncertainties.append(round(length / 2, 1))
        report_lat.append(round((row.latitude + float(row.SOURCE_LAT_DEC)) / 2, 5)); report_lon.append(round((row.longitude + float(row.SOURCE_LONG_DEC)) / 2, 5))
    elif row.generic == "stream":
        methods.append("GNIS stream mouth only; no source point; location not reported"); uncertainties.append("")
        report_lat.append(""); report_lon.append("")
    else:
        methods.append("GNIS primary point" + (" (fallback state, unsourced list)" if row.outside_listed_state is True or str(row.outside_listed_state) == "True" else ""))
        uncertainties.append(round(row.same_name_spread_km, 1) if pd.notna(row.same_name_spread_km) and row.same_name_spread_km > 0 else "")
        report_lat.append(row.latitude); report_lon.append(row.longitude)
geocoded["place_type"] = place_types
geocoded["geocode_method"] = methods
geocoded["uncertainty_km"] = uncertainties
geocoded["reported_latitude"] = report_lat
geocoded["reported_longitude"] = report_lon
geocoded["fallback_state_flag"] = geocoded["outside_listed_state"].astype(str).eq("True")

bounds = {"KANSAS": (37, 40, 94.5, 102.1), "NEBRASKA": (40, 43, 95.3, 104.1), "DAKOTA": (42.4, 49, 96.4, 104.1), "MONTANA": (44.3, 49, 104, 116.1),
          "WYOMING": (41, 45, 104, 111.1), "COLORADO": (37, 41, 102, 109.1), "TEXAS": (25.8, 36.5, 93.5, 106.7), "NEW MEXICO": (31.3, 37, 103, 109.1),
          "ARIZONA": (31.3, 37, 109, 114.9), "UTAH": (37, 42, 109, 114.1), "IDAHO": (42, 49, 111, 117.3), "NEVADA": (35, 42, 114, 120.1),
          "CALIFORNIA": (32.5, 42, 114.1, 124.5), "OREGON": (42, 46.3, 116.4, 124.6), "WASHINGTON": (45.5, 49, 116.9, 124.8),
          "INDIAN": (33.6, 37, 94.4, 103), "MINNESOTA": (43.5, 49.4, 89.5, 97.3), "FLORIDA": (24.5, 31, 80, 87.7), "GEORGIA": (30.3, 35, 80.8, 85.7),
          "ALABAMA": (30.2, 35, 84.9, 88.5), "OHIO": (38.4, 42, 80.5, 84.9), "INDIANA": (37.8, 41.8, 84.8, 88.1), "ILLINOIS": (37, 42.5, 87.5, 91.5),
          "MICHIGAN": (41.7, 48.3, 82.4, 90.5), "IOWA": (40.4, 43.5, 90.1, 96.7), "ARKANSAS": (33, 36.5, 89.6, 94.7), "WISCONSIN": (42.5, 47.1, 86.8, 92.9)}
heitman_state_to_bounds = {"Ariz": "ARIZONA", "Tex": "TEXAS", "N Mex": "NEW MEXICO", "N. Mex": "NEW MEXICO", "Mont": "MONTANA", "Kans": "KANSAS", "Dak": "DAKOTA",
                           "S Dak": "DAKOTA", "N Dak": "DAKOTA", "Wyo": "WYOMING", "Ind T": "INDIAN", "Idaho": "IDAHO", "Oreg": "OREGON", "Nebr": "NEBRASKA",
                           "Colo": "COLORADO", "Cal": "CALIFORNIA", "Fla": "FLORIDA", "Nev": "NEVADA", "Utah": "UTAH", "Wash T": "WASHINGTON", "Minn": "MINNESOTA",
                           "Ala": "ALABAMA", "Ga": "GEORGIA", "Ohio": "OHIO", "Ind": "INDIANA", "Ill": "ILLINOIS", "Mich": "MICHIGAN"}
def inside(latitude, longitude, state):
    south, north, east, west = bounds[state]
    return south - 0.3 <= latitude <= north + 0.3 and east - 0.3 <= -longitude <= west + 0.3

wikidata = pd.read_csv(heitman_folder / "wikidata_forts_us.csv")
wikidata = wikidata[~wikidata.coordinate_sources.fillna("").str.contains("Geographic Names|GeoNames")]
wikidata["post_key"] = wikidata.itemLabel.map(lambda label: post_key(str(label).split("(")[0]))
def year_of(value):
    found = re.match(r"(\d{4})", str(value))
    return int(found.group(1)) if found else None

spelling_variants = {"KEARNY": "KEARNEY"}

gazetteer = pd.read_csv(heitman_folder / "army_posts_gazetteer.csv").dropna(subset=["latitude"])
gazetteer["post_key"] = gazetteer.name.map(lambda label: post_key(re.sub(r"\s+(Barracks|Arsenal|Depot)$", "", str(label))))
def gazetteer_posts(candidate, states_on_date, year):
    hits = gazetteer[gazetteer.post_key.isin({candidate, spelling_variants.get(candidate, candidate)})]
    hits = hits[[any(inside(r.latitude, r.longitude, s) for s in states_on_date if s in bounds) for r in hits.itertuples()]]
    if hits.empty:
        return hits
    distance = [0 if r.established <= year <= r.abandoned else min(abs(year - r.established), abs(year - r.abandoned)) for r in hits.itertuples()]
    return hits.assign(year_distance=distance).sort_values("year_distance")

period_territories = {"DAKOTA": (("WYOMING", "MONTANA"), 1868)}
documented_extra = {
    "PHILKEARNY": {"post_name": "Fort Phil Kearny", "states": ("WYOMING", "DAKOTA"), "latitude": 44.532222, "longitude": -106.826389, "active_from": 1866, "active_to": 1868,
                   "source_citation": "Wikipedia, Fort Phil Kearny (construction began July 13, 1866; abandoned under the Treaty of Fort Laramie, 1868; 44 31 56 N 106 49 35 W)",
                   "source_url": "https://en.wikipedia.org/wiki/Fort_Phil_Kearny"},
    "CFSMITH": {"post_name": "Fort C. F. Smith", "states": ("MONTANA",), "latitude": 45.299722, "longitude": -107.916389, "active_from": 1866, "active_to": 1868,
                "source_citation": "Wikipedia, Fort C. F. Smith (Fort Smith, Montana) (established August 12, 1866; abandoned 1868; 45 17 59 N 107 54 59 W)",
                "source_url": "https://en.wikipedia.org/wiki/Fort_C._F._Smith_(Fort_Smith,_Montana)"},
}
spelling_variants.update({"CSSMITH": "CFSMITH", "CFSMITH": "CFSMITH"})

def find_post(candidate, state, year=None):
    states_on_date = {state}
    if state in period_territories and year is not None and year <= period_territories[state][1]:
        states_on_date |= set(period_territories[state][0])
    extra = documented_extra.get(spelling_variants.get(candidate, candidate))
    if extra and states_on_date & set(extra["states"]):
        return {"source": "supplement", "post_name": extra["post_name"], "latitude": extra["latitude"], "longitude": extra["longitude"],
                "active_from": extra["active_from"], "active_to": extra["active_to"], "abandoned_year": "", "reoccupied_year": "",
                "source_citation": extra["source_citation"] + ("; period territory per Wikipedia, Dakota Territory (included much of present Montana and Wyoming until 1868)" if state not in extra["states"] or len(states_on_date) > 1 else ""),
                "source_url": extra["source_url"], "variant_names": ""}
    army = usable_posts.get(candidate) or usable_posts.get(spelling_variants.get(candidate, ""))
    if army and state and state in army["variant_names"].upper():
        record = gazetteer_posts(candidate, states_on_date, year if year is not None else 1871)
        record = record[record.year_distance == 0] if len(record) else record
        if len(record):
            army = {**army, "active_to": int(record.iloc[0].abandoned), "source_citation": army["source_citation"] + f"; closing year is the last record year in the National Archives, RG 393 guide ({record.iloc[0].record_years})",
                    "source_url": army["source_url"] + " ; " + record.iloc[0].date_source}
            return {"source": "army+rg393", **army}
        return {"source": "army", **army}
    if not state:
        return None
    record = gazetteer_posts(candidate, states_on_date, year if year is not None else 1871)
    if len(record):
        hit = record.iloc[0]
        return {"source": "rg393", "post_name": hit["name"], "latitude": hit.latitude, "longitude": hit.longitude, "active_from": int(hit.established), "active_to": int(hit.abandoned),
                "abandoned_year": "", "reoccupied_year": "", "variant_names": "",
                "source_citation": f"National Archives, RG 393 guide, {hit['name']}, {hit.state}, record years {hit.record_years} (records coverage, not strictly operation); location: {hit.location_source} ({hit.location_accuracy})",
                "source_url": hit.date_source}
    hits = wikidata[(wikidata.post_key == candidate)]
    hits = hits[[inside(r.lat, r.lon, state) for r in hits.itertuples()]]
    if hits.empty:
        return None
    hit = hits.iloc[0]
    return {"source": "wikidata", "post_name": hit.itemLabel, "latitude": round(hit.lat, 5), "longitude": round(hit.lon, 5),
            "active_from": year_of(hit.founded) or "not found", "active_to": year_of(hit.closed), "abandoned_year": "", "reoccupied_year": "",
            "source_citation": f"Wikidata {hit['item'].rsplit('/', 1)[-1]} (coordinate reference: {hit.coordinate_sources if isinstance(hit.coordinate_sources, str) else 'none stated'}); founded {hit.founded if isinstance(hit.founded, str) else 'not stated'}, closed {hit.closed if isinstance(hit.closed, str) else 'not stated'}",
            "source_url": hit["item"] + (" ; " + hit.article if isinstance(hit.article, str) else ""), "variant_names": ""}

ground_truth = []
post_pattern = re.compile(r"\b(?:Ft|Fort|Camp|Cantonment)\.?\s+([A-Z][A-Za-z.']+(?:\s+[A-Z][A-Za-z.']+)?)")
for row in geocoded.itertuples():
    match = post_pattern.search(re.sub(r"\bC\.?\s?[SF]\.?\s?Smith", "CFSmith", str(row.place)))
    if not match:
        continue
    state = heitman_state_to_bounds.get(str(row.state_or_territory))
    name = match.group(1).split(",")[0]
    post = find_post(post_key("Fort " + name), state, int(row.year)) or (find_post(post_key("Fort " + name.split()[0]), state, int(row.year)) if " " in name else None)
    if not post:
        continue
    year = int(row.year)
    in_gap = bool(post["abandoned_year"]) and int(post["abandoned_year"]) <= year < int(post["reoccupied_year"] or 9999)
    upper = 1881 if post["source"] == "army" else post.get("active_to")
    if post["active_from"] == "not found":
        check = "needs source: founding date"
    elif post["source"] == "rg393" and not int(post["active_from"]) <= year <= int(post["active_to"]):
        check = f"needs source: engagement {year} falls outside the RG 393 record years ({post['active_from']} to {post['active_to']}); the records do not cover it, so founding and closure dates are needed"
    elif year < int(post["active_from"]):
        check = f"needs source: engagement {year} precedes this post's founding ({post['active_from']}); a different post with this name"
    elif upper and year > int(upper):
        check = f"needs source: engagement {year} after closure ({upper}); a different post with this name or a later reoccupation"
    elif in_gap:
        check = f"needs source: engagement {year} falls while the post was abandoned ({post['abandoned_year']} to {post['reoccupied_year']})"
    else:
        check = f"within RG 393 record years {post['active_from']} to {upper}" if post["source"] == "rg393" else f"active: established {post['active_from']}" + ("; listed active 1871; closure not found" if post["source"] == "army" else f"; last RG 393 record year {upper}" if post["source"] == "army+rg393" else f"; closed {upper}" if upper else "; closure not stated")
    ground_truth.append({"ground_truth_id": f"GT-POST-{row.row_id}", "heitman_row_id": row.row_id, "year": year, "place": row.place,
                         "ground_truth_basis": "Heitman place names a post in the same state; " + {"army": "1871 Outline Description", "army+rg393": "1871 Outline Description; closing year from the National Archives, RG 393 guide", "rg393": "the National Archives, RG 393 guide with the post gazetteer location"}.get(post["source"], "Wikidata, coordinate not sourced to GNIS or GeoNames"),
                         "post_source": post["source"], "post_name": post["post_name"], "ground_truth_latitude": post["latitude"], "ground_truth_longitude": post["longitude"],
                         "ground_truth_tolerance_note": "1871 figures are printed to the minute or degree; median disagreement with Wikidata 12.8 km" if post["source"].startswith("army") else "gazetteer point" if post["source"] == "rg393" else "Wikidata point",
                         "post_active_check": check, "source_citation": post["source_citation"], "source_url": post["source_url"]})

pairs = list(csv.DictReader(open(heitman_folder / "heitman_sheridan_pairs.csv", encoding="utf-8")))
miles_words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
bearing = {"north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315}
sheridan_ids = set()
for pair in pairs:
    if not pair["sheridan_reference_post"]:
        continue
    key = re.sub(r"[^A-Z]", "", re.sub(r"^(Fort|Camp)\s+", "", pair["sheridan_reference_post"]).upper())
    post = usable_posts.get(key)
    state_names = {"Kans": "KANSAS", "Tex": "TEXAS", "N Mex": "NEW MEXICO", "Mont": "MONTANA", "Ind T": "INDIAN", "Wyo": "WYOMING",
                   "Colo": "COLORADO", "Dak": "DAKOTA", "Nebr": "NEBRASKA", "Idaho": "IDAHO", "Ariz": "ARIZONA"}
    if not post or pair["heitman_row_id"] in sheridan_ids or state_names.get(pair["heitman_state"], "#") not in post["variant_names"].upper():
        continue
    sheridan_ids.add(pair["heitman_row_id"])
    miles = pair["sheridan_offset_miles"]
    miles = int(miles) if miles.isdigit() else miles_words.get(miles.lower(), 0) if miles else 0
    latitude, longitude = post["latitude"], post["longitude"]
    if miles and pair["sheridan_offset_direction"].lower() in bearing:
        angle = math.radians(bearing[pair["sheridan_offset_direction"].lower()])
        latitude += miles * 1.609 * math.cos(angle) / 111.0
        longitude += miles * 1.609 * math.sin(angle) / (111.0 * math.cos(math.radians(latitude)))
    tolerance = miles * 1.609 if miles and not pair["sheridan_offset_direction"] else 0
    ground_truth.append({"ground_truth_id": f"GT-SHER-{pair['heitman_row_id']}", "heitman_row_id": pair["heitman_row_id"], "year": pair["date"][:4],
                         "place": pair["heitman_place"], "ground_truth_basis": f"Sheridan Record entry {pair['sheridan_record_id']} ({pair['sheridan_relation']} {pair['sheridan_reference_post']}), matched by date, state and place words",
                         "post_name": post["post_name"], "ground_truth_latitude": round(latitude, 5), "ground_truth_longitude": round(longitude, 5),
                         "ground_truth_tolerance_note": (f"offset {miles} miles without direction; radius {tolerance:.0f} km" if tolerance else f"{pair['sheridan_relation']} post"),
                         "post_active_check": "post listed active 1871; Sheridan names it in the same entry",
                         "source_citation": f"Record of Engagements with Hostile Indians within the Military Division of the Missouri, from 1868 to 1882 (1882), p. {pair['sheridan_page']}; {post['source_citation']}",
                         "source_url": "https://archive.org/details/recordofengageme00unit; " + post["source_url"]})

supplement = {r["post_name"]: r for r in csv.DictReader(open(heitman_folder / "army_posts_supplement.csv", encoding="utf-8"))}
supplement_for = {"Fort Brooke": "Fort Brooke", "Fort Yuma": "Fort Yuma", "Fort Wayne": "Fort Wayne (Indiana)", "Fort King": "Fort King", "Fort Clinch": "Fort Clinch (4), on the Withlacoochee",
                  "Fort Atkinson": "Fort Atkinson (Kansas)", "Fort Union": "Fort Union (New Mexico)", "Fort Thorn": "Fort Thorn", "Fort Clark": "Fort Clark",
                  "Fort Fillmore": "Fort Fillmore", "Cantonment Burgwin": "Cantonment Burgwin", "Fort Mason": "Fort Mason", "Fort Whipple": "Fort Whipple",
                  "Camp Watson": "Camp Watson", "Fort Aubrey": "Fort Aubrey", "Fort Sumner": "Fort Sumner", "Fort Chadbourne": "Fort Chadbourne",
                  "Fort Harker": "Fort Harker", "Fort Lowell": "Camp Lowell (first site, Tucson)", "Camp Bowie": "Camp Bowie (Arizona)",
                  "Fort Mckavett": "Fort McKavett", "Fort Concho": "Fort Concho", "Fort Robinson": "Camp Robinson", "Fort Cummings": "Fort Cummings", "Fort Buford": "Fort Buford",
                  "Camp Grant": "Camp Grant (old site)", "Camp Cooke": "Camp Cooke", "Fort Kearney": "Fort Kearny (Platte)"}
override_posts = {"Camp Grant", "Camp Cooke", "Fort Whipple", "Fort Kearney"}
gnis_places = pd.read_pickle("/tmp/gnis_all.pkl")
gnis_places = gnis_places[gnis_places.FEATURE_CLASS == "Populated Place"]
def gnis_place(name, state):
    hit = gnis_places[(gnis_places.FEATURE_NAME == name) & (gnis_places.STATE_ALPHA == state)].iloc[0]
    return float(hit.PRIM_LAT_DEC), float(hit.PRIM_LONG_DEC)
for record in ground_truth:
    if record.get("post_name") not in supplement_for or not (str(record.get("post_active_check", "")).startswith("needs source") or record.get("post_name") in override_posts):
        continue
    entry = supplement[supplement_for[record["post_name"]]]
    latitude, longitude = record.get("ground_truth_latitude"), record.get("ground_truth_longitude")
    if entry["latitude"].startswith("gnis_place:"):
        _, name, state = entry["latitude"].split(":")
        latitude, longitude = gnis_place(name, state)
        if entry["longitude"] == "-2mi_west":
            longitude -= 2 * 1.609 / (111.0 * math.cos(math.radians(latitude)))
    elif entry["latitude"] == "army":
        army = usable_posts.get(post_key(entry["post_name"].split("(")[0]))
        if army:
            latitude, longitude = army["latitude"], army["longitude"]
    elif entry["latitude"] not in ("", "not found"):
        latitude, longitude = float(entry["latitude"]), float(entry["longitude"])
    unresolved = entry["latitude"] == "not found"
    offset = "60 miles" in str(record.get("place", ""))
    status = record.get("post_active_check", "")
    record.update({"post_name": entry["post_name"], "ground_truth_latitude": None if unresolved else latitude, "ground_truth_longitude": None if unresolved else longitude,
                   "post_source": "supplement", "post_active_check": ("needs source: " if unresolved else "offset reference: " if offset else "resolved: " if status.startswith("needs source") else status + "; coordinates corrected: ") + entry["resolution_note"],
                   "source_citation": entry["source_citation"] + "; coordinates: " + entry["coordinate_source"], "source_url": entry["source_url"]})
    record.setdefault("ground_truth_id", f"GT-POST-{record['heitman_row_id']}")
truth = pd.DataFrame(ground_truth)
valid = truth[truth.ground_truth_id.fillna("") != ""].drop_duplicates("ground_truth_id")
valid = valid.merge(geocoded[["row_id", "place_type", "latitude", "longitude", "reported_latitude", "reported_longitude", "fallback_state_flag", "precision"]],
                    left_on="heitman_row_id", right_on="row_id", how="left")
def error(r):
    lat = r.reported_latitude if r.reported_latitude not in ("", None) and pd.notna(r.reported_latitude) else None
    lon = r.reported_longitude if lat is not None else None
    if lat is None or pd.isna(r.ground_truth_latitude):
        return None
    return round(distance_km(float(lat), float(lon), r.ground_truth_latitude, r.ground_truth_longitude), 1)
valid["error_km"] = valid.apply(error, axis=1)
valid["decade"] = (valid.year.astype(int) // 10 * 10).astype(str) + "s"
valid.drop(columns=["row_id"]).to_csv(heitman_folder / "heitman_ground_truth.csv", index=False)

statistics = []
for (label, frame) in [("all", valid)] + [(f"post_source={t}", g) for t, g in valid.groupby("post_source")] + [(f"place_type={t}", g) for t, g in valid.groupby("place_type")] + [(f"decade={d}", g) for d, g in valid.groupby("decade")]:
    errors = frame.error_km.dropna()
    statistics.append({"stratum": label, "ground_truth_rows": len(frame), "rows_with_geocode": len(errors),
                       "median_error_km": round(errors.median(), 1) if len(errors) else "", "p90_error_km": round(errors.quantile(0.9), 1) if len(errors) else "",
                       "share_within_25_km": round((errors <= 25).mean(), 3) if len(errors) else "",
                       "fallback_state_rows": int(frame.fallback_state_flag.sum())})
without_grant = valid[valid.post_name != "Camp Grant"]
errors = without_grant.error_km.dropna()
statistics.append({"stratum": "all, excluding Camp Grant (printed longitude 113 37 15 disputed)", "ground_truth_rows": len(without_grant), "rows_with_geocode": len(errors),
                   "median_error_km": round(errors.median(), 1), "p90_error_km": round(errors.quantile(0.9), 1),
                   "share_within_25_km": round((errors <= 25).mean(), 3), "fallback_state_rows": int(without_grant.fallback_state_flag.sum())})
pd.DataFrame(statistics).to_csv(heitman_folder / "heitman_geocode_validation.csv", index=False)

check_by_row = {g["heitman_row_id"]: g["post_active_check"] for g in ground_truth}
id_by_row = {g["heitman_row_id"]: g["ground_truth_id"] for g in ground_truth if g["ground_truth_id"]}
geocoded["post_active_check"] = geocoded.row_id.map(check_by_row).fillna(geocoded.place_type.map(lambda t: "not checked: no documented post match" if t == "fort" else ""))
geocoded["ground_truth_id"] = geocoded.row_id.map(id_by_row).fillna("")
geocoded = geocoded.drop(columns=["FEATURE_ID", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC", "month", "day"])
post_rows = valid[valid.ground_truth_id.str.startswith("GT-POST") & valid.ground_truth_latitude.notna()].set_index("heitman_row_id")
geocoded["gnis_latitude"] = geocoded.latitude
geocoded["gnis_longitude"] = geocoded.longitude
geocoded["post_reference_role"] = ""
offset_pattern = re.compile(r"(\d+)\s*miles?\s*(north|south|east|west|northeast|northwest|southeast|southwest)?\s*(?:of|from)", re.I)
def role_of(place):
    text = re.sub(r"\(.*?\)", "", str(place))
    text = re.sub(r",\s*[A-Z][A-Za-z. ]*$", "", text)
    if offset_pattern.search(text):
        return "offset"
    if re.search(r"scout from|expedition from|march from|en route from", text, re.I):
        return "origin"
    remainder = re.sub(r"\b(?:Ft|Fort|Camp|Cantonment)\.?\s+[A-Z][A-Za-z.']+(?:\s+[A-Z][A-Za-z.']+)*", "", text)
    remainder = re.sub(r"\b(near|at|vicinity of|attack on|in the vicinity of|on|the|of|and|post|reservation|stockade|garrison)\b", "", remainder, flags=re.I)
    return "post only" if not re.sub(r"[^A-Za-z]", "", remainder) else "reference"
for row_id, truth_row in post_rows.iterrows():
    index = geocoded.index[geocoded.row_id == row_id]
    if len(index) == 0:
        continue
    index = index[0]
    role = role_of(geocoded.at[index, "place"])
    geocoded.at[index, "post_reference_role"] = role
    post_point = (truth_row.ground_truth_latitude, truth_row.ground_truth_longitude)
    gnis_point = (geocoded.at[index, "latitude"], geocoded.at[index, "longitude"])
    matched = str(geocoded.at[index, "matched_name"]).lower()
    gnis_is_post = any(word in matched for word in str(truth_row.post_name).lower().replace("(", " ").split() if len(word) > 4 and word not in ("historical", "kansas", "nebraska", "indiana"))
    citation = f"{truth_row.post_name} ({str(truth_row.source_citation)[:140]})"
    if role == "post only" or (role == "reference" and (pd.isna(gnis_point[0]) or gnis_is_post)):
        geocoded.at[index, "reported_latitude"], geocoded.at[index, "reported_longitude"] = post_point
        geocoded.at[index, "geocode_method"] = "documented post location, chosen by engagement date: " + citation
        geocoded.at[index, "uncertainty_km"] = ""
    elif role == "reference":
        separation = distance_km(gnis_point[0], gnis_point[1], *post_point)
        if separation <= 80:
            geocoded.at[index, "geocode_method"] = str(geocoded.at[index, "geocode_method"]) + f"; named place confirmed within {separation:.0f} km of {truth_row.post_name}"
        else:
            geocoded.at[index, "reported_latitude"], geocoded.at[index, "reported_longitude"] = post_point
            geocoded.at[index, "geocode_method"] = f"documented post location; GNIS match for the named place lay {separation:.0f} km from the post and was rejected: " + citation
    elif role == "origin":
        if gnis_is_post or pd.isna(gnis_point[0]):
            geocoded.at[index, "geocode_method"] = f"no location: the only geocode is the point of departure ({truth_row.post_name}); the place reached is not geocoded"
            geocoded.at[index, "reported_latitude"], geocoded.at[index, "reported_longitude"] = None, None
        else:
            geocoded.at[index, "geocode_method"] = str(geocoded.at[index, "geocode_method"]) + f"; {truth_row.post_name} is the point of departure, not the location"
    elif role == "offset":
        found = offset_pattern.search(str(geocoded.at[index, "place"]))
        miles, direction = int(found.group(1)), (found.group(2) or "").lower()
        bearings = {"north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315}
        if direction:
            angle = math.radians(bearings[direction])
            latitude = post_point[0] + miles * 1.609 * math.cos(angle) / 111.0
            longitude = post_point[1] + miles * 1.609 * math.sin(angle) / (111.0 * math.cos(math.radians(post_point[0])))
            geocoded.at[index, "reported_latitude"], geocoded.at[index, "reported_longitude"] = round(latitude, 6), round(longitude, 6)
            geocoded.at[index, "uncertainty_km"] = round(miles * 1.609 * 0.2, 1)
            geocoded.at[index, "geocode_method"] = f"offset {miles} miles {direction} of {citation}; uncertainty 20 percent of the distance"
        else:
            separation = distance_km(gnis_point[0], gnis_point[1], *post_point) if pd.notna(gnis_point[0]) else None
            if separation is not None and not gnis_is_post and abs(separation - miles * 1.609) <= 0.5 * miles * 1.609:
                geocoded.at[index, "geocode_method"] = str(geocoded.at[index, "geocode_method"]) + f"; named place lies {separation:.0f} km from {truth_row.post_name}, consistent with the stated {miles} miles"
            else:
                geocoded.at[index, "reported_latitude"], geocoded.at[index, "reported_longitude"] = post_point
                geocoded.at[index, "uncertainty_km"] = round(miles * 1.609, 1)
                geocoded.at[index, "geocode_method"] = f"within {miles} miles of {citation}; direction not given, uncertainty radius {miles} miles"
geocoded.to_csv(heitman_folder / "heitman_geocoded.csv", index=False)
print(pd.DataFrame(statistics).to_string(index=False))
print("posts", len(posts), "usable", len(usable_posts), "excluded gt", (truth.ground_truth_id.fillna("") == "").sum())
