import urllib.error, json, re, sys, time, urllib.parse, urllib.request, collections, pathlib
import pandas as pd

project = pathlib.Path(sys.argv[1])
heitman_folder = project / "data/heitman"
state_names = {"Ariz": "Arizona", "Tex": "Texas", "N Mex": "New Mexico", "N. Mex": "New Mexico", "Mont": "Montana", "Kans": "Kansas",
               "Dak": "Dakota", "Wyo": "Wyoming", "Ind T": "Oklahoma", "Idaho": "Idaho", "Oreg": "Oregon", "Nebr": "Nebraska", "Colo": "Colorado",
               "Cal": "California", "Fla": "Florida", "Nev": "Nevada", "Utah": "Utah", "Wash T": "Washington", "Minn": "Minnesota",
               "Ala": "Alabama", "Ga": "Georgia", "Ohio": "Ohio", "Ind": "Indiana", "Ill": "Illinois", "Mich": "Michigan", "N.C": "North Carolina",
               "S Dak": "South Dakota", "N Dak": "North Dakota"}

cache_path = pathlib.Path.home() / "work/wikipedia_cache.json"
cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}

def api(params):
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    if url in cache:
        return cache[url]
    request = urllib.request.Request(url, headers={"User-Agent": "GreatSiouxNationResearch/1.0 (historical research; python-urllib)"})
    for wait in (2, 5, 15, 30):
        try:
            result = json.loads(urllib.request.urlopen(request, timeout=60).read())
            cache[url] = result
            cache_path.write_text(json.dumps(cache))
            time.sleep(1.0)
            return result
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            time.sleep(wait)
    raise RuntimeError("rate limited")

geocoded = pd.read_csv(heitman_folder / "heitman_geocoded.csv")
queries = collections.OrderedDict()
for row in geocoded.itertuples():
    match = re.search(r"\b(Ft|Fort|Camp|Cantonment)\.?\s+([A-Z][A-Za-z.']+(?:\s+[A-Z][A-Za-z.']+)?)", str(row.place))
    if not match:
        continue
    kind = "Camp" if match.group(1) == "Camp" else "Cantonment" if match.group(1) == "Cantonment" else "Fort"
    name = match.group(2).split(",")[0].strip()
    state = state_names.get(str(row.state_or_territory), "")
    queries.setdefault((kind, name, state), []).append(row.row_id)

def infobox_field(wikitext, names):
    for name in names:
        found = re.search(r"\|\s*" + name + r"\s*=\s*([^\n|]+)", wikitext, re.I)
        if found and re.search(r"1[78]\d\d", found.group(1)):
            return found.group(1).strip()
    return ""

rows = []
for (kind, name, state), row_ids in queries.items():
    search = api({"action": "query", "list": "search", "srsearch": f"{kind} {name} {state} military post", "srlimit": 5})
    titles = [hit["title"] for hit in search["query"]["search"]]
    stem = re.sub(r"[^a-z]", "", name.lower())
    title = next((t for t in titles if re.sub(r"[^a-z]", "", t.lower()).startswith(re.sub(r"[^a-z]", "", ("fort" if kind != "Camp" else "camp")) + stem)
                  or re.sub(r"[^a-z]", "", t.lower()).startswith("fort" + stem) or re.sub(r"[^a-z]", "", t.lower()).startswith("camp" + stem)), "")
    record = {"heitman_name": f"{kind} {name}", "heitman_state": state, "heitman_rows": len(row_ids), "wikipedia_title": title}
    if title:
        page = api({"action": "query", "prop": "coordinates|revisions|pageprops", "titles": title, "rvprop": "content", "rvslots": "main", "redirects": 1})
        page = next(iter(page["query"]["pages"].values()))
        wikitext = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
        coordinates = page.get("coordinates", [{}])[0]
        coord_template = re.search(r"\{\{\s*coord\s*\|[^}]*\}\}", wikitext, re.I)
        record.update({"wikipedia_url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
                       "latitude": coordinates.get("lat", ""), "longitude": coordinates.get("lon", ""),
                       "coordinate_template": coord_template.group(0)[:200] if coord_template else "",
                       "coordinates_cite_gnis": bool(re.search(r"gnis|geonames\.usgs", wikitext[max(0, (coord_template.start() if coord_template else 0) - 300):(coord_template.end() if coord_template else 0) + 400], re.I)),
                       "built_or_established": infobox_field(wikitext, ["built", "established", "constructed", "founded"]),
                       "in_use_or_abandoned": infobox_field(wikitext, ["used", "in use", "abandoned", "demolished", "closed", "fate"]),
                       "wikidata_item": page.get("pageprops", {}).get("wikibase_item", "")})
    rows.append(record)
    time.sleep(0.2)
pd.DataFrame(rows).to_csv(heitman_folder / "army_posts_wikipedia.csv", index=False)
frame = pd.DataFrame(rows)
print(len(frame), "names;", (frame.wikipedia_title != "").sum(), "with a page;", frame.latitude.notna().sum() if "latitude" in frame else 0, "with coordinates")
