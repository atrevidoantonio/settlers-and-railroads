import re
import sys
import glob
import math
import unicodedata
import pandas as pd
from rapidfuzz import fuzz, process

project = sys.argv[1]
sample_size = int(sys.argv[2]) if len(sys.argv) > 2 else 0
gnis_folder = f"{project}/data/gnis"

heitman = pd.read_csv(f"{project}/data/heitman/heitman_engagements_1790_1902.csv")
engagements = heitman[heitman.opponent_class == "indian"].copy()
if sample_size:
    engagements = engagements.sample(sample_size, random_state=20261121)

features = pd.concat(
    pd.read_csv(path, sep="|", dtype=str, encoding="utf-8-sig",
                usecols=["FEATURE_ID", "FEATURE_NAME", "FEATURE_CLASS", "STATE_ALPHA", "COUNTY_NAME",
                         "PRIM_LAT_DEC", "PRIM_LONG_DEC", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC"])
    for path in glob.glob(f"{gnis_folder}/MainDomestic_20210825/*_Features_20210825.txt")
)
features.columns = ["feature_id", "feature_name", "feature_class", "state", "county",
                    "latitude", "longitude", "source_latitude", "source_longitude"]
for column in ["latitude", "longitude", "source_latitude", "source_longitude"]:
    features[column] = pd.to_numeric(features[column], errors="coerce")
features = features[features.latitude.fillna(0) != 0].drop_duplicates("feature_id")

variants = pd.concat(
    pd.read_csv(path, dtype=str) for path in glob.glob(f"{gnis_folder}/variant_names/*_names.csv")
)
variants = variants[variants.feature_name_official == "2"][["feature_id", "feature_name"]]
variants = variants.merge(features.drop(columns="feature_name"), on="feature_id")
names = pd.concat([features.assign(name_type="official"), variants.assign(name_type="variant")])

source_state_to_modern = {
    "Ariz": ["AZ", "NM", "CA", "NV"], "N Mex": ["NM", "AZ", "CO", "TX"], "N. Mex": ["NM", "AZ", "CO", "TX"],
    "Tex": ["TX", "OK", "NM"], "Kans": ["KS", "CO", "NE", "OK"], "Fla": ["FL", "GA", "AL"],
    "Mont": ["MT", "WY", "ID", "ND"], "Dak": ["ND", "SD", "MT", "WY", "NE"], "S Dak": ["SD", "NE"],
    "N Dak": ["ND", "MT"], "Oreg": ["OR", "ID", "WA", "NV", "CA"], "Ind T": ["OK", "TX", "KS"],
    "Wyo": ["WY", "MT", "NE", "SD", "ID"], "Cal": ["CA", "NV", "OR", "AZ"], "Nebr": ["NE", "SD", "WY", "KS", "CO"],
    "Idaho": ["ID", "OR", "MT", "WY", "WA", "NV"], "Colo": ["CO", "KS", "NE", "WY", "NM"],
    "Wash T": ["WA", "ID", "OR"], "Nev": ["NV", "CA", "UT"], "Utah": ["UT", "NV", "WY", "CO"],
    "Ala": ["AL", "GA", "MS", "FL"], "Ill": ["IL", "WI", "IA"], "Ga": ["GA", "AL", "FL"], "Ohio": ["OH", "IN"],
    "Mich": ["MI", "WI", "IN", "IL"], "Ind": ["IN", "OH", "IL"], "N.C": ["NC", "TN"], "Minn": ["MN", "ND", "SD"],
}

classes_by_generic = {
    "military": ["Military", "Locale", "Populated Place", "Park", "Civil", "Cemetery", "Building"],
    "stream": ["Stream"],
    "terrain": ["Range", "Ridge", "Summit", "Cliff", "Pillar", "Plain"],
    "spring": ["Spring", "Locale", "Populated Place"],
    "lake": ["Lake", "Reservoir"],
    "valley": ["Valley", "Basin", "Flat", "Plain"],
    "pass": ["Gap"],
    "swamp": ["Swamp", "Island", "Woods", "Flat"],
    "settlement": ["Locale", "Populated Place", "Crossing", "Building", "Military", "Civil"],
    "bare": ["Populated Place", "Locale", "Military", "Civil", "Valley", "Basin", "Area"],
    "lava": ["Lava", "Park"],
}
generic_patterns = [
    ("lava", r"\blava beds?$"),
    ("military", r"^(fort|camp|cantonment)\b"),
    ("stream", r"\b(creek|river|fork|branch|run|wash|bayou|arroyo|draw)$|^(rio|arroyo)\b"),
    ("terrain", r"\b(mountains?|range|hills?|buttes?|mesa|peaks?|knob|bluffs?)$|^(mount|sierra|cerro)\b"),
    ("spring", r"\b(springs?|ojo)\b"),
    ("lake", r"\b(lake|pond)\b"),
    ("valley", r"\b(valley|canyon|canon|basin|flat|prairie|plains?)$"),
    ("pass", r"\b(pass|gap)$"),
    ("swamp", r"\b(swamp|hammock|island)$"),
    ("settlement", r"\b(agency|station|ranch|crossing|town|village|ferry|landing|mission|mine|mines)$"),
]
site_generics = {"military", "spring", "lake", "pass", "settlement", "bare"}
generic_rank = {"lava": 3, "military": 0, "settlement": 1, "spring": 1, "pass": 1, "lake": 2, "bare": 2,
                "swamp": 3, "valley": 3, "terrain": 4, "stream": 5}
fort_suffixes = r"( historic district| state historical park| national historic site| military reservation| state park| state historic site| historic site| post cemetery| cemetery| museum| national monument)?$"

abbreviations = [
    (r"\bFts\.?\s", "Forts "), (r"\bFt\.?\s", "Fort "), (r"\bMts?\.?(?=\s|$)", "Mountains"), (r"\bMt\.?\s", "Mount "),
    (r"\bCr\.?(?=\s|$)", "Creek"), (r"\bR\.?$", "River"), (r"\bSprs?\.?$", "Springs"), (r"\bSta\.?$", "Station"),
    (r"\bSt\.?\s", "Saint "), (r"\bL\.?$", "Lake"),
]
lead_words = (r"^(near|on|at|in|of|the|head of|heads of|headwaters of|mouth of|forks of|fork of|vicinity of|"
              r"valley of|branch of|crossing of|junction of|ford of|between|north|south|east|west|upper|lower|"
              r"camp near|scout from|\d+ miles? (from|of|above|below|north of|south of|east of|west of))\s+")


def normalize(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    text = re.sub(r"\(historical\)", "", text, flags=re.I)
    text = re.sub(r"'s\b|'", "", text)
    text = re.sub(r"[^A-Za-z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def clean(fragment):
    fragment = fragment.strip()
    for pattern, replacement in abbreviations:
        fragment = re.sub(pattern, replacement, fragment)
    previous = None
    while previous != fragment:
        previous = fragment
        fragment = re.sub(lead_words, "", fragment.strip(), flags=re.I)
    return fragment.strip(" .;\"")


stream_context = r"^(near )?(the )?(head of|heads of|headwaters of|mouth of|forks of|fork of|junction of|ford of|crossing of|south branch of|north branch of)\b"


def candidate_names(place):
    place = re.sub(r"\(.*?\)", "", str(place))
    fragments = [part for part in place.split(",") if part.strip()]
    fragments = fragments[:-1] if len(fragments) > 1 else fragments
    candidates = []
    for fragment in fragments:
        on_stream = bool(re.search(stream_context, fragment.strip(), flags=re.I))
        fragment = clean(fragment)
        if on_stream and generic_of(normalize(fragment)) == "bare":
            fragment = fragment + " River"
        plural_fort = re.match(r"Forts (.+?) and (.+)", fragment)
        if plural_fort:
            candidates += ["Fort " + plural_fort.group(1), "Fort " + plural_fort.group(2)]
            continue
        for piece in re.split(r"\s(?:near|on the|on|at|between|and|or|of the)\s", " " + fragment + " ", flags=re.I):
            name = clean(piece)
            if len(normalize(name).split()) >= 1 and len(normalize(name)) > 3:
                candidates.append(name)
    return candidates


def generic_of(key):
    for generic, pattern in generic_patterns:
        if re.search(pattern, key):
            return generic
    return "bare"


def distance_km(lat1, lon1, lat2, lon2):
    radians = math.pi / 180
    a = (math.sin((lat2 - lat1) * radians / 2) ** 2 +
         math.cos(lat1 * radians) * math.cos(lat2 * radians) * math.sin((lon2 - lon1) * radians / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


names["name_key"] = names.feature_name.map(normalize)
names_by_state = {state: frame for state, frame in names.groupby("state")}
generic_only = {"camp", "fort", "fork", "creek", "river", "mountains", "springs", "station", "ranch", "agency"}

results = []
for row in engagements.itertuples():
    states = source_state_to_modern.get(row.state_or_territory, [])
    attempts = []
    for name in candidate_names(row.place):
        key = normalize(name)
        if key in generic_only:
            continue
        generic = generic_of(key)
        keys = {key}
        if generic == "military":
            stem = re.sub(r"^(fort|camp|cantonment) ", "", key)
            keys |= {"fort " + stem, "camp " + stem}
        if generic == "stream" and key.startswith("rio "):
            keys.add(key[4:] + " river")
        allowed = classes_by_generic[generic]
        for state_rank, state in enumerate(states):
            pool = names_by_state.get(state)
            if pool is None:
                continue
            pool = pool[pool.feature_class.isin(allowed)]
            hits = pool[pool.name_key.isin(keys)]
            proxy = False
            fuzzy = False
            if hits.empty and generic == "military":
                pattern = "^(" + "|".join(re.escape(k) for k in keys) + ")" + fort_suffixes
                hits = pool[pool.name_key.str.match(pattern)]
                proxy = not hits.empty
            if hits.empty and state_rank == 0:
                stripped = pool.name_key.str.replace(fort_suffixes, "", regex=True)
                choices = stripped.unique().tolist()
                fuzzy_keys = set()
                for k in keys:
                    for choice, score, _ in process.extract(k, choices, scorer=fuzz.ratio, limit=5):
                        same_generic_word = choice.split()[-1] == k.split()[-1] or generic in ("military", "bare")
                        same_first_word = generic != "military" or choice.split()[0] == k.split()[0]
                        distinctive_choice = re.sub(r"^(fort|camp|cantonment|rio|mount) ", "", choice)
                        distinctive_key = re.sub(r"^(fort|camp|cantonment|rio|mount) ", "", k)
                        same_prefix = distinctive_choice[:3] == distinctive_key[:3]
                        if score >= 88 and same_generic_word and same_first_word and same_prefix:
                            fuzzy_keys.add(choice)
                hits = pool[stripped.isin(fuzzy_keys)]
                fuzzy = not hits.empty
            if hits.empty:
                continue
            hits = hits.assign(class_order=hits.feature_class.map(allowed.index)).sort_values("class_order")
            hits = hits[hits.class_order == hits.class_order.min()].drop_duplicates("feature_id")
            spread = max((distance_km(a.latitude, a.longitude, b.latitude, b.longitude)
                          for a in hits.itertuples() for b in hits.itertuples()), default=0)
            best = hits.iloc[0]
            stream_length = (distance_km(best.latitude, best.longitude, best.source_latitude, best.source_longitude)
                             if generic == "stream" and pd.notna(best.source_latitude) and best.source_latitude != 0
                             else None)
            attempts.append(dict(
                query_name=name, generic=generic, matched_name=best.feature_name, name_type=best.name_type,
                feature_class=best.feature_class, gnis_feature_id=best.feature_id, gnis_state=best.state,
                gnis_county=best.county, latitude=best.latitude, longitude=best.longitude,
                same_name_features=len(hits), same_name_spread_km=round(spread, 1),
                stream_mouth_to_source_km=None if stream_length is None else round(stream_length, 1),
                fort_name_proxy=proxy, fuzzy_spelling_match=fuzzy, outside_listed_state=state_rank > 0))
            break
    usable = [a for a in attempts if a["same_name_spread_km"] <= 30]
    if usable:
        match = sorted(usable, key=lambda a: (a["outside_listed_state"], generic_rank[a["generic"]]))[0]
        if match["generic"] == "stream":
            match["precision"] = "stream_long" if (match["stream_mouth_to_source_km"] or 999) > 100 else "stream_short"
        elif match["generic"] in site_generics:
            match["precision"] = "site"
        else:
            match["precision"] = "area_feature"
    elif attempts:
        match = dict(precision="ambiguous", query_name=attempts[0]["query_name"],
                     same_name_features=attempts[0]["same_name_features"],
                     same_name_spread_km=attempts[0]["same_name_spread_km"])
    else:
        match = dict(precision="unmatched", query_name="; ".join(candidate_names(row.place)))
    match["distance_qualifier_in_source"] = bool(re.search(r"\d+\s*miles?", str(row.place)))
    if match["distance_qualifier_in_source"] and match["precision"] not in ("unmatched", "ambiguous"):
        match["precision"] = "offset_from_reference"
    results.append(dict(row_id=row.row_id, year=row.year, place=row.place,
                        state_or_territory=row.state_or_territory, **match))

output = pd.DataFrame(results)
suffix = f"_sample{sample_size}" if sample_size else ""
output.to_csv(f"{project}/data/heitman/heitman_geocoded{suffix}.csv", index=False)
print(output.precision.value_counts().to_string())

if not sample_size:
    import shutil, subprocess
    shutil.copy(f"{project}/data/heitman/heitman_geocoded.csv", f"{project}/data/heitman/heitman_geocoded_before_validation_columns.csv")
    for script in ["match_heitman_sheridan.py", "validate_heitman_geocode.py", "heitman_stream_segments.py", "heitman_second_pass.py"]:
        subprocess.run([sys.executable, f"{project}/scripts/{script}", project], check=True)
