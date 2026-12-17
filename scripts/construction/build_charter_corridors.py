import sys
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, LineString
from shapely.ops import nearest_points, linemerge, unary_union

project = sys.argv[1]
gnis = pd.read_pickle(sys.argv[2])
gnis = gnis.drop_duplicates("FEATURE_ID").set_index("FEATURE_ID")
states = gpd.read_file(f"{project}/data/boundaries/cb_2018_us_state_20m.shp").to_crs(4326)
lakes = gpd.read_file(f"{project}/data/natural_earth/ne_10m_lakes.shp").to_crs(4326)
rivers = gpd.read_file(f"{project}/data/natural_earth/ne_10m_rivers_lake_centerlines.shp").to_crs(4326)

def state(abbr):
    return states.loc[states.STUSPS == abbr, "geometry"].iloc[0]

def gnis_point(feature_id, use_source=False):
    row = gnis.loc[str(feature_id)]
    if use_source:
        return Point(float(row.SOURCE_LONG_DEC), float(row.SOURCE_LAT_DEC))
    return Point(float(row.PRIM_LONG_DEC), float(row.PRIM_LAT_DEC))

def toward_boundary(origin, target, abbr):
    crossing = LineString([origin, target]).intersection(state(abbr).boundary)
    candidates = [crossing] if crossing.geom_type == "Point" else list(crossing.geoms)
    return min(candidates, key=origin.distance)

def due(origin, direction, abbr, reach=15):
    dx, dy = {"west": (-reach, 0), "north": (0, reach)}[direction]
    return toward_boundary(origin, Point(origin.x + dx, origin.y + dy), abbr)

def shared_boundary_nearest(point, first, second):
    border = state(first).boundary.intersection(state(second).boundary)
    return nearest_points(border, point)[0]

def latitude_on_west_boundary(latitude, abbr):
    polygon = state(abbr)
    line = LineString([(polygon.bounds[0] - 1, latitude), (polygon.bounds[2] + 1, latitude)])
    crossing = line.intersection(polygon.boundary)
    points = [crossing] if crossing.geom_type == "Point" else list(crossing.geoms)
    return min(points, key=lambda p: p.x)

superior = lakes.loc[lakes.name == "Lake Superior", "geometry"].iloc[0]
lake_superior_west_end = min((Point(c) for g in getattr(superior, "geoms", [superior]) for c in g.exterior.coords), key=lambda p: p.x)
colorado = unary_union(rivers.loc[rivers.name == "Colorado", "geometry"])
colorado_at_35 = colorado.intersection(LineString([(-116, 35), (-112, 35)]))
colorado_at_35 = colorado_at_35 if colorado_at_35.geom_type == "Point" else list(colorado_at_35.geoms)[0]
california_arizona = state("CA").boundary.intersection(state("AZ").boundary)
colorado_se_california = min((Point(c) for g in getattr(california_arizona, "geoms", [california_arizona]) for c in g.coords), key=lambda p: p.y)
P = {}
def add(key, geometry, method, source):
    P[key] = dict(geometry=geometry, method=method, source=source)

for key, feature_id in {"la_salle": 426997, "ohio_mouth": 425264, "chicago": 423587, "galena": 408846, "dubuque": 456040, "mobile": 155153,
    "hannibal": 735640, "st_joseph_mo": 730205, "little_rock": 83350, "fulton": 49291, "fort_smith": 76952, "burlington_ia": 454995,
    "platte_mouth": 835915, "davenport": 455799, "iowa_city": 457827, "fort_des_moines": 456684, "council_bluffs": 455672, "lyons_ia": 465526,
    "maquoketa": 458789, "sioux_city": 461653, "tete_des_morts_mouth": 462199, "jacksonville": 295003, "pensacola": 294117,
    "amelia_island": 294302, "tampa": 292005, "cedar_key": 280208, "montgomery": 165344, "guntersville": 157977, "gadsden": 157961,
    "greenwood_la": 535409, "shreveport": 1630015, "monroe_la": 1629977, "vicksburg": 679216, "new_orleans": 1629985, "jackson_ms": 711543,
    "madison": 1581834, "portage_wi": 1571799, "fond_du_lac": 1565098, "little_bay_de_noc": 1620532, "marquette": 631600,
    "ontonagon": 1621113, "amboy_township": 1625836, "hillsdale": 628321, "lansing": 1625035, "grand_rapids": 627105,
    "grand_traverse_bay": 627115, "grand_haven": 627084, "pere_marquette_mouth": 1621211, "flint": 626170, "port_huron": 1624839,
    "stillwater": 652642, "st_paul": 662851, "st_anthony": 650513, "big_stone_lake": 640135, "bois_de_sioux_mouth": 640348,
    "st_cloud": 650559, "crow_wing": 642507, "minneapolis": 655030, "big_sioux_mouth": 1253923, "winona": 654269, "st_peter": 651004,
    "eufaula": 118051, "atchison": 473516, "st_joseph_mo2": 730205, "leavenworth": 478411, "lawrence": 479145, "ohio_city": 477586,
    "galveston": 1377745, "topeka": 485477, "fort_union": 915784, "houston_mn": 645255, "fillmore_county": 659468, "mower_county": 659495,
    "freeborn_county": 659469, "faribault_county": 659467, "hastings": 644715, "dakota_county": 659464, "scott_county": 659514,
    "carver_county": 659455, "mcleod_county": 659491, "elwood": 473054, "marysville": 472911, "kansas_mouth": 485184, "preston_tx": 1380395,
    "fort_riley": 2512216, "albuquerque": 928679, "portland": 1136645, "astoria": 1117076, "forest_grove": 1162990, "mcminnville": 1163136,
    "marshall_tx": 1340990, "el_paso": 1380946, "san_diego": 1661377, "tehachapi_pass": 254326, "los_angeles": 1662328}.items():
    row = gnis.loc[str(feature_id)]
    add(key, gnis_point(feature_id), "GNIS feature", f"GNIS {feature_id} {row.FEATURE_NAME} ({row.FEATURE_CLASS}, {row.COUNTY_NAME} Co., {row.STATE_ALPHA})")
add("little_colorado_headwaters", gnis_point(31050, use_source=True), "GNIS stream source point", "GNIS 31050 Little Colorado River, variant name Colorado Chiquito; source coordinates")
add("texas_line_near_fulton", shared_boundary_nearest(P["fulton"]["geometry"], "AR", "TX"), "rule", "nearest point on the Arkansas-Texas boundary to Fulton (cb_2018 state boundaries)")
add("iowa_west_boundary_42n", latitude_on_west_boundary(42.0, "IA"), "rule", "western boundary of Iowa at 42 degrees north (cb_2018)")
add("texas_line_west_of_greenwood", due(P["greenwood_la"]["geometry"], "west", "LA"), "rule", "due west from Greenwood to the Louisiana boundary (cb_2018)")
add("mississippi_line_toward_jackson", toward_boundary(P["new_orleans"]["geometry"], P["jackson_ms"]["geometry"], "LA"), "rule", "Louisiana boundary on the straight line New Orleans to Jackson (cb_2018)")
add("wisconsin_north_line_from_fond_du_lac", due(P["fond_du_lac"]["geometry"], "north", "WI"), "rule", "due north from Fond du Lac to the Wisconsin boundary (cb_2018)")
add("big_stone_sioux_wood_midpoint", LineString([P["big_stone_lake"]["geometry"], P["bois_de_sioux_mouth"]["geometry"]]).interpolate(0.5, normalized=True), "rule", "midpoint between GNIS Big Stone Lake point and Bois de Sioux (Sioux Wood) River mouth; the statute says a point between the foot of Big Stone Lake and the mouth of Sioux Wood River")
add("minnesota_south_line_toward_big_sioux", toward_boundary(P["minneapolis"]["geometry"], P["big_sioux_mouth"]["geometry"], "MN"), "rule", "Minnesota boundary on the straight line Minneapolis to the Big Sioux mouth (cb_2018)")
add("kansas_south_line_toward_galveston", toward_boundary(P["ohio_city"]["geometry"], P["galveston"]["geometry"], "KS"), "rule", "Kansas boundary on the straight line Ohio City to Galveston (cb_2018)")
# a straight line from Topeka toward Fort Union leaves Kansas through the southern, not the western, line, so that endpoint stays unresolved
# add("kansas_west_line_toward_fort_union", toward_boundary(P["topeka"]["geometry"], P["fort_union"]["geometry"], "KS"), "rule", "Kansas boundary on the straight line Topeka to Fort Union (cb_2018)")
add("lake_superior_west_end", lake_superior_west_end, "rule", "westernmost vertex of Lake Superior (Natural Earth 10m lakes)")
add("colorado_river_at_35n", colorado_at_35, "rule", "Colorado River centerline at 35 degrees north (Natural Earth 10m rivers)")
add("colorado_river_se_california", colorado_se_california, "rule", "southern end of the California-Arizona boundary, which follows the Colorado River (cb_2018)")

def nearest_on(line_keys, point_key, key):
    line = LineString([P[k]["geometry"] for k in line_keys])
    add(key, nearest_points(line, P[point_key]["geometry"])[0], "rule", f"nearest point on the {line_keys[0]}-{line_keys[-1]} line to {point_key}; junction unspecified in the statute")

row = gnis.loc["113692"]
add("beards_bluff", gnis_point(113692), "GNIS feature, identification inferred", "GNIS 113692 Beard Cemetery (Cemetery, Marshall Co., AL); the University of Alabama Marshall County cemetery index says the Beard cemetery is also called Beard's Bluff Cemetery, and the Encyclopedia of Alabama lists Beard's Bluff among the county's earliest towns; that GNIS 113692 is that cemetery is inferred from name and county, not confirmed by location")
add("elyton", gnis_point(151759), "GNIS feature", "GNIS 151759 Elyton (Populated Place, Jefferson Co., AL)")
add("willamette_valley_south", gnis_point(1132749, use_source=True), "GNIS valley secondary point", "GNIS 1132749 Willamette Valley, secondary (southern) coordinates")
add("rogue_valley", gnis_point(1134808), "GNIS feature", "GNIS 1134808 Rogue Valley (Valley, Jackson Co., OR)")
add("shasta_valley_north", gnis_point(267232), "GNIS feature", "GNIS 267232 Shasta Valley, primary coordinates")
add("shasta_valley_south", gnis_point(267232, use_source=True), "GNIS valley secondary point", "GNIS 267232 Shasta Valley, secondary coordinates")
add("sacramento_valley_north", gnis_point(273387, use_source=True), "GNIS valley secondary point", "GNIS 273387 Sacramento Valley, secondary (northern) coordinates")
add("central_pacific_at_sacramento", gnis_point(1659564), "rule", "GNIS 1659564 Sacramento; the 1862 act (sec. 9) allows the Central Pacific to begin at the navigable waters of the Sacramento River, and the 1866 act's junction is a point on the Central Pacific in the Sacramento valley that the statute leaves to the company")
kansas = state("KS").boundary
kansas_west = LineString([(x, y) for x, y in kansas.coords if abs(x - min(c[0] for c in kansas.coords)) < 0.02]) if kansas.geom_type == "LineString" else None
west_edge_x = state("KS").bounds[0]
west_line = state("KS").boundary.intersection(LineString([(west_edge_x - 0.01, 36), (west_edge_x - 0.01, 41)]).buffer(0.03))
add("kansas_west_line_nearest_fort_union", nearest_points(west_line, P["fort_union"]["geometry"])[0], "rule", "point on the western line of Kansas nearest Fort Union; the statute runs the road to the western line in the direction of Fort Union and Santa Fe, and a straight line toward Fort Union never reaches that line (cb_2018)")

nearest_on(["la_salle", "ohio_mouth"], "chicago", "ic_junction_chicago")
nearest_on(["la_salle", "ohio_mouth"], "galena", "ic_junction_galena")
nearest_on(["dubuque", "sioux_city"], "tete_des_morts_mouth", "tete_des_morts_junction")
nearest_on(["amelia_island", "tampa"], "cedar_key", "cedar_key_junction")

roads = [
    ("1850-09-20", "9 Stat. 466", "Illinois Central main line", ["la_salle", "ohio_mouth"], 6),
    ("1850-09-20", "9 Stat. 466", "Illinois Central Chicago branch", ["ic_junction_chicago", "chicago"], 6),
    ("1850-09-20", "9 Stat. 466", "Illinois Central Galena branch", ["ic_junction_galena", "galena", "dubuque"], 6),
    ("1850-09-20", "9 Stat. 466", "Mobile and Ohio", ["mobile", "ohio_mouth"], 6),
    ("1852-06-10", "10 Stat. 8", "Hannibal and St. Joseph", ["hannibal", "st_joseph_mo"], 6),
    ("1853-02-09", "10 Stat. 155", "Mississippi opposite the Ohio to Texas line near Fulton", ["ohio_mouth", "little_rock", "texas_line_near_fulton"], 6),
    ("1853-02-09", "10 Stat. 155", "Little Rock to Fort Smith", ["little_rock", "fort_smith"], 6),
    ("1856-05-15", "11 Stat. 9", "Burlington to the Missouri near the Platte", ["burlington_ia", "platte_mouth"], 6),
    ("1856-05-15", "11 Stat. 9", "Davenport to Council Bluffs", ["davenport", "iowa_city", "fort_des_moines", "council_bluffs"], 6),
    ("1856-05-15", "11 Stat. 9", "Lyons to the Missouri on the 42nd parallel", ["lyons_ia", "maquoketa", "iowa_west_boundary_42n"], 6),
    ("1856-05-15", "11 Stat. 9", "Dubuque to Sioux City", ["dubuque", "sioux_city"], 6),
    ("1856-05-15", "11 Stat. 9", "Tete des Morts branch", ["tete_des_morts_mouth", "tete_des_morts_junction"], 6),
    ("1856-05-17", "11 Stat. 15", "Jacksonville to Pensacola", ["jacksonville", "pensacola"], 6),
    ("1856-05-17", "11 Stat. 15", "Amelia Island to Tampa Bay", ["amelia_island", "tampa"], 6),
    ("1856-05-17", "11 Stat. 15", "Cedar Key branch", ["cedar_key_junction", "cedar_key"], 6),
    ("1856-05-17", "11 Stat. 15", "Pensacola to Montgomery", ["pensacola", "montgomery"], 6),
    ("1856-06-03", "11 Stat. 17", "Gunter's Landing to Gadsden", ["guntersville", "gadsden"], 6),
    ("1856-06-03", "11 Stat. 18", "Texas line to Vicksburg", ["texas_line_west_of_greenwood", "greenwood_la", "shreveport", "monroe_la", "vicksburg"], 6),
    ("1856-06-03", "11 Stat. 18", "New Orleans toward Jackson", ["new_orleans", "mississippi_line_toward_jackson"], 6),
    ("1856-06-03", "11 Stat. 20", "Madison to Portage", ["madison", "portage_wi"], 6),
    ("1856-06-03", "11 Stat. 20", "Fond du Lac north to the State line", ["fond_du_lac", "wisconsin_north_line_from_fond_du_lac"], 6),
    ("1856-06-03", "11 Stat. 21", "Little Bay de Noquet to Ontonagon", ["little_bay_de_noc", "marquette", "ontonagon"], 6),
    ("1856-06-03", "11 Stat. 21", "Amboy to Traverse Bay", ["amboy_township", "hillsdale", "lansing", "grand_traverse_bay"], 6),
    ("1856-06-03", "11 Stat. 21", "Grand Rapids to Traverse Bay", ["grand_rapids", "grand_traverse_bay"], 6),
    ("1856-06-03", "11 Stat. 21", "Grand Haven to Port Huron", ["grand_haven", "flint", "port_huron"], 6),
    ("1856-06-03", "11 Stat. 21", "Pere Marquette to Flint", ["pere_marquette_mouth", "flint"], 6),
    ("1857-03-03", "11 Stat. 195", "Stillwater to Big Stone Lake", ["stillwater", "st_paul", "st_anthony", "big_stone_sioux_wood_midpoint"], 6),
    ("1857-03-03", "11 Stat. 195", "Branch via St. Cloud and Crow Wing (named section only)", ["st_cloud", "crow_wing"], 6),
    ("1857-03-03", "11 Stat. 195", "Minneapolis toward the Big Sioux", ["minneapolis", "minnesota_south_line_toward_big_sioux"], 6),
    ("1857-03-03", "11 Stat. 195", "Winona to St. Peter (named section only)", ["winona", "st_peter"], 6),
    ("1857-03-03", "11 Stat. 195", "Eufaula to Montgomery", ["eufaula", "montgomery"], 6),
    ("1862-07-01", "12 Stat. 489", "Hannibal and St. Joseph extension (named section only)", ["st_joseph_mo", "atchison"], 10),
    ("1863-03-03", "12 Stat. 772", "Leavenworth toward Galveston Bay", ["leavenworth", "lawrence", "ohio_city", "kansas_south_line_toward_galveston"], 10),
    ("1863-03-03", "12 Stat. 772", "Atchison via Topeka to the western line toward Fort Union", ["atchison", "topeka", "kansas_west_line_nearest_fort_union"], 10),
    ("1856-06-03", "11 Stat. 17", "Elyton to the Tennessee River at or near Beard's Bluff", ["elyton", "beards_bluff"], 6),
    ("1866-07-25", "14 Stat. 239", "California and Oregon line through the named valleys", ["portland", "willamette_valley_south", "rogue_valley", "shasta_valley_north", "shasta_valley_south", "sacramento_valley_north", "central_pacific_at_sacramento"], 20),
    ("1864-05-05", "13 Stat. 64", "St. Paul to Lake Superior", ["st_paul", "lake_superior_west_end"], 10),
    ("1866-07-04", "14 Stat. 87", "Houston through named counties", ["houston_mn", "fillmore_county", "mower_county", "freeborn_county", "faribault_county"], 10),
    ("1866-07-04", "14 Stat. 87", "Hastings through named counties", ["hastings", "dakota_county", "scott_county", "carver_county", "mcleod_county"], 10),
    ("1866-07-23", "14 Stat. 210", "Elwood via Marysville (named section only)", ["elwood", "marysville"], 10),
    ("1866-07-25", "14 Stat. 236", "Kansas and Neosho Valley to Preston", ["kansas_mouth", "preston_tx"], 20),
    ("1866-07-26", "14 Stat. 289", "Fort Riley to Fort Smith", ["fort_riley", "fort_smith"], 10),
    ("1866-07-27", "14 Stat. 292", "Colorado Chiquito headwaters along the 35th parallel to the Colorado", ["little_colorado_headwaters", "colorado_river_at_35n"], 40),
    ("1870-05-04", "16 Stat. 94", "Portland to Astoria", ["portland", "astoria"], 20),
    ("1870-05-04", "16 Stat. 94", "Forest Grove to McMinnville", ["forest_grove", "mcminnville"], 20),
    ("1871-03-03", "16 Stat. 573", "Texas Pacific in Texas (no federal grant in the State)", ["marshall_tx", "el_paso"], 0),
    ("1871-03-03", "16 Stat. 573", "Texas Pacific through the Territories", ["el_paso", "colorado_river_se_california"], 40),
    ("1871-03-03", "16 Stat. 573", "Texas Pacific in California", ["colorado_river_se_california", "san_diego"], 20),
    ("1871-03-03", "16 Stat. 573 sec. 23", "Southern Pacific branch", ["tehachapi_pass", "los_angeles", "colorado_river_se_california"], 20),
]
add("atchison", P["atchison"]["geometry"], P["atchison"]["method"], P["atchison"]["source"])
lines = gpd.GeoDataFrame([dict(act_date=d, citation=c, road=r, point_sequence=" > ".join(k), miles_each_side=w,
                               rule_points=sum(P[x]["method"] != "GNIS feature" for x in k), geometry=LineString([P[x]["geometry"] for x in k]))
                          for d, c, r, k, w in roads], crs=4326)
points = gpd.GeoDataFrame([dict(point_key=k, method=v["method"], source=v["source"], geometry=v["geometry"]) for k, v in P.items()], crs=4326)
projected = lines.to_crs(5070)
buffers = projected[projected.miles_each_side > 0].copy()
buffers["geometry"] = buffers.buffer(buffers.miles_each_side * 1609.344, cap_style="flat")
buffers = buffers.to_crs(4326)
lines["length_miles"] = (projected.length / 1609.344).round(1)
output = "/tmp/charter_corridors.gpkg"
lines.to_file(output, layer="corridor_lines", driver="GPKG")
buffers.to_file(output, layer="corridor_grant_belts", driver="GPKG")
points.to_file(output, layer="route_points", driver="GPKG")
print(lines[["act_date", "road", "rule_points", "length_miles"]].to_string())
import shutil; shutil.copy(output, f"{project}/data/railroad_grants/charter_corridors.gpkg")
