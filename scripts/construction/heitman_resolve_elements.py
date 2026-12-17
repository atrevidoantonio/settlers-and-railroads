"""Resolve parsed Heitman place elements against GNIS, using every element of the entry."""
import math
import re
import tempfile
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from pyproj import Transformer

project = sys.argv[1]
heitman_folder = f"{project}/data/heitman"
to_projected = Transformer.from_crs(4326, 5070, always_xy=True)
to_geographic = Transformer.from_crs(5070, 4326, always_xy=True)

dakota_act = "Dakota Organic Act, Mar. 2, 1861, ch. 86, 12 Stat. 239"
colorado_act = "Colorado Organic Act, Feb. 28, 1861, ch. 59, 12 Stat. 172"
nevada_act = "Nevada Organic Act, Mar. 2, 1861, ch. 83, 12 Stat. 209"
arizona_act = "Arizona Organic Act, Feb. 24, 1863, ch. 56, 12 Stat. 664"
idaho_act = "Idaho Organic Act, Mar. 3, 1863, ch. 117, 12 Stat. 808"
montana_act = "Montana Organic Act, May 26, 1864, ch. 95, 13 Stat. 85"
wyoming_act = "Wyoming Organic Act, July 25, 1868, ch. 235, 15 Stat. 178"
period_territories = {
    "N Mex": [("1863-02-24", ["NM", "AZ"], f"New Mexico Territory included present Arizona until the {arizona_act}"), (None, ["NM"], "")],
    "Dak": [("1863-03-03", ["ND", "SD", "MT", "WY", "NE"], f"{dakota_act}; Dakota Territory included present Montana and Wyoming east of the divide until the {idaho_act}"),
            ("1864-05-26", ["ND", "SD"], idaho_act),
            ("1868-07-25", ["ND", "SD", "WY"], f"the {montana_act} attached most of present Wyoming to Dakota Territory until the {wyoming_act}"),
            (None, ["ND", "SD"], "")],
    "Idaho": [("1864-05-26", ["ID", "MT", "WY"], f"Idaho Territory included present Montana and Wyoming under the {idaho_act} until the {montana_act}"),
              ("1868-07-25", ["ID", "WY"], f"Idaho Territory kept western Wyoming until the {wyoming_act}"), (None, ["ID"], "")],
    "Wash T": [("1863-03-03", ["WA", "ID", "MT", "WY"], f"Washington Territory included present Idaho and western Montana and Wyoming until the {idaho_act}"), (None, ["WA"], "")],
    "Nebr": [("1854-05-30", ["NE", "CO", "WY", "MT", "ND", "SD"], "Heitman's label names the territory organized by the Kansas-Nebraska Act, May 30, 1854, ch. 59, 10 Stat. 277, which extended to the divide"),
             ("1861-03-02", ["NE", "CO", "WY", "MT", "ND", "SD"], f"Nebraska Territory extended to the divide until the {colorado_act} and the {dakota_act}"),
             ("1863-03-03", ["NE", "WY"], f"Nebraska Territory kept southeastern Wyoming until the {idaho_act}"), (None, ["NE"], "")],
    "Kans": [("1861-02-28", ["KS", "CO"], f"Kansas Territory included eastern Colorado until the {colorado_act}"), (None, ["KS"], "")],
    "Utah": [("1861-03-02", ["UT", "NV", "CO", "WY"], f"Utah Territory included present Nevada and western Colorado until the {nevada_act} and the {colorado_act}"),
             ("1868-07-25", ["UT", "WY"], f"Utah Territory kept southwestern Wyoming until the {wyoming_act}"), (None, ["UT"], "")],
}
single_state = {"Mont": "MT", "Wyo": "WY", "Ariz": "AZ", "Tex": "TX", "Ind T": "OK", "Colo": "CO", "Nev": "NV", "Oreg": "OR", "Cal": "CA",
                "Fla": "FL", "Minn": "MN", "Ala": "AL", "Ga": "GA", "Ohio": "OH", "Ind": "IN", "Ill": "IL", "Mich": "MI", "N.C": "NC",
                "S Dak": "SD", "N Dak": "ND", "Alaska": "AK"}
label_spellings = {"Ores": "Oreg", "Greg": "Oreg", "NMex": "N Mex", "X Mex": "N Mex", "N. Mex": "N Mex", "N.Mex": "N Mex", "Ind T": "Ind T",
                   "Ind Ter": "Ind T", "Ind. T": "Ind T", "Ind. Ter": "Ind T", "Ariz T": "Ariz", "111": "Ill", "WashT": "Wash T"}
outside_labels = {"Mexico", "Sonora"}


def territory_states(label, year, month):
    label = label_spellings.get(label, label)
    if label in single_state:
        return label, [single_state[label]], ""
    if label not in period_territories:
        return label, [], ""
    date = f"{int(year):04d}-{int(month) if month == month and month else 6:02d}-15"
    for end, states, citation in period_territories[label]:
        if end is None or date < end:
            return label, states, citation
    return label, [], ""


used_classes = {"Stream", "Military", "Locale", "Populated Place", "Civil", "Crossing", "Spring", "Range", "Summit", "Ridge", "Valley", "Basin", "Flat",
                "Plain", "Gap", "Lake", "Swamp", "Pillar", "Cliff", "Arch", "Woods", "Bend", "Area", "Park", "Arroyo", "Bay", "Falls", "Island", "Lava"}
gnis = pd.read_pickle(Path(tempfile.gettempdir()) / "gnis_all.pkl", )
gnis = gnis[gnis.FEATURE_CLASS.isin(used_classes)].drop(columns=["COUNTY_NAME"]).drop_duplicates(["FEATURE_ID", "FILE_STATE"])
for column in ["PRIM_LAT_DEC", "PRIM_LONG_DEC", "SOURCE_LAT_DEC", "SOURCE_LONG_DEC"]:
    gnis[column] = pd.to_numeric(gnis[column], errors="coerce").astype("float32")
gnis = gnis[gnis.PRIM_LAT_DEC.abs() > 1]
for column in ["FEATURE_CLASS", "STATE_ALPHA", "FILE_STATE"]:
    gnis[column] = gnis[column].astype("category")
variants = pd.read_pickle(Path(tempfile.gettempdir()) / "gnis_variants.pkl").rename(columns={"feature_id": "FEATURE_ID", "feature_name": "VARIANT_NAME"})
variants = variants[variants.FEATURE_ID.isin(gnis.FEATURE_ID)]


def canonical(text):
    text = str(text).lower()
    text = re.sub(r"\(historical\)", "", text)
    text = re.sub(r"'\s*s\b|'", "", text)
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    text = re.sub(r"\bca[nñ]on\b", "canyon", text)
    text = re.sub(r"\b(mountain|spring|hill|lake|butte|mesa|peak|ranche|ranch|station|creek|river|valley|well)s\b", r"\1", text)
    text = re.sub(r"\branche\b", "ranch", text)
    text = re.sub(r"\bmount\b", "mount", text)
    return re.sub(r"\s+", " ", text).strip()


x, y = to_projected.transform(gnis.PRIM_LONG_DEC.values, gnis.PRIM_LAT_DEC.values)
gnis["mouth_x"], gnis["mouth_y"] = x, y
has_source = gnis.SOURCE_LAT_DEC.abs() > 1
sx, sy = to_projected.transform(gnis.SOURCE_LONG_DEC.where(has_source, gnis.PRIM_LONG_DEC).values, gnis.SOURCE_LAT_DEC.where(has_source, gnis.PRIM_LAT_DEC).values)
gnis["source_x"], gnis["source_y"], gnis["has_source"] = sx, sy, has_source
official = pd.DataFrame({"name_key": gnis.FEATURE_NAME.map(canonical).values, "FEATURE_ID": gnis.FEATURE_ID.values})
variant_keys = pd.DataFrame({"name_key": variants.VARIANT_NAME.map(canonical).values, "FEATURE_ID": variants.FEATURE_ID.values})
name_index = official.drop_duplicates().set_index("name_key").sort_index()
variant_index = variant_keys.drop_duplicates().set_index("name_key").sort_index()
names = gnis.set_index("FEATURE_ID", drop=False)
del official, variant_keys, variants

stream_words = {"creek", "river", "fork", "branch", "run", "wash", "draw", "arroyo", "bayou", "gulch", "slough"}
classes_by_word = {"mountain": {"Range", "Summit", "Ridge"}, "spring": {"Spring", "Locale", "Populated Place"}, "canyon": {"Valley"}, "lake": {"Lake", "Swamp", "Flat"},
                   "valley": {"Valley", "Basin", "Flat", "Plain"}, "pass": {"Gap"}, "basin": {"Basin", "Valley"}, "meadow": {"Flat"}, "hill": {"Range", "Summit", "Ridge"},
                   "butte": {"Summit", "Pillar", "Range"}, "mesa": {"Summit", "Plain", "Range"}, "peak": {"Summit"}, "plateau": {"Plain", "Summit", "Range", "Area"},
                   "bluff": {"Cliff", "Summit", "Ridge"}, "rock": {"Pillar", "Summit", "Cliff", "Locale", "Arch"}, "station": {"Locale", "Populated Place", "Building"},
                   "ranch": {"Locale", "Populated Place"}, "agency": {"Civil", "Locale", "Populated Place"}, "crossing": {"Crossing", "Locale", "Populated Place"},
                   "ford": {"Crossing", "Locale"}, "timber": {"Woods", "Locale", "Flat"}, "bend": {"Bend", "Locale", "Flat"}, "hole": {"Basin", "Valley", "Flat"},
                   "swamp": {"Swamp"}, "flat": {"Flat"}, "range": {"Range"}, "sierra": {"Range", "Ridge", "Summit"}, "mill": {"Locale", "Populated Place"}}
site_classes = {"Locale", "Populated Place", "Military", "Civil", "Crossing", "Spring", "Building"}
area_classes = {"Range", "Valley", "Basin", "Flat", "Plain", "Ridge", "Summit", "Area", "Woods", "Lake", "Swamp"}


def generic_word(name):
    words = canonical(name).split()
    if not words:
        return ""
    if words[0] in ("fort", "camp", "cantonment"):
        return words[0]
    if words[-1] in stream_words or words[-1] in classes_by_word:
        return words[-1]
    if words[0] in ("sierra", "rio", "arroyo", "canyon", "ojo", "laguna", "mount"):
        return words[0]
    return words[-1]


def name_keys(name):
    key = canonical(name)
    keys = {key}
    if key.startswith("fort ") or key.startswith("camp "):
        stem = key.split(" ", 1)[1]
        keys |= {f"fort {stem}", f"camp {stem}"}
    if key.startswith("rio "):
        keys |= {key[4:] + " river", key}
    if key.endswith(" river") and len(key.split()) == 2:
        keys.add("rio " + key[:-6])
    if key.startswith("old "):
        keys |= {k[4:] for k in list(keys)}
    if key.startswith("canyon ") and len(key.split()) >= 2 and key.split()[-1] not in stream_words:
        keys.add(key[7:] + " canyon")
    if key.endswith(" agency"):
        stem = key.rsplit(" ", 1)[0]
        keys |= {f"{stem} indian agency", f"{stem} agency"}
    return keys


def ids_for(keys, index=None):
    index = name_index if index is None else index
    present = [k for k in keys if k in index.index]
    if not present:
        return []
    feature_ids = index.loc[present, "FEATURE_ID"]
    return [feature_ids] if isinstance(feature_ids, str) else feature_ids.unique().tolist()


def in_states(feature_ids, states):
    hits = names.loc[names.index.isin(feature_ids)]
    return hits[hits.FILE_STATE.isin(states) | hits.STATE_ALPHA.isin(states)]


state_codes = {"Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Florida": "FL", "Georgia": "GA",
               "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Louisiana": "LA", "Michigan": "MI", "Minnesota": "MN",
               "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV", "New Mexico": "NM", "North Carolina": "NC",
               "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
               "Washington": "WA", "Wisconsin": "WI", "Wyoming": "WY"}
posts = pd.read_csv(f"{heitman_folder}/army_posts_gazetteer.csv")
posts = posts[posts.latitude.notna()].copy()
posts["state_code"] = posts.state.map(state_codes)
posts["name_key"] = posts.name.map(canonical)
posts["established_year"] = pd.to_numeric(posts.established, errors="coerce")
posts["abandoned_year"] = pd.to_numeric(posts.abandoned, errors="coerce")
post_x, post_y = to_projected.transform(posts.longitude.values, posts.latitude.values)
posts["mouth_x"], posts["mouth_y"] = post_x, post_y
current_year = {"value": None}


def post_lookup(name, states):
    keys = name_keys(name)
    hits = posts[posts.name_key.isin(keys) & posts.state_code.isin(states)]
    year = current_year["value"]
    if year is not None and len(hits):
        active = hits[(hits.established_year.fillna(0) <= year) & (hits.abandoned_year.fillna(9999) >= year)]
        hits = active if len(active) else hits.iloc[0:0]
    if hits.empty:
        return None
    frame = pd.DataFrame({"FEATURE_ID": "post gazetteer: " + hits.name.values, "FEATURE_NAME": hits.name.values, "FEATURE_CLASS": "Military",
                          "STATE_ALPHA": hits.state_code.values, "mouth_x": hits.mouth_x.values, "mouth_y": hits.mouth_y.values,
                          "source_x": hits.mouth_x.values, "source_y": hits.mouth_y.values, "has_source": False, "generic_dropped": False,
                          "location_source": (hits.location_source.fillna("") + "; active " + hits.established.astype(str) + " to " + hits.abandoned.astype(str)).values})
    return frame.set_index("FEATURE_ID", drop=False)


def lookup(name, states):
    if generic_word(name) in ("fort", "camp", "cantonment"):
        documented = post_lookup(name, states)
        if documented is not None:
            return documented
    keys = name_keys(name)
    hits = in_states(ids_for(keys), states)
    match_type = "official"
    generic_only = re.match(r"^(?:(?:north|south|east|west|middle|main|upper|lower) )?(?:fork|branch|creek|river|canyon|spring|lake|valley|mountain|station|ranch)$", canonical(name))
    if generic_only:
        return names.iloc[0:0].assign(generic_dropped=False, match_type="")
    if hits.empty:
        hits = in_states(ids_for(keys, variant_index), states)
        match_type = "variant"
    bare = generic_word(name) not in stream_words | set(classes_by_word) | {"rio", "sierra", "canyon", "laguna", "ojo", "mount", "fort", "camp"}
    if bare:
        stream_reading = in_states(ids_for({canonical(name) + " river", canonical(name) + " creek"}), states)
        stream_reading = stream_reading[stream_reading.FEATURE_CLASS.eq("Stream")]
        if len(stream_reading) and len(hits):
            both = pd.concat([hits[hits.FEATURE_CLASS.isin(site_classes | {"Valley", "Summit", "Range", "Spring"})], stream_reading])
            return both.assign(generic_dropped=False, match_type="bare name: both a place and a stream").drop_duplicates("FEATURE_ID")
        if hits.empty and len(stream_reading):
            hits, match_type = stream_reading, "bare name read as a stream name"
    stripped = False
    if hits.empty and canonical(name).endswith(" station"):
        hits = in_states(ids_for({canonical(name).rsplit(" ", 1)[0]}), states)
        stripped = True
    hits = hits.assign(generic_dropped=stripped, match_type=match_type)
    if re.search(r"lava beds?$", canonical(name)):
        return hits[hits.FEATURE_CLASS.isin({"Lava", "Park", "Area"})].drop_duplicates("FEATURE_ID")
    word = generic_word(name)
    if word in stream_words or word == "rio" or word == "arroyo":
        hits = hits[hits.FEATURE_CLASS.isin({"Stream", "Valley", "Arroyo"})]
        hits = hits[hits.FEATURE_CLASS.eq("Stream")] if hits.FEATURE_CLASS.eq("Stream").any() else hits
    elif word in ("fort", "camp"):
        hits = hits[hits.FEATURE_CLASS.isin({"Military", "Locale", "Populated Place", "Civil", "Park"})]
        if hits.FEATURE_CLASS.eq("Military").any():
            hits = hits[hits.FEATURE_CLASS.eq("Military")]
    elif word in classes_by_word:
        hits = hits[hits.FEATURE_CLASS.isin(classes_by_word[word])]
    else:
        hits = hits[hits.FEATURE_CLASS.isin(site_classes | {"Valley", "Summit", "Range", "Spring"})]
    return hits.drop_duplicates("FEATURE_ID")


def is_stream(frame):
    return len(frame) > 0 and frame.FEATURE_CLASS.eq("Stream").all()


def segment_distance(px, py, row):
    ax, ay, bx, by = row.mouth_x, row.mouth_y, row.source_x, row.source_y
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0 if length == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / length))
    nx, ny = ax + t * dx, ay + t * dy
    return math.hypot(px - nx, py - ny) / 1000, nx, ny


def feature_distance(first, second):
    if first.FEATURE_CLASS == "Stream" and first.has_source and second.FEATURE_CLASS == "Stream" and second.has_source:
        return min(segment_distance(first.mouth_x, first.mouth_y, second)[0], segment_distance(first.source_x, first.source_y, second)[0],
                   segment_distance(second.mouth_x, second.mouth_y, first)[0], segment_distance(second.source_x, second.source_y, first)[0])
    if second.FEATURE_CLASS == "Stream" and second.has_source:
        return segment_distance(first.mouth_x, first.mouth_y, second)[0]
    if first.FEATURE_CLASS == "Stream" and first.has_source:
        return segment_distance(second.mouth_x, second.mouth_y, first)[0]
    return math.hypot(first.mouth_x - second.mouth_x, first.mouth_y - second.mouth_y) / 1000


def one_river(frame):
    if len(frame) < 2 or not frame.FEATURE_CLASS.eq("Stream").all():
        return False
    rows = list(frame.itertuples())
    linked = {0}
    changed = True
    while changed:
        changed = False
        for index, row in enumerate(rows):
            if index not in linked and any(feature_distance(row, rows[other]) <= 5 for other in linked):
                linked.add(index)
                changed = True
    return len(linked) == len(rows)


def spread_km(frame):
    if len(frame) < 2:
        return 0.0
    return max(math.hypot(a.mouth_x - b.mouth_x, a.mouth_y - b.mouth_y) / 1000 for a in frame.itertuples() for b in frame.itertuples())


def describe(row):
    if str(row.FEATURE_ID).startswith("post gazetteer"):
        return f"army post gazetteer {row.FEATURE_NAME} ({row.STATE_ALPHA}; {row.location_source})"
    return f"GNIS {row.FEATURE_NAME} ({row.FEATURE_ID}, {row.FEATURE_CLASS}, {row.STATE_ALPHA})"


def geographic(x_value, y_value):
    lon, lat = to_geographic.transform(x_value, y_value)
    return round(lat, 6), round(lon, 6)


def floor_km(row):
    if row.FEATURE_CLASS in area_classes:
        return 25.0
    if row.FEATURE_CLASS == "Stream":
        return 10.0
    return 5.0


def pick_by_anchor(primary, anchors, limit_km):
    scored = []
    for candidate in primary.itertuples():
        worst = 0.0
        for anchor in anchors:
            worst = max(worst, min(feature_distance(candidate, a) for a in anchor.itertuples()))
        scored.append((worst, candidate))
    scored.sort(key=lambda item: item[0])
    best_distance, best = scored[0]
    if best_distance > limit_km:
        return None, best_distance, f"nearest candidate is {best_distance:.0f} km from the other element(s), beyond {limit_km:.0f} km"
    if len(scored) > 1:
        second_distance = scored[1][0]
        if second_distance < max(2 * best_distance, best_distance + 25):
            return None, best_distance, f"{len(scored)} candidates; the two nearest to the other element(s) are {best_distance:.0f} and {second_distance:.0f} km away"
    return best, best_distance, ""


def anchor_partner(candidate, anchors):
    best = None
    for anchor in anchors:
        for a in anchor.itertuples():
            distance = feature_distance(candidate, a)
            if best is None or distance < best[0]:
                best = (distance, a)
    return best


def point_toward(candidate, partner):
    if candidate.FEATURE_CLASS == "Stream" and candidate.has_source and partner is not None:
        _, nx, ny = segment_distance(partner.mouth_x, partner.mouth_y, candidate)
        return nx, ny
    return candidate.mouth_x, candidate.mouth_y


def mouth_to_line(tributary, parent):
    if parent.FEATURE_CLASS == "Stream" and parent.has_source:
        return segment_distance(tributary.mouth_x, tributary.mouth_y, parent)[0]
    return math.hypot(tributary.mouth_x - parent.mouth_x, tributary.mouth_y - parent.mouth_y) / 1000


def tributary_candidates(name, parent, states):
    stem = re.sub(r"\s(?:Fork|Branch)$", "", name, flags=re.I).strip()
    parent_stem = re.sub(r"\s(?:River|Creek)$", "", parent or "", flags=re.I).strip()
    options = [name, f"{name} {parent}" if parent else name, f"{name} of {parent}" if parent else name, f"{name} {parent_stem}" if parent else name]
    if not re.match(r"^(?:North|South|East|West|Middle|Main|Upper|Lower)$", stem, flags=re.I):
        options += [f"{stem} Creek", f"{stem} River", f"{stem} Fork"]
    frames = [lookup(option, states) for option in dict.fromkeys(options)]
    frames = [frame for frame in frames if len(frame)]
    return pd.concat(frames).drop_duplicates("FEATURE_ID") if frames else names.iloc[0:0]


def resolve(row_elements, states):
    roles = row_elements.role.tolist()
    record = {}
    resolved = {}
    for part in row_elements.itertuples():
        if part.role in ("descriptor",):
            continue
        if part.role in ("tributary", "junction_tributary") or (part.role in ("stream_head", "stream_mouth") and isinstance(part.parent, str)):
            parent = part.parent if isinstance(part.parent, str) else None
            name = part.name
            if part.role == "junction_tributary":
                main_name = row_elements[row_elements.role == "junction_main"].name.iloc[0]
                first, second = lookup(name, states), lookup(main_name, states)
                if len(first) and len(second):
                    forward = min(mouth_to_line(a, b) for a in first.itertuples() for b in second.itertuples())
                    backward = min(mouth_to_line(b, a) for a in first.itertuples() for b in second.itertuples())
                    if backward < forward:
                        name, main_name = main_name, name
                        main_row = row_elements.index[row_elements.role == "junction_main"][0]
                        row_elements.loc[main_row, "name"] = part.name
                        row_elements.loc[part.Index, "name"] = name
                parent = main_name
            frame = lookup(name, states) if part.role == "junction_tributary" else tributary_candidates(name, parent, states)
            parent_frame = lookup(parent, states) if parent else names.iloc[0:0]
            if len(frame) and len(parent_frame):
                frame = frame.assign(parent_distance=[min(mouth_to_line(c, p) for p in parent_frame.itertuples()) for c in frame.itertuples()])
                frame = frame[frame.parent_distance <= 25].sort_values("parent_distance")
            resolved[part.Index] = frame
        else:
            resolved[part.Index] = lookup(part.name, states)
    record["element_candidate_counts"] = "; ".join(f"{row_elements.loc[i, 'role']}:{row_elements.loc[i, 'name']}={len(f)}" for i, f in resolved.items())
    main_roles = ["junction_tributary", "tributary", "stream_head", "stream_mouth", "stream_forks", "primary"]
    anchor_roles = ["context", "alternate", "junction_main", "direction_anchor", "distance_anchor", "paired", "between"]
    main_index = next((i for role in main_roles for i in resolved if row_elements.loc[i, "role"] == role), None)
    anchor_indexes = [i for i in resolved if row_elements.loc[i, "role"] in anchor_roles and i != main_index]
    distance_part = row_elements[row_elements.role == "distance_anchor"]
    if set(roles) & {"between", "paired"} and len([i for i in resolved if row_elements.loc[i, "role"] in ("between", "paired")]) >= 2:
        pair_indexes = [i for i in resolved if row_elements.loc[i, "role"] in ("between", "paired")][:2]
        first, second = resolved[pair_indexes[0]], resolved[pair_indexes[1]]
        if len(first) == 0 or len(second) == 0:
            return dict(record, resolution_status="unmatched", resolution_note="one of the paired or between elements has no GNIS feature in the period territory")
        pairs = sorted(((feature_distance(a, b), a, b) for a in first.itertuples() for b in second.itertuples()), key=lambda item: item[0])
        best_distance, a, b = pairs[0]
        distinct = [p for p in pairs if p[1].FEATURE_ID != a.FEATURE_ID or p[2].FEATURE_ID != b.FEATURE_ID]
        if best_distance > 200 or (distinct and distinct[0][0] < max(1.5 * best_distance, best_distance + 25)):
            return dict(record, resolution_status="ambiguous", resolution_note=f"{len(pairs)} pairings; nearest {best_distance:.0f} km, next {distinct[0][0]:.0f} km" if distinct else f"nearest pairing {best_distance:.0f} km apart")
        if a.FEATURE_CLASS == "Stream" and b.FEATURE_CLASS == "Stream" and "between" in roles:
            return dict(record, resolution_status="area_between_streams", resolution_note=f"between {describe(a)} and {describe(b)}; the area is the hull of the two stream lines",
                        resolved_feature_ids=f"{a.FEATURE_ID}; {b.FEATURE_ID}")
        ax, ay = point_toward(a, b)
        bx, by = point_toward(b, a)
        lat, lon = geographic((ax + bx) / 2, (ay + by) / 2)
        main = resolved.get(main_index)
        return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon,
                    resolved_uncertainty_km=round(max(best_distance / 2, floor_km(a), floor_km(b)), 1),
                    resolution_method=f"{'between' if 'between' in roles else 'paired'} elements: midpoint of the nearest pairing, {describe(a)} and {describe(b)}, {best_distance:.0f} km apart",
                    resolved_feature_ids=f"{a.FEATURE_ID}; {b.FEATURE_ID}")
    if len(distance_part):
        anchor_index = distance_part.index[0]
        anchor = resolved[anchor_index]
        main = resolved.get(main_index) if main_index is not None and main_index != anchor_index else None
        if len(anchor) == 0:
            return dict(record, resolution_status="unmatched", resolution_note="distance anchor has no GNIS feature in the period territory")
        if len(anchor) > 1 and spread_km(anchor) > 5:
            if main is not None and len(main):
                chosen, _, note = pick_by_anchor(anchor, [main], 80)
                if chosen is None:
                    return dict(record, resolution_status="ambiguous", resolution_note=f"distance anchor: {note}")
                anchor_row = chosen
            else:
                return dict(record, resolution_status="ambiguous", resolution_note=f"distance anchor has {len(anchor)} GNIS features {spread_km(anchor):.0f} km apart")
        else:
            anchor_row = next(anchor.itertuples())
        miles = distance_part.miles.iloc[0]
        direction = distance_part.direction.iloc[0]
        kilometres = miles * 1.609344
        bearings = {"north": 0, "northeast": 45, "east": 90, "southeast": 135, "south": 180, "southwest": 225, "west": 270, "northwest": 315}
        if direction in bearings:
            angle = math.radians(bearings[direction])
            px, py = anchor_row.mouth_x + kilometres * 1000 * math.sin(angle), anchor_row.mouth_y + kilometres * 1000 * math.cos(angle)
            uncertainty = max(5, 0.3 * kilometres)
            if main is not None and len(main) and is_stream(main):
                stream_row = min(main.itertuples(), key=lambda c: segment_distance(px, py, c)[0])
                _, px, py = segment_distance(px, py, stream_row)
            method = f"{miles:.0f} miles {direction} of {describe(anchor_row)}"
        else:
            px, py = anchor_row.mouth_x, anchor_row.mouth_y
            uncertainty = kilometres
            method = f"{miles:.0f} miles {direction} {describe(anchor_row)} with no compass direction: radius set to the distance"
        lat, lon = geographic(px, py)
        return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=round(uncertainty, 1),
                    resolution_method=method, resolved_feature_ids=str(anchor_row.FEATURE_ID))
    if main_index is None:
        return dict(record, resolution_status="unmatched", resolution_note="no locatable element")
    main = resolved[main_index]
    main_role = row_elements.loc[main_index, "role"]
    anchors = [resolved[i] for i in anchor_indexes if len(resolved[i])]
    unmatched_anchors = [row_elements.loc[i, "name"] for i in anchor_indexes if len(resolved[i]) == 0]
    if len(main) == 0:
        if anchors and main_role == "primary":
            anchor = anchors[0]
            anchor_index = next(i for i in anchor_indexes if len(resolved[i]))
            if len(anchor) == 1 or spread_km(anchor) <= 5:
                a = next(anchor.itertuples())
                if a.FEATURE_CLASS == "Stream":
                    return dict(record, resolution_status="stream_line_only", resolution_note=f"primary '{row_elements.loc[main_index, 'name']}' not in GNIS; Heitman's other element is the stream {describe(a)}",
                                resolved_feature_ids=str(a.FEATURE_ID), stream_feature_id=a.FEATURE_ID)
                lat, lon = geographic(a.mouth_x, a.mouth_y)
                return dict(record, resolution_status="located_at_other_element", resolved_latitude=lat, resolved_longitude=lon,
                            resolved_uncertainty_km=25.0 if a.FEATURE_CLASS not in area_classes else 40.0,
                            resolution_method=f"primary '{row_elements.loc[main_index, 'name']}' not in GNIS; located at Heitman's {row_elements.loc[anchor_index, 'role']} element {describe(a)}",
                            resolved_feature_ids=str(a.FEATURE_ID))
            return dict(record, resolution_status="ambiguous", resolution_note=f"primary not in GNIS; other element has {len(anchor)} features {spread_km(anchor):.0f} km apart")
        return dict(record, resolution_status="unmatched", resolution_note=f"'{row_elements.loc[main_index, 'name']}' has no GNIS feature in the period territory" + (f"; nor do {', '.join(unmatched_anchors)}" if unmatched_anchors else ""))
    limit = 60.0
    documented_post = len(main) > 0 and str(main.FEATURE_ID.iloc[0]).startswith("post gazetteer")
    if unmatched_anchors and not anchors and not documented_post:
        return dict(record, resolution_status="partially_matched",
                    resolution_note=f"'{row_elements.loc[main_index, 'name']}' has {len(main)} GNIS feature(s) but Heitman's other element(s) {', '.join(unmatched_anchors)} have none in the period territory, so nothing confirms the identification",
                    candidate_feature_ids="; ".join(map(str, main.FEATURE_ID)))
    if len(main) == 1 or spread_km(main) <= 5 or one_river(main):
        if one_river(main):
            main = main.assign(segment_length=np.hypot(main.mouth_x - main.source_x, main.mouth_y - main.source_y)).sort_values("segment_length", ascending=False)
        chosen = next(main.itertuples())
        selection = "unique in the period territory" if len(main) == 1 else (f"{len(main)} connected GNIS segments of one stream" if one_river(main) else f"{len(main)} GNIS records within 5 km")
        if getattr(chosen, "match_type", "official") != "official":
            selection += f" ({chosen.match_type} match)"
        confirm = anchor_partner(chosen, anchors) if anchors else None
        if confirm is not None:
            if confirm[0] > limit:
                return dict(record, resolution_status="conflict", resolution_note=f"{describe(chosen)} is {confirm[0]:.0f} km from Heitman's other element {describe(confirm[1])}",
                            candidate_feature_ids=str(chosen.FEATURE_ID))
            selection += f"; other element {describe(confirm[1])} lies {confirm[0]:.0f} km away"
        if bool(getattr(chosen, "generic_dropped", False)) and confirm is None:
            return dict(record, resolution_status="needs_source", resolution_note=f"{describe(chosen)} matches only with the generic word dropped and no other element confirms it",
                        candidate_feature_ids=str(chosen.FEATURE_ID))
    elif anchors:
        chosen, distance, note = pick_by_anchor(main, anchors, limit)
        if chosen is None:
            return dict(record, resolution_status="ambiguous", resolution_note=note, candidate_feature_ids="; ".join(map(str, main.FEATURE_ID)))
        selection = f"chosen among {len(main)} same-name features as the one nearest Heitman's other element(s), {distance:.0f} km"
        confirm = anchor_partner(chosen, anchors)
    else:
        return dict(record, resolution_status="ambiguous", resolution_note=f"{len(main)} GNIS features with the name, {spread_km(main):.0f} km apart, and no second element",
                    candidate_feature_ids="; ".join(map(str, main.FEATURE_ID)))
    partner = confirm[1] if confirm is not None else None
    partner_distance = confirm[0] if confirm is not None else 0.0
    if main_role == "stream_head":
        if not chosen.has_source:
            return dict(record, resolution_status="ambiguous", resolution_note=f"{describe(chosen)} has no GNIS source point")
        lat, lon = geographic(chosen.source_x, chosen.source_y)
        return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=10.0,
                    resolution_method=f"head of stream: GNIS source point of {describe(chosen)}; {selection}", resolved_feature_ids=str(chosen.FEATURE_ID))
    if main_role in ("stream_mouth", "junction_tributary"):
        lat, lon = geographic(chosen.mouth_x, chosen.mouth_y)
        label = "mouth of stream" if main_role == "stream_mouth" else "junction: GNIS mouth of the tributary"
        return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=5.0,
                    resolution_method=f"{label}, {describe(chosen)}; {selection}", resolved_feature_ids=str(chosen.FEATURE_ID))
    if main_role == "stream_forks":
        if not chosen.has_source:
            return dict(record, resolution_status="ambiguous", resolution_note=f"{describe(chosen)} has no GNIS source point")
        lat, lon = geographic(chosen.source_x, chosen.source_y)
        return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=15.0,
                    resolution_method=f"forks of stream: GNIS source point of the main stem {describe(chosen)}, where the forks join; {selection}", resolved_feature_ids=str(chosen.FEATURE_ID))
    if chosen.FEATURE_CLASS == "Stream":
        if partner is not None and partner_distance <= limit:
            px, py = point_toward(chosen, partner)
            lat, lon = geographic(px, py)
            return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=round(max(10.0, partner_distance), 1),
                        resolution_method=f"stream reach nearest Heitman's other element: point on {describe(chosen)} nearest {describe(partner)}; {selection}",
                        resolved_feature_ids=f"{chosen.FEATURE_ID}; {partner.FEATURE_ID}")
        return dict(record, resolution_status="stream_line_only", resolution_note=f"{describe(chosen)}; {selection}; no element fixes the reach",
                    resolved_feature_ids=str(chosen.FEATURE_ID), stream_feature_id=chosen.FEATURE_ID)
    lat, lon = geographic(chosen.mouth_x, chosen.mouth_y)
    uncertainty = floor_km(chosen)
    if str(row_elements.loc[main_index, "near"]) == "True":
        uncertainty = max(uncertainty, 15.0)
    return dict(record, resolution_status="located", resolved_latitude=lat, resolved_longitude=lon, resolved_uncertainty_km=uncertainty,
                resolution_method=f"{describe(chosen)}; {selection}", resolved_feature_ids=str(chosen.FEATURE_ID))


if __name__ == "__main__":
    elements = pd.read_csv(f"{heitman_folder}/heitman_place_elements.csv")
    engagements = pd.read_csv(f"{heitman_folder}/heitman_engagements_1790_1902.csv", low_memory=False)[["row_id", "month", "state_or_territory"]]
    elements = elements.merge(engagements, on="row_id", how="left")
    records = []
    for row_id, row_elements in elements.groupby("row_id", sort=False):
        first = row_elements.iloc[0]
        label = first.parsed_state if isinstance(first.parsed_state, str) and first.parsed_state else first.state_or_territory
        label = str(label) if label == label else ""
        label, states, territory_citation = territory_states(label, first.year, first.month)
        current_year["value"] = int(first.year)
        base = dict(row_id=row_id, heitman_state_label=label, period_states="; ".join(states), period_territory_citation=territory_citation)
        if label in outside_labels:
            records.append(dict(base, resolution_status="outside_united_states", resolution_note=f"Heitman places it in {label}"))
            continue
        if not states:
            records.append(dict(base, resolution_status="no_state", resolution_note="no state or territory label in the entry"))
            continue
        records.append(dict(base, **resolve(row_elements.reset_index(drop=True), states)))
    output = pd.DataFrame(records)
    output.to_csv(f"{heitman_folder}/heitman_element_resolution.csv", index=False)
    print(output.resolution_status.value_counts().to_string())
