import pathlib
import pandas as pd

project = pathlib.Path(__file__).resolve().parents[2]
grants = project / "data" / "railroad_grants"

dudgeon = pd.read_csv(grants / "dudgeon_1962_table12_grantees.csv")
dudgeon["dudgeon_row"] = dudgeon.index + 1
dates = pd.read_csv(grants / "grant_location_dates.csv", dtype={"event_year": str})
language = pd.read_csv(grants / "grant_act_location_language.csv")
acts = pd.read_csv(grants / "railroad_grant_acts_coded.csv")

volume_by_page = {
    466: 9, 8: 10, 155: 10, 9: 11, 15: 11, 17: 11, 21: 11, 20: 11, 18: 11, 30: 11, 195: 11,
    489: 12, 772: 12, 64: 13, 66: 13, 72: 13, 356: 13, 365: 13, 87: 14, 210: 14, 239: 14,
    292: 14, 94: 16, 573: 16,
}
dudgeon["citation"] = dudgeon["statutes_page"].map(lambda page: f"{volume_by_page[page]} Stat. {page}")

extra_roads = pd.DataFrame([
    {"original_act": "1866-07-25", "citation": "14 Stat. 236", "state": "Kansas",
     "railroad_original_company": "Kansas and Neosho Valley R.R. Co.", "present_company_1938": "",
     "dudgeon_row": pd.NA},
    {"original_act": "1866-07-26", "citation": "14 Stat. 289", "state": "Kansas",
     "railroad_original_company": "Union Pacific R.R. Co., Southern Branch", "present_company_1938": "",
     "dudgeon_row": pd.NA},
    {"original_act": "1856-06-03", "citation": "11 Stat. 17", "state": "Alabama",
     "railroad_original_company": "Coosa and Chattooga R.R. Co.", "present_company_1938": "", "dudgeon_row": pd.NA},
    {"original_act": "1856-06-03", "citation": "11 Stat. 21", "state": "Michigan",
     "railroad_original_company": "Houghton and Ontonagon R.R. Co.", "present_company_1938": "", "dudgeon_row": pd.NA},
    {"original_act": "1864-05-05", "citation": "13 Stat. 66", "state": "Wisconsin",
     "railroad_original_company": "St. Croix and Lake Superior R.R. Co. (Bayfield branch and Tomah to Hudson)", "present_company_1938": "", "dudgeon_row": pd.NA},
    {"original_act": "1864-05-12", "citation": "13 Stat. 72", "state": "Minnesota",
     "railroad_original_company": "St. Paul and Sioux City R.R. Co. (Minnesota grant, 13 Stat. 74)", "present_company_1938": "", "dudgeon_row": pd.NA},
])
roads = pd.concat([dudgeon, extra_roads], ignore_index=True)

dates_grantees_by_road = {
    ("11 Stat. 195", "St. Paul & Pacific R.R. Co."): [
        "Minnesota and Pacific R.R. Co. (later St. Paul and Pacific R.R. Co.)",
        "St. Paul and Pacific R.R. Co. (branch line under the act of March 3, 1871)"],
    ("11 Stat. 195", "Winona & St. Peter R.R. Co."): ["Winona and St. Peter R.R. Co."],
    ("12 Stat. 489", "Union Pacific R.R. Co."): ["Union Pacific R.R. Co."],
    ("12 Stat. 489", "Denver Pacific Ry. & Telegraph Co."): ["Denver Pacific Ry. and Telegraph Co."],
    ("12 Stat. 489", "Kansas Pacific Ry. Co."): [
        "Kansas Pacific Ry. Co.",
        "Leavenworth, Pawnee and Western R.R. Co. (later Union Pacific R.R. Co., Eastern Division; Kansas Pacific Ry. Co.)",
        "Union Pacific R.R. Co., Eastern Division (Kansas Pacific Ry. Co.)",
        "Union Pacific Ry. Co., Eastern Division (Kansas Pacific Ry. Co.)"],
    ("12 Stat. 489", "Central Pacific R.R. Co."): ["Central Pacific R.R. Co."],
    ("12 Stat. 489", "Western Pacific R.R. Co. (1862)"): [
        "Central Pacific R.R. Co. (Western Division; Western Pacific R.R. Co.)",
        "Central Pacific R.R. Co. of California (Western Division)"],
    ("12 Stat. 489", "Sioux City & Pacific R.R. Co."): ["Sioux City and Pacific R.R. Co."],
    ("12 Stat. 772", "Leavenworth, Lawrence & Galveston R.R. Co."): ["Leavenworth, Lawrence and Galveston R.R. Co."],
    ("12 Stat. 772", "Atchison, Topeka & Santa Fe R.R. Co."): ["Atchison and Topeka R.R. Co. (Atchison, Topeka and Santa Fe)"],
    ("12 Stat. 772", "Union Pacific R.R. Co., Southern Branch"): [
        "Missouri, Kansas and Texas Ry. Co. (Neosho valley branch, assigned by the Atchison, Topeka and Santa Fe)"],
    ("13 Stat. 64", "Lake Superior & Mississippi R.R. Co."): ["Lake Superior and Mississippi R.R. Co."],
    ("13 Stat. 72", "Sioux City & St. Paul R.R. Co."): ["Sioux City and St. Paul R.R. Co."],
    ("13 Stat. 356", "Burlington & Missouri River R.R. Co."): ["Burlington and Missouri River R.R. Co. in Nebraska"],
    ("13 Stat. 365", "Northern Pacific R.R. Co."): ["Northern Pacific R.R. Co."],
    ("14 Stat. 210", "St. Joseph & Denver City R.R. Co."): ["St. Joseph and Denver City R.R. Co."],
    ("14 Stat. 239", "Oregon Central R.R. Co."): ["Oregon Central R.R. Co. (east side; later Oregon and California R.R. Co.)"],
    ("14 Stat. 289", "Union Pacific R.R. Co., Southern Branch"): [
        "Union Pacific R.R. Co., Southern Branch (Missouri, Kansas and Texas Ry. Co.)"],
    ("14 Stat. 292", "Atlantic & Pacific R.R. Co. (Missouri and Central divisions)"): ["Atlantic and Pacific R.R. Co."],
    ("14 Stat. 292", "Atlantic & Pacific R.R. Co. (Western division)"): ["Atlantic and Pacific R.R. Co."],
    ("14 Stat. 292", "Southern Pacific R.R. Co."): ["Southern Pacific R.R. Co. (sec. 18)"],
    ("16 Stat. 94", "Oregon Central R.R. Co."): ["Oregon Central R.R. Co. (west side)"],
    ("16 Stat. 573", "Southern Pacific R.R. Co."): ["Southern Pacific R.R. Co. (sec. 23)"],
    ("16 Stat. 573", "Texas Pacific R.R. Co."): ["Texas Pacific R.R. Co."],
}

cairo_fulton_names = ["St. Louis, Iron Mountain and Southern R.R. Co. (Cairo and Fulton R.R. Co.)",
                      "Memphis and Little Rock R.R. Co. (and Cairo and Fulton R.R. Co.)"]
florida_names = ["Florida R.R. Co. (later Atlantic, Gulf and West India Transit Co.; Florida Ry. and Navigation Co.)",
                 "Atlantic, Gulf and West India Transit Co. (successor to the Florida R.R. Co.), Waldo to Tampa"]
state_grant_names = {
    ("10 Stat. 8", "Hannibal & St. Joseph R.R. Co."): ["Hannibal and St. Joseph R.R. Co."],
    ("10 Stat. 155", "Cairo & Fulton R.R. Co. of Missouri"): cairo_fulton_names,
    ("10 Stat. 155", "Cairo & Fulton R.R. Co. of Arkansas"): cairo_fulton_names,
    ("10 Stat. 155", "St. Louis, Iron Mountain & Southern R.R. Co. of Missouri"): cairo_fulton_names[:1],
    ("10 Stat. 155", "St. Louis, Iron Mountain & Southern R.R. Co. of Arkansas"): cairo_fulton_names[:1],
    ("10 Stat. 155", "Memphis & Little Rock R.R. Co."): cairo_fulton_names[1:],
    ("11 Stat. 9", "Dubuque & Pacific R.R. Co."): ["Dubuque and Pacific R.R. Co. (later Iowa Falls and Sioux City R.R. Co.)"],
    ("11 Stat. 9", "Iowa Central Air Line R.R. Co."): ["Iowa Central Air Line R.R. Co. (later Cedar Rapids and Missouri River R.R. Co.)"],
    ("11 Stat. 9", "Cedar Rapids & Missouri River R.R. Co."): ["Iowa Central Air Line R.R. Co. (later Cedar Rapids and Missouri River R.R. Co.)"],
    ("11 Stat. 9", "Mississippi & Missouri R.R. Co."): ["Mississippi and Missouri R.R. Co. (later Chicago, Rock Island and Pacific R.R. Co.)"],
    ("11 Stat. 15", "Florida R.R. Co."): florida_names,
    ("11 Stat. 15", "Atlantic, Gulf & West India Transit Co."): florida_names,
    ("11 Stat. 15", "Florida Ry. & Navigation Co."): florida_names[:1],
    ("11 Stat. 15", "Florida Central & Peninsular R.R. Co."): ["Florida Central and Peninsular R.R. Co."],
    ("11 Stat. 17", "Alabama & Chattanooga R.R. Co."): ["Alabama and Chattanooga R.R. Co. (Wills Valley R.R. Co.; North East and South West Alabama R.R. Co.)", "Alabama and Chattanooga R.R. Co. and Tennessee and Coosa R.R. Co."],
    ("11 Stat. 17", "Wills Valley R.R. Co."): ["Alabama and Chattanooga R.R. Co. (Wills Valley R.R. Co.; North East and South West Alabama R.R. Co.)"],
    ("11 Stat. 17", "North East & South West Alabama R.R. Co."): ["Alabama and Chattanooga R.R. Co. (Wills Valley R.R. Co.; North East and South West Alabama R.R. Co.)"],
    ("11 Stat. 17", "Tennessee & Coosa R.R. Co."): ["Alabama and Chattanooga R.R. Co. and Tennessee and Coosa R.R. Co."],
    ("11 Stat. 17", "Mobile & Girard R.R. Co."): ["Mobile and Girard R.R. Co."],
    ("11 Stat. 17", "South & North Alabama R.R. Co."): ["South and North Alabama R.R. Co."],
    ("11 Stat. 17", "Coosa and Chattooga R.R. Co."): ["Coosa and Chattooga R.R. Co."],
    ("11 Stat. 18", "New Orleans, Opelousas & Great Western R.R. Co."): ["New Orleans, Opelousas and Great Western R.R. Co."],
    ("11 Stat. 30", "Gulf & Ship Island R.R. Co."): ["Gulf and Ship Island R.R. Co."],
    ("11 Stat. 30", "Vicksburg & Meridian R.R. Co."): ["Vicksburg and Meridian R.R. Co."],
    ("11 Stat. 20", "La Crosse & Milwaukee R.R. Co."): ["La Crosse and Milwaukee R.R. Co."],
    ("11 Stat. 20", "St. Croix & Lake Superior R.R. Co."): ["St. Croix and Lake Superior R.R. Co."],
    ("13 Stat. 66", "St. Croix and Lake Superior R.R. Co. (Bayfield branch and Tomah to Hudson)"): ["St. Croix and Lake Superior R.R. Co. (later Chicago, St. Paul, Minneapolis and Omaha Ry. Co.)"],
    ("13 Stat. 66", "Portage, Winnebago & Superior R.R. Co."): ["Portage, Winnebago and Superior R.R. Co. (later Wisconsin Central R.R. Co.)"],
    ("11 Stat. 21", "Amboy, Lansing & Traverse Bay R.R. Co."): ["Amboy, Lansing and Traverse Bay R.R. Co. (later Jackson, Lansing and Saginaw R.R. Co.)"],
    ("11 Stat. 21", "Jackson, Lansing & Saginaw R.R. Co."): ["Amboy, Lansing and Traverse Bay R.R. Co. (later Jackson, Lansing and Saginaw R.R. Co.)"],
    ("11 Stat. 21", "Marquette & Ontonagon Ry. Co."): ["Marquette and Ontonagon R.R. Co."],
    ("11 Stat. 21", "Ontonagon & State Line R.R. Co."): ["Ontonagon and State Line R.R. Co."],
    ("11 Stat. 21", "Houghton and Ontonagon R.R. Co."): ["Houghton and Ontonagon R.R. Co."],
    ("11 Stat. 195", "Southern Minnesota R.R. Co."): ["Southern Minnesota R.R. Co."],
    ("11 Stat. 195", "St. Paul & Sioux City R.R. Co."): ["St. Paul and Sioux City R.R. Co."],
    ("13 Stat. 72", "St. Paul and Sioux City R.R. Co. (Minnesota grant, 13 Stat. 74)"): ["St. Paul and Sioux City R.R. Co. (Minnesota, 13 Stat. 74)"],
    ("13 Stat. 72", "McGregor & Sioux City Ry. Co."): ["McGregor and Sioux City Ry. Co."],
    ("13 Stat. 72", "Chicago, Milwaukee & St. Paul Ry. Co."): ["Chicago, Milwaukee and St. Paul Ry. Co. (McGregor line)"],
    ("14 Stat. 87", "Hastings & Dakota Ry. Co."): ["Hastings and Dakota Ry. Co."],
    ("14 Stat. 87", "Southern Minnesota R.R. Co."): ["Southern Minnesota Railway Extension Co."],
    ("14 Stat. 236", "Kansas and Neosho Valley R.R. Co."): ["Kansas and Neosho Valley R.R. Co.", "Missouri, Kansas and Texas Ry. Co. (as stated in the decision)"],
    ("14 Stat. 239", "California & Oregon R.R. Co."): ["California and Oregon R.R. Co."],
    ("16 Stat. 573", "New Orleans Pacific Ry. Co."): ["New Orleans Pacific Ry. Co. (assignee of the New Orleans, Baton Rouge and Vicksburg R.R. Co.)"],
    ("16 Stat. 573", "New Orleans, Baton Rouge & Vicksburg R.R. Co."): ["New Orleans, Baton Rouge and Vicksburg R.R. Co."],
}
for key, names in state_grant_names.items():
    dates_grantees_by_road[key] = dates_grantees_by_road.get(key, []) + names
dates_grantees_by_road[("11 Stat. 195", "St. Paul & Pacific R.R. Co.")].append("St. Paul and Pacific R.R. Co. (Minnesota and Pacific R.R. Co.)")
dates_grantees_by_road[("14 Stat. 239", "Oregon Central R.R. Co.")] += ["Oregon and California R.R. Co. (Oregon Central R.R. Co., east side)", "Oregon and California R.R. Co."]
search_log = pd.read_csv(grants / "grant_location_dates_search_log.csv")
logged_roads = set(zip(search_log["citation"], search_log["dudgeon_company"]))

searched_without_rows = {
    ("12 Stat. 489", "Central Branch Union Pacific R.R. Co. (Assignee of Hannibal & St. Joseph R.R. Co. of Missouri)"):
        "grant_location_dates_not_found.csv: Central Branch, all events not found",
    ("14 Stat. 239", "California & Oregon R.R. Co."):
        "grant_location_dates_not_found.csv: California and Oregon, all events not found",
}

found_not_entered = {
    ("13 Stat. 365", "Northern Pacific R.R. Co.", "definite_location_map"):
        "Cascade branch definite location 1884-12-06 per 188 U.S. 108; map of definite location filed May 1884 per 87 F. 648; segments not retrieved",
    ("14 Stat. 292", "Southern Pacific R.R. Co.", "definite_location_map"):
        "definite location recited only in an unidentified brief",
    ("14 Stat. 292", "Southern Pacific R.R. Co.", "withdrawal_order"):
        "withdrawal of 1867-03-19 recited only in an unidentified brief",
    ("16 Stat. 573", "Southern Pacific R.R. Co.", "definite_location_map"):
        "plat of definite location 1873-08-12 per 46 F. 683; segment not retrieved",
}

language_terms = language.groupby("citation")["event_language"].apply(lambda terms: sorted(set(terms)))
act_terms_for_event = {
    "general_route_map": {"general_route_map"},
    "withdrawal_order": {"withdrawal"},
    "definite_location_map": {"definite_location", "map_of_survey"},
}

reconciled_pairs = {}
reconciliation_path = grants / "grant_location_dates_gap_review.csv"
if reconciliation_path.exists():
    reconciliation = pd.read_csv(reconciliation_path, dtype=str).fillna("")
    for item in reconciliation.to_dict("records"):
        reconciled_pairs[(item["citation"], item["company"])] = item

events = ["general_route_map", "withdrawal_order", "definite_location_map", "acceptance_of_map"]
output_rows = []
for road in roads.itertuples():
    key = (road.citation, road.railroad_original_company)
    dates_grantees = dates_grantees_by_road.get(key, [])
    road_dates = dates[(dates["citation"] == road.citation) & (dates["grantee"].isin(dates_grantees))]
    reconciliation = reconciled_pairs.get(key, {})
    if reconciliation:
        row_numbers = [int(value.strip()) for value in reconciliation["matching_csv_rows"].split(";") if value.strip()]
        road_dates = dates.iloc[[number - 2 for number in row_numbers]]
        if row_numbers:
            grantees = "; ".join(dict.fromkeys(road_dates["grantee"]))
            events_and_dates = "; ".join(
                f"row {number}: {dates.iloc[number - 2]['event']} "
                f"{dates.iloc[number - 2]['event_date'] if pd.notna(dates.iloc[number - 2]['event_date']) else dates.iloc[number - 2]['event_year']}"
                for number in row_numbers
            )
            if not (road_dates["citation"] == road.citation).all() or grantees != reconciliation["matching_grantees"] or events_and_dates != reconciliation["matching_events_and_dates"]:
                raise ValueError(f"Reconciliation references changed for {key}; refresh grant_location_dates_gap_review.csv")
        dates_grantees = list(dict.fromkeys(road_dates["grantee"]))
    act_terms = language_terms.get(road.citation, [])
    for event in events:
        event_rows = road_dates[road_dates["event"] == event]
        dated_rows = event_rows[event_rows["event_year"].notna() & ~event_rows["event_year"].isin(["", "not found"])]
        required_terms = act_terms_for_event.get(event, set())
        act_language_for_event = "; ".join(term for term in act_terms if term in required_terms)
        not_entered = found_not_entered.get((road.citation, road.railroad_original_company, event), "")
        if len(dated_rows) and (dated_rows["source_type"] != "secondary").any():
            status = "found"
        elif len(dated_rows):
            status = "found, secondary source only"
        elif not_entered:
            status = "found, not entered"
        elif len(event_rows):
            status = "filing recited, date not found"
        elif event != "acceptance_of_map" and not act_language_for_event:
            status = "not used by act"
        elif len(road_dates):
            status = "searched, not found"
        elif key in searched_without_rows or key in logged_roads:
            status = "searched, not found"
        else:
            status = "not searched"
        if event == "acceptance_of_map" and status in ("searched, not found", "not searched"):
            continue

        if status == "searched, not found" and key in searched_without_rows:
            basis = searched_without_rows[key]
        elif status == "searched, not found" and key in logged_roads:
            basis = "grant_location_dates_search_log.csv (Caselaw Access Project and Land Decisions vols. 1-53)"
        elif status == "searched, not found":
            basis = "other events for this road are in grant_location_dates.csv; this event is not"
        elif status == "not used by act":
            basis = "grant_act_location_language.csv records no language for this event in the act"
        elif status == "not searched":
            basis = "no rows and no search recorded in grant_location_dates_not_found.csv or the session report"
        else:
            basis = "grant_location_dates.csv"
        output_rows.append({
            "act_date": road.original_act,
            "citation": road.citation,
            "state": road.state if isinstance(road.state, str) else "",
            "dudgeon_row": road.dudgeon_row,
            "dudgeon_company": road.railroad_original_company,
            "present_company_1938": road.present_company_1938 if isinstance(road.present_company_1938, str) else "",
            "grantee_names_in_dates_file": "; ".join(dates_grantees),
            "event": event,
            "act_language_for_event": act_language_for_event,
            "status": status,
            "event_years": "; ".join(sorted(set(dated_rows["event_year"].astype(str)))),
            "rows_in_dates_file": len(event_rows),
            "found_not_entered": not_entered,
            "status_basis": basis,
            "pair_reconciliation_status": reconciliation.get("status", ""),
            "reconciliation_note": reconciliation.get("finding", ""),
            "matching_csv_rows": "; ".join(str(index + 2) for index in event_rows.index),
            "relationship_source": reconciliation.get("relationship_source", ""),
            "relationship_source_url": reconciliation.get("source_url", ""),
        })

coverage = pd.DataFrame(output_rows)
coverage.to_csv(grants / "grant_location_dates_coverage.csv", index=False)
print(coverage.shape)
print(coverage.groupby(["event", "status"]).size().unstack(fill_value=0).to_string())
road_status = coverage.groupby(["citation", "dudgeon_company"])["status"].apply(lambda statuses: "not searched" if set(statuses) <= {"not searched", "not used by act"} else "searched")
print(road_status.value_counts().to_string())
