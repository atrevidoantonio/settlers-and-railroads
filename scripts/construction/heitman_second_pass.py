import re, sys, math, pathlib
import pandas as pd
from rapidfuzz import fuzz, process

project = pathlib.Path(sys.argv[1])
folder = project / "data/heitman"
geocoded = pd.read_csv(folder / "heitman_geocoded.csv")
gnis = pd.read_pickle("/tmp/gnis_all.pkl")
gnis = gnis[(pd.to_numeric(gnis.PRIM_LAT_DEC, errors="coerce").abs() > 1)]
excluded_classes = {"Church", "School", "Building", "Cemetery", "Post Office", "Hospital", "Tower", "Airport", "Dam", "Canal", "Mine", "Oilfield", "Census", "Trail", "Bridge", "Well", "Reservoir", "Park"}
gnis = gnis[~gnis.FEATURE_CLASS.isin(excluded_classes)].copy()
gnis["lat"] = pd.to_numeric(gnis.PRIM_LAT_DEC); gnis["lon"] = pd.to_numeric(gnis.PRIM_LONG_DEC)
gnis["source_lat"] = pd.to_numeric(gnis.SOURCE_LAT_DEC, errors="coerce"); gnis["source_lon"] = pd.to_numeric(gnis.SOURCE_LONG_DEC, errors="coerce")

states_for = {"Ariz": ["AZ", "NM", "CA", "NV"], "N Mex": ["NM", "AZ", "CO", "TX"], "N. Mex": ["NM", "AZ", "CO", "TX"], "Tex": ["TX", "OK", "NM"], "Kans": ["KS", "CO", "NE", "OK"],
              "Fla": ["FL", "GA", "AL"], "Mont": ["MT", "WY", "ID", "ND"], "Dak": ["ND", "SD", "MT", "WY", "NE"], "S Dak": ["SD", "NE"], "N Dak": ["ND", "MT"],
              "Oreg": ["OR", "ID", "WA", "NV", "CA"], "Ind T": ["OK", "TX", "KS"], "Wyo": ["WY", "MT", "NE", "SD", "ID"], "Cal": ["CA", "NV", "OR", "AZ"],
              "Nebr": ["NE", "SD", "WY", "KS", "CO"], "Idaho": ["ID", "OR", "MT", "WY", "WA", "NV"], "Colo": ["CO", "KS", "NE", "WY", "NM"], "Wash T": ["WA", "ID", "OR"],
              "Nev": ["NV", "CA", "UT"], "Utah": ["UT", "NV", "WY", "CO"], "Ala": ["AL", "GA", "MS", "FL"], "Ill": ["IL", "WI", "IA"], "Ga": ["GA", "AL", "FL"], "Ohio": ["OH", "IN"],
              "Mich": ["MI", "WI", "IN", "IL"], "Ind": ["IN", "OH", "IL"], "N.C": ["NC", "TN"], "Minn": ["MN", "ND", "SD"]}
state_in_text = [(r"\bInd\.? Ter\b|\bInd\.? T\b", "Ind T"), (r"\b(?:Ill|111)\b", "Ill"), (r"\bFla\b", "Fla"), (r"\bN\.? ?Mex\b|\bX Mex\b", "N Mex"), (r"\bTex\b", "Tex"),
                 (r"\bAriz\b", "Ariz"), (r"\bKans\b", "Kans"), (r"\bMont\b", "Mont"), (r"\bOreg\b|\bGreg\b", "Oreg"), (r"\bWyo\b", "Wyo"), (r"\bDak\b", "Dak"), (r"\bCal\b", "Cal"),
                 (r"\bMich\b", "Mich"), (r"\bOhio\b", "Ohio"), (r"\bGa\b", "Ga"), (r"\bAla\b", "Ala"), (r"\bIdaho\b", "Idaho"), (r"\bNebr\b", "Nebr"), (r"\bColo\b", "Colo"), (r"\bNev\b", "Nev")]

def heitman_state(row):
    if isinstance(row.state_or_territory, str) and row.state_or_territory in states_for:
        return row.state_or_territory, ""
    for pattern, label in state_in_text:
        if re.search(pattern, str(row.place)):
            return label, f"state read from the place text ({label})"
    return None, ""

spelling_readings = {"Miembres": "Mimbres", "Final Mountains": "Pinal Mountains", "Kickapop": "Kickapoo", "Polomas": "Palomas", "Canyon Bonita": "Canon Bonita", "J Chamberlain": "Chamberlain"}
def variants(name):
    for printed, reading in spelling_readings.items():
        name = name.replace(printed, reading)
    name = re.sub(r"^(near|vicinity of|head ?waters of|headwaters of|head of|mouth of|on|at|in)\s+(the\s+)?", "", name.strip(), flags=re.I)
    name = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    name = name.replace("Mtn.", "Mountain").replace("Mtns", "Mountains").replace("Mts.", "Mountains").replace("Mts", "Mountains").replace("Mtn", "Mountain")
    out = {name}
    out |= {re.sub(r"\bCa[nñ]on\b", "Canyon", n) for n in list(out)}
    out |= {re.sub(r"\bCanyon\b", "Canon", n) for n in list(out)}
    out |= {re.sub(r"'s\b", "s", n) for n in list(out)} | {re.sub(r"'s\b", "", n) for n in list(out)}
    for singular, plural in [("Mountain", "Mountains"), ("Spring", "Springs"), ("Hill", "Hills"), ("Lake", "Lakes")]:
        out |= {re.sub(rf"\b{plural}\b", singular, n) for n in list(out)} | {re.sub(rf"\b{singular}\b", plural, n) for n in list(out)}
    return {re.sub(r"\s+", " ", n).strip() for n in out if n.strip()}

def stem_of(name, word):
    return re.sub(rf"\s+{word}$", "", name).strip()

def key(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", "", str(text).lower())).strip()

classes_for_generic = {"mountains": {"Range", "Summit", "Ridge"}, "mountain": {"Summit", "Range", "Ridge"}, "springs": {"Spring"}, "spring": {"Spring"}, "creek": {"Stream"}, "river": {"Stream"},
                       "fork": {"Stream"}, "branch": {"Stream"}, "canyon": {"Valley"}, "canon": {"Valley"}, "lake": {"Lake"}, "lakes": {"Lake"}, "valley": {"Valley", "Basin", "Flat"},
                       "pass": {"Gap"}, "bay": {"Bay"}, "inlet": {"Channel", "Bay"}, "bayou": {"Gut", "Stream", "Bay"}, "meadow": {"Flat"}, "falls": {"Falls"}, "hills": {"Range", "Summit", "Ridge"},
                       "hill": {"Summit"}, "butte": {"Summit"}, "buttes": {"Summit", "Range"}, "basin": {"Basin"}, "agency": {"Civil"}, "reservation": {"Civil"}, "bluffs": {"Cliff"}}
period_states = [("N Mex", 1863, "AZ", "Arizona Territory was created from the western half of New Mexico Territory on 1863-02-24 (Wikipedia, Arizona Territory)"),
                 ("Ill", 1836, "WI", "the Battle of Bad Axe (1832-08-01/02) was fought in Michigan Territory, present Wisconsin near Victory, on the Mississippi a few miles below the mouth of the Bad Axe River (Wikipedia, Battle of Bad Axe)"),
                 ("Dak", 1868, "MT", "Dakota Territory included present Montana and Wyoming until 1868 (Wikipedia, Dakota Territory)"),
                 ("Dak", 1868, "WY", "Dakota Territory included present Montana and Wyoming until 1868 (Wikipedia, Dakota Territory)")]

gnis["key"] = gnis.FEATURE_NAME.str.replace(r"\s*\(historical\)", "", regex=True).map(key)
by_state = {s: f for s, f in gnis.groupby("STATE_ALPHA")}

def spread_km(frame):
    return 111 * max(frame.lat.max() - frame.lat.min(), (frame.lon.max() - frame.lon.min()) * math.cos(math.radians(frame.lat.mean())))

def choose(hits, method, state, primary, note):
    hits = hits.drop_duplicates("FEATURE_ID")
    if len(hits) == 1 or spread_km(hits) <= 25:
        h = hits.iloc[0]
        return {"latitude": h.lat, "longitude": h.lon, "matched_name": h.FEATURE_NAME, "feature_class": h.FEATURE_CLASS, "gnis_feature_id": h.FEATURE_ID, "gnis_state": state,
                "second_pass_method": method, "second_pass_flag": "; ".join(x for x in [note, "" if state == primary else f"found in {state}, not the primary state {primary}", "" if len(hits) == 1 else f"{len(hits)} features within {spread_km(hits):.0f} km"] if x)}
    return {"second_pass_method": method + ": several features", "second_pass_flag": f"{len(hits)} features named {hits.iloc[0].FEATURE_NAME} spread over {spread_km(hits):.0f} km in {state}", "unresolved": True}

results = []
targets = geocoded[geocoded.reported_latitude.isna() & (geocoded.post_reference_role.fillna("") != "origin")]
for row in targets.itertuples():
    found = None
    label, state_note = heitman_state(row)
    record = {"row_id": row.row_id}
    if label is None:
        record.update({"second_pass_method": "none", "second_pass_flag": "outside the United States" if re.search(r"Mexico|Sonora|Chihuahua", str(row.place)) else "no state in the place text"})
        results.append(record); continue
    states = states_for[label]
    names = [n.strip() for n in str(row.query_name).split(";") if n.strip()]
    whole_place = key(re.sub(r",.*$", "", str(row.place)))
    names = [n for n in names if len(key(n).split()) > 1 and key(n).split()[0] not in classes_for_generic or key(n) == whole_place]
    alternatives_note = "Heitman gives alternative places; the first one GNIS has is used" if re.search(r"\bor\b", str(row.place)) else ""
    if not names:
        record.update({"second_pass_method": "none", "second_pass_flag": "no usable name (single generic word or a fragment)"})
        results.append(record); continue
    for name in names:
        headwaters = bool(re.search(r"head ?waters|head of", str(row.place), re.I))
        for state in states:
            pool = by_state.get(state)
            if pool is None: continue
            keys = {key(v) for v in variants(name)}
            if re.search(r"\bAgency\b", name):
                stem = key(stem_of(name, "Agency"))
                keys |= {f"{stem} indian agency", f"{stem} agency", f"{stem} indian reservation", f"{stem} reservation"}
            generic = key(name).split()[-1] if key(name) else ""
            hits = pool[pool.key.isin(keys)]
            if generic in classes_for_generic:
                hits = hits[hits.FEATURE_CLASS.isin(classes_for_generic[generic])]
            elif generic in {"station", "ranch", "town", "crossing"} or len(key(name).split()) == 1:
                hits = hits[hits.FEATURE_CLASS.isin({"Locale", "Populated Place", "Crossing"})]
            else:
                hits = hits.iloc[0:0]
            stream_crossing = len(hits) > 0 and hits.FEATURE_CLASS.eq("Stream").all() and state in states[1:3]
            if state != states[0] and not stream_crossing and not any(label == p and row.year <= y and state == st for p, y, st, _ in period_states):
                if len(hits):
                    found = {"second_pass_method": "candidate outside the primary state", "second_pass_flag": f"{hits.iloc[0].FEATURE_NAME} ({hits.iloc[0].FEATURE_CLASS}) in {state}, not {states[0]}", "unresolved": True,
                             "candidate_name": hits.iloc[0].FEATURE_NAME, "candidate_id": hits.iloc[0].FEATURE_ID}
                    break
                continue
            period_note = next((n for p, y, st, n in period_states if label == p and row.year <= y and state == st), "")
            if len(hits):
                agency_level = re.search(r"\bAgency\b", name) and hits.FEATURE_NAME.str.contains("Reservation").all()
                found = choose(hits, "exact name variant", state, states[0], "; ".join(x for x in [state_note, period_note, alternatives_note,  ("stream: point is the GNIS mouth" + (f", which lies in {state}" if state != states[0] else "")) if hits.FEATURE_CLASS.eq("Stream").all() else "", "printed spelling read as " + next(r for pr, r in spelling_readings.items() if pr in name) if any(pr in name for pr in spelling_readings) else "", "present reservation boundary (GNIS), not the period agency site" if agency_level else ""] if x))
                if headwaters and hits.FEATURE_CLASS.eq("Stream").all() and not found.get("unresolved"):
                    h = hits.drop_duplicates("FEATURE_ID").iloc[0]
                    if pd.notna(h.source_lat) and abs(h.source_lat) > 1:
                        found.update({"latitude": h.source_lat, "longitude": h.source_lon, "second_pass_method": "exact name variant, stream source (headwaters)",
                                      "second_pass_flag": found.get("second_pass_flag", "").replace("point is the GNIS mouth", "point is the GNIS source, for 'headwaters'")})
                break
        if found and not found.get("unresolved"): break
    if not found or found.get("unresolved"):
        for name in names:
            pool = by_state.get(states[0])
            if pool is None or len(key(name)) < 6: continue
            generic = key(name).split()[-1]
            candidates = pool[pool.key.str.endswith(" " + generic) | (pool.key == key(name))] if " " in key(name) else pool
            match = process.extract(key(name), candidates.key.unique().tolist(), scorer=fuzz.ratio, limit=2)
            if match and match[0][1] >= 92 and (len(match) == 1 or match[1][1] < match[0][1] - 3):
                hits = candidates[candidates.key == match[0][0]]
                if key(name).split()[-1] in classes_for_generic:
                    hits = hits[hits.FEATURE_CLASS.isin(classes_for_generic[key(name).split()[-1]])]
                if len(hits) and re.sub(r"s\b", "", key(name)) != re.sub(r"s\b", "", hits.iloc[0].key):
                    found = {"second_pass_method": f"spelling candidate ({match[0][1]:.0f}), not applied", "second_pass_flag": f"Heitman '{name}' resembles '{hits.iloc[0].FEATURE_NAME}' ({hits.iloc[0].FEATURE_CLASS}); needs a source", "unresolved": True,
                             "candidate_name": hits.iloc[0].FEATURE_NAME, "candidate_id": hits.iloc[0].FEATURE_ID}
                    break
                if len(hits):
                    found = choose(hits, "possessive spelling", states[0], states[0], "; ".join(x for x in [state_note, f"Heitman '{name}' is GNIS '{hits.iloc[0].FEATURE_NAME}'"] if x))
                    if not found.get("unresolved"): break
    record.update(found or {"second_pass_method": "none", "second_pass_flag": "no GNIS feature matched any variant"})
    results.append(record)

second = pd.DataFrame(results)
second.to_csv(folder / "heitman_second_pass.csv", index=False)
resolved = second[second.get("latitude").notna()] if "latitude" in second else second.iloc[0:0]
for r in resolved.itertuples():
    index = geocoded.index[geocoded.row_id == r.row_id][0]
    geocoded.loc[index, ["reported_latitude", "reported_longitude"]] = [round(r.latitude, 6), round(r.longitude, 6)]
    geocoded.loc[index, "geocode_method"] = f"second pass, {r.second_pass_method}: GNIS {r.matched_name} ({int(r.gnis_feature_id)}, {r.feature_class}, {r.gnis_state})" + (f"; {r.second_pass_flag}" if isinstance(r.second_pass_flag, str) and r.second_pass_flag else "")
geocoded.to_csv(folder / "heitman_geocoded.csv", index=False)
print(len(second), "attempted;", len(resolved), "located;", second.second_pass_method.str.split(r"[:(]").str[0].str.strip().value_counts().to_dict())
