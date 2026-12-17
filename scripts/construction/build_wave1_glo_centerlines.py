"""Build Wave-1 strictly Atack-independent GLO/statutory centerlines for all 21 specs in grant_widths_spec.csv.

Outputs:
  data/railroad_grants/verified_centerlines.gpkg  (CRS=EPSG:4326, layer='verified_centerlines')

Every route is anchored to documented GLO-located towns, passes, river crossings, and statutory
termini from 1876-1883 GLO maps (David Rumsey 2313.000, 3528.000, 2247.000, 2284.000, 2298.000,
11179.005, 4315.000, 1071.010, 1071.013), LOC 98688749 / 98688586, Paullin Plate 56D, and Supreme
Court / 1915 GLO records in grant_location_dates.csv. Reuses existing NP_1890 (Wallula-Portland)
from forfeited_segments inside charter_corridors_fixed.gpkg.

Designed to be overlaid directly on the Rumsey/LOC GLO maps in QGIS for vertex-level verification,
then fed into scripts/patch_verified_grant_belts.py.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString
from shapely.ops import linemerge

PROJECT = Path(__file__).resolve().parents[2]
GRANTS_DIR = PROJECT / "data/railroad_grants"
CORRIDOR_FILE = GRANTS_DIR / "charter_corridors_fixed.gpkg"
OUT_GPKG = GRANTS_DIR / "verified_centerlines.gpkg"

EQUAL_AREA_EPSG = 5070
STORAGE_EPSG = 4326
METRES_PER_MILE = 1609.344


def extract_np1890_wallula_to_portland(gpkg_path: Path) -> list[tuple[float, float]]:
    """Read existing atack_independent Wallula->Portland line from forfeited_segments (oriented E->W)."""
    gdf = gpd.read_file(gpkg_path, layer="forfeited_segments").to_crs(STORAGE_EPSG)
    geom = gdf.geometry.iloc[0]
    if geom.geom_type == "MultiLineString":
        merged = linemerge(geom)
        if merged.geom_type == "LineString":
            coords = list(merged.coords)
        else:
            coords = [pt for part in merged.geoms for pt in part.coords]
    else:
        coords = list(geom.coords)
    # Orient East (Wallula ~ -118.9) -> West (Portland ~ -122.7)
    if coords[0][0] < coords[-1][0]:
        coords = list(reversed(coords))
    return [(float(x), float(y)) for x, y, *_ in coords]


# Each entry: (road matching grant_widths_spec.csv, alignment_source, source_citation, [(lat, lon), ...])
ROUTES: list[tuple[str, str, str, list[tuple[float, float]]]] = [
    (
        "Union Pacific: Iowa point to the 100th meridian to the common terminus",
        "glo_1878_1882_map",
        "12 Stat. 489; 13 Stat. 356; GLO 1878 Sheet 11 (1071.013) & GLO U.S. 1882 (4315.000)",
        [
            (41.2565, -95.9345),  # Omaha / Council Bluffs (EO Mar 7 1864)
            (41.4333, -96.4981),  # Fremont
            (41.4297, -97.3684),  # Columbus
            (40.9264, -98.3420),  # Grand Island
            (40.6995, -99.0815),  # Kearney
            (40.8569, -99.9851),  # Cozad / 100th Meridian
            (41.1239, -100.7654), # North Platte
            (40.9883, -102.2644), # Julesburg, CO
            (41.1428, -102.9780), # Sidney, NE
            (41.1400, -104.8202), # Cheyenne, WY
            (41.1236, -105.3189), # Sherman Summit
            (41.3114, -105.5911), # Laramie
            (41.8964, -106.2050), # Medicine Bow
            (41.7911, -107.2387), # Rawlins
            (41.5875, -109.2029), # Rock Springs
            (41.5286, -109.4662), # Green River
            (41.5944, -109.9690), # Granger
            (41.2683, -110.9632), # Evanston
            (40.9744, -111.4419), # Echo, UT
            (41.2230, -111.9738), # Ogden (16 Stat. 56)
            (41.5102, -112.0155), # Brigham City
            (41.5508, -112.1105), # Corinne
            (41.6186, -112.5480), # Promontory Summit
        ],
    ),
    (
        "Central Pacific: Sacramento to the common terminus",
        "glo_1878_1882_map",
        "12 Stat. 489; 13 Stat. 356; 142 U.S. 241; GLO U.S. 1882 (4315.000)",
        [
            (38.5816, -121.4944), # Sacramento
            (38.7521, -121.2880), # Roseville
            (38.8966, -121.0769), # Auburn
            (39.1007, -120.9533), # Colfax
            (39.3280, -120.1833), # Truckee / Donner Pass
            (39.5296, -119.8138), # Reno, NV
            (39.6335, -119.2852), # Wadsworth
            (40.1794, -118.4735), # Lovelock
            (40.9730, -117.7357), # Winnemucca
            (40.6421, -116.9342), # Battle Mountain
            (40.7138, -116.1037), # Carlin
            (40.8324, -115.7631), # Elko
            (41.1116, -114.9642), # Wells
            (41.2624, -114.1931), # Montello
            (41.3455, -113.9039), # Lucin, UT (north shore route, pre-1904 cutoff)
            (41.7485, -113.1097), # Kelton
            (41.6186, -112.5480), # Promontory Summit
            (41.2230, -111.9738), # Ogden
        ],
    ),
    (
        "Central Pacific Western Division (Western Pacific): Sacramento to San Jose",
        "glo_1882_map",
        "12 Stat. 489; 13 Stat. 356; 30 F. 147 (def. loc. Feb 1 1870); GLO U.S. 1882 (4315.000)",
        [
            (38.5816, -121.4944), # Sacramento
            (38.2546, -121.2999), # Galt
            (37.9577, -121.2908), # Stockton
            (37.7397, -121.4252), # Tracy
            (37.7455, -121.6580), # Altamont Pass
            (37.6819, -121.7680), # Livermore
            (37.5777, -121.9775), # Niles / Fremont
            (37.3382, -121.8863), # San Jose
        ],
    ),
    (
        "Kansas Pacific (UP Eastern Division): Kansas City via Smoky Hill to Denver",
        "glo_ks_1876_and_1878_atlas",
        "12 Stat. 489; 14 Stat. 79 (1866); 97 U.S. 491; 148 U.S. 562; GLO KS 1876 (11179.005)",
        [
            (39.1141, -94.6275),  # Wyandotte / Kansas City
            (38.9717, -95.2353),  # Lawrence
            (39.0473, -95.6752),  # Topeka
            (39.2022, -96.3042),  # Wamego
            (39.1836, -96.5717),  # Manhattan
            (39.0286, -96.8314),  # Junction City / Fort Riley
            (38.9172, -97.2139),  # Abilene
            (38.8403, -97.6114),  # Salina
            (38.7306, -98.2281),  # Ellsworth
            (38.8792, -99.3268),  # Hays
            (39.0236, -99.8821),  # WaKeeney
            (39.1286, -100.8557), # Oakley
            (38.8958, -101.7510), # Sharon Springs
            (38.7611, -102.7894), # Kit Carson, CO
            (39.1361, -103.4700), # Hugo
            (39.2639, -103.6922), # Limon
            (39.7114, -104.2277), # Byers
            (39.7392, -104.9903), # Denver
        ],
    ),
    (
        "Denver Pacific: Denver to Cheyenne",
        "glo_1878_atlas",
        "15 Stat. 324 (1869); 148 U.S. 562 (def. loc. Aug 21 1869); GLO 1878 Sheet 11 (1071.013)",
        [
            (39.7392, -104.9903), # Denver
            (39.9853, -104.8206), # Brighton
            (40.4233, -104.7091), # Greeley
            (40.6355, -104.7552), # Pierce
            (40.8961, -104.8755), # Carr
            (41.1400, -104.8202), # Cheyenne
        ],
    ),
    (
        "Sioux City branch",
        "glo_1878_atlas",
        "12 Stat. 489 sec. 14; 13 Stat. 356 sec. 17; 22 F. Cas. 231; GLO 1878 Sheet 11 (1071.013)",
        [
            (42.4963, -96.4049),  # Sioux City, IA
            (42.0278, -96.0964),  # Onawa
            (41.5564, -95.8933),  # Missouri Valley
            (41.5444, -96.1250),  # Blair, NE
            (41.4333, -96.4981),  # Fremont, NE
        ],
    ),
    (
        "Burlington and Missouri River in Nebraska",
        "glo_1878_atlas",
        "13 Stat. 356 sec. 18; 13 F. 103 (def. loc. June 1865); GLO 1878 Sheet 11 (1071.013)",
        [
            (41.0111, -95.8828),  # Plattsmouth
            (41.0394, -96.3686),  # Ashland
            (40.8136, -96.7026),  # Lincoln
            (40.6272, -96.9614),  # Crete
            (40.6361, -97.5867),  # Fairmont
            (40.6056, -97.8589),  # Sutton
            (40.5861, -98.3892),  # Hastings
            (40.6231, -98.6592),  # Kenesaw
            (40.6995, -99.0815),  # Kearney Junction
        ],
    ),
    (
        "Northern Pacific main line",
        "glo_1882_83_territorial_and_loc_98688749",
        "13 Stat. 365; 119 U.S. 55; 166 U.S. 620; 177 U.S. 421; GLO MT 2313.000, ID 2247.000, WA 3528.000, Dak 2284.000; LOC 98688749",
        [
            (46.5925, -90.8838),  # Ashland, WI (fixed Aug 2 1884, 177 U.S. 421)
            (46.7208, -92.1041),  # Superior / Duluth
            (46.6655, -92.4232),  # Thomson Junction / Carlton
            (46.3580, -94.2008),  # Brainerd
            (46.4408, -95.1361),  # Wadena
            (46.8172, -95.8453),  # Detroit Lakes
            (46.8772, -96.7898),  # Moorhead / Fargo
            (46.9233, -98.0032),  # Valley City
            (46.9105, -98.7084),  # Jamestown
            (46.8083, -100.7837), # Bismarck / Mandan (def. loc. May 26 1873)
            (46.8792, -102.7896), # Dickinson
            (46.9139, -103.5244), # Medora
            (46.9181, -104.0044), # Beach
            (47.1053, -104.7125), # Glendive, MT
            (46.4083, -105.8406), # Miles City (Yellowstone)
            (46.2664, -106.6778), # Forsyth
            (45.7833, -108.5007), # Billings
            (45.6358, -109.2524), # Columbus
            (45.6624, -110.5610), # Livingston
            (45.6616, -110.8013), # Bozeman Pass
            (45.6770, -111.0429), # Bozeman
            (45.8847, -111.4250), # Logan / Three Forks
            (46.5891, -112.0391), # Helena (def. loc. July 6 1882, 166 U.S. 620)
            (46.6383, -112.3131), # Mullan Pass
            (46.5247, -112.8114), # Garrison
            (46.6674, -113.1476), # Drummond
            (46.8721, -113.9940), # Missoula
            (47.3863, -114.7975), # Paradise (Clark Fork)
            (47.5949, -115.3449), # Thompson Falls
            (47.9949, -115.7810), # Noxon
            (48.2766, -116.5535), # Sandpoint / Lake Pend d'Oreille, ID
            (47.8127, -116.8963), # Rathdrum
            (47.6588, -117.4260), # Spokane, WA
            (47.4874, -117.5758), # Cheney
            (47.3007, -117.9752), # Sprague
            (47.1276, -118.3802), # Ritzville
            (46.6632, -118.8611), # Connell
            (46.2396, -119.1006), # Pasco / Ainsworth
            (46.0854, -118.9050), # Wallula (joins Columbia River route)
        ],
    ),
    # Northern Pacific Columbia River route is assembled dynamically below using NP_1890 + Kalama-Tacoma
    (
        "Northern Pacific Cascade branch: Lake Pend d'Oreille to Tacoma",
        "glo_wa_id_1883_and_loc_98688749",
        "13 Stat. 365; 16 Stat. 378; 188 U.S. 108 (withdrawal Aug 15 1873); GLO WA 3528.000; LOC 98688749",
        [
            (46.2396, -119.1006), # Pasco / Kennewick (splits from main line)
            (46.2068, -119.7689), # Prosser
            (46.6021, -120.5059), # Yakima
            (46.9965, -120.5478), # Ellensburg
            (47.1954, -120.9393), # Cle Elum
            (47.2837, -121.3512), # Stampede Pass
            (47.3073, -122.2285), # Auburn
            (47.2529, -122.4443), # Tacoma
        ],
    ),
    (
        "Atlantic and Pacific: Albuquerque along the thirty-fifth parallel to the Colorado crossing",
        "loc_98688586_ap_1883",
        "14 Stat. 292; LOC 98688586 (1883 A&P located line & land grant, 2 sheets); GLO AZ 2298.000",
        [
            (35.0844, -106.6504), # Albuquerque
            (34.9081, -106.6939), # Isleta
            (35.0353, -107.3881), # Laguna
            (35.1473, -107.8514), # Grants
            (35.4084, -108.2217), # Thoreau / Continental Divide
            (35.5281, -108.7426), # Gallup
            (35.1895, -109.4337), # Chambers, AZ
            (34.9022, -110.1582), # Holbrook
            (35.0242, -110.6974), # Winslow
            (35.1983, -111.6513), # Flagstaff
            (35.2495, -112.1910), # Williams
            (35.2211, -112.4871), # Ash Fork
            (35.3256, -112.8774), # Seligman
            (35.5294, -113.4255), # Peach Springs
            (35.1894, -114.0530), # Kingman
            (34.8481, -114.6141), # Needles / Colorado River crossing
        ],
    ),
    (
        "Atlantic and Pacific Central Division: Springfield via Canadian River to Albuquerque",
        "paullin_56d_and_glo_1878_sheet10",
        "14 Stat. 292; 165 U.S. 413; H.R. Rep. 1663 (1884); Paullin Plate 56D; GLO 1876 Indian Terr. (11179.014)",
        [
            (37.2090, -93.2923),  # Springfield, MO
            (36.9289, -93.9277),  # Monett / Peirce City
            (36.8689, -94.3680),  # Neosho (def. loc. Dec 10 1870)
            (36.8423, -94.6119),  # Seneca (MO west line)
            (36.6387, -95.1541),  # Vinita, Indian Terr.
            (36.3126, -95.6161),  # Claremore
            (36.1540, -95.9928),  # Tulsa
            (35.9987, -96.1142),  # Sapulpa (end of built track before 1886 forfeiture)
            (35.7478, -96.6556),  # Stroud
            (35.4676, -97.5164),  # Canadian River / Oklahoma City
            (35.5323, -97.9550),  # El Reno
            (35.5156, -98.9670),  # Clinton
            (35.2912, -99.6401),  # Sayre
            (35.2220, -101.8313), # Amarillo (35th parallel panhandle)
            (35.1717, -103.7250), # Tucumcari, NM
            (34.9387, -104.6825), # Santa Rosa
            (35.0844, -106.6504), # Albuquerque
        ],
    ),
    (
        "Atlantic and Pacific California Division: Needles to Pacific Ocean",
        "paullin_56d_and_glo_1882",
        "14 Stat. 292; 146 U.S. 570 (def. loc. Mar/Aug 1872, forfeited 1886); Paullin Plate 56D; GLO 1882 (4315.000)",
        [
            (34.8481, -114.6141), # Needles
            (34.5586, -115.7444), # Amboy
            (34.8958, -117.0173), # Barstow
            (35.0525, -118.1737), # Mojave
            (34.5794, -118.1165), # Palmdale / Soledad Pass
            (34.3917, -118.5426), # Newhall / Santa Clara River
            (34.2746, -119.2290), # San Buenaventura (Ventura)
            (34.4208, -119.6982), # Santa Barbara
            (35.2828, -120.6596), # San Luis Obispo
            (36.6777, -121.6555), # Salinas
            (37.3382, -121.8863), # San Jose
            (37.7749, -122.4194), # San Francisco
        ],
    ),
    (
        "Southern Pacific Main Line: San Francisco via Mojave to Needles",
        "glo_1882_map",
        "14 Stat. 292 sec. 18; 183 U.S. 519 (general route Jan 3 1867); GLO U.S. 1882 (4315.000)",
        [
            (37.7749, -122.4194), # San Francisco
            (37.3382, -121.8863), # San Jose
            (37.0058, -121.5683), # Gilroy
            (36.7378, -119.7871), # Fresno (San Joaquin route)
            (36.2077, -119.3473), # Tulare / Goshen
            (35.3733, -119.0187), # Bakersfield
            (35.1322, -118.4490), # Tehachapi
            (35.0525, -118.1737), # Mojave
            (34.8958, -117.0173), # Barstow
            (34.8481, -114.6141), # Needles
        ],
    ),
    (
        "Atchison via Topeka to the western line toward Fort Union",
        "glo_ks_1876_11179005",
        "12 Stat. 772; 112 U.S. 414; GLO State of Kansas 1876 (11179.005)",
        [
            (39.5631, -95.1216),  # Atchison
            (39.0473, -95.6752),  # Topeka
            (38.4039, -96.1817),  # Emporia (def. loc. Jan 1 1866)
            (38.2439, -96.9264),  # Florence
            (38.0467, -97.3450),  # Newton
            (38.0608, -97.9298),  # Hutchinson
            (38.3645, -98.7648),  # Great Bend (Arkansas River)
            (38.1803, -99.0982),  # Larned
            (37.9228, -99.4134),  # Kinsley
            (37.7528, -100.0171), # Dodge City
            (37.9717, -100.8727), # Garden City
            (37.9806, -101.7524), # Syracuse
            (38.0417, -102.0420), # Coolidge / KS-CO state line
        ],
    ),
    (
        "Winona and St. Peter: Winona to Big Sioux River (Watertown)",
        "glo_1878_sheet8_and_dakota_1882",
        "11 Stat. 195; 13 Stat. 526; GLO 1878 Sheet 8 (1071.010) & GLO Dakota 1882 (2284.000)",
        [
            (44.0499, -91.6393),  # Winona
            (44.0121, -92.4802),  # Rochester
            (44.0839, -93.2260),  # Owatonna
            (44.0777, -93.5074),  # Waseca
            (44.1636, -93.9994),  # Mankato
            (44.3236, -93.9580),  # St. Peter
            (44.3125, -94.4605),  # New Ulm
            (44.2972, -94.7233),  # Sleepy Eye
            (44.2347, -95.6195),  # Tracy
            (44.4469, -95.7884),  # Marshall
            (44.2608, -96.2889),  # Lake Benton
            (44.3114, -96.7984),  # Brookings, SD
            (44.9022, -97.1151),  # Watertown / Lake Kampeska (Big Sioux River)
        ],
    ),
    (
        "St. Paul and Pacific St. Vincent Extension",
        "glo_1878_sheet8",
        "11 Stat. 195; 16 Stat. 588; 139 U.S. 1 (def. loc. Dec 20 1871); GLO 1878 Sheet 8 (1071.010)",
        [
            (45.5579, -94.1632),  # St. Cloud
            (45.7358, -94.9522),  # Sauk Centre
            (45.8852, -95.3775),  # Alexandria
            (46.2830, -96.0776),  # Fergus Falls / Otter Tail
            (46.6530, -96.4209),  # Barnesville
            (46.8736, -96.5787),  # Glyndon
            (47.2997, -96.5153),  # Ada
            (47.7741, -96.6081),  # Crookston
            (48.1969, -96.7709),  # Warren
            (48.7744, -96.9464),  # Hallock
            (48.9722, -97.2248),  # St. Vincent / Canadian Border
        ],
    ),
    (
        "Hastings and Dakota: Hastings to Big Stone Lake",
        "glo_1878_sheet8",
        "14 Stat. 87; 6 L.D. 293 (def. loc. June 26 1867); GLO 1878 Sheet 8 (1071.010)",
        [
            (44.7433, -92.8524),  # Hastings
            (44.6402, -93.1435),  # Farmington
            (44.7975, -93.5272),  # Shakopee
            (44.7894, -93.6022),  # Chaska
            (44.7691, -94.1516),  # Glencoe
            (44.7441, -94.7158),  # Hector
            (44.7764, -94.9897),  # Olivia
            (44.8108, -95.5453),  # Granite Falls
            (44.9480, -95.7239),  # Montevideo
            (45.1997, -96.0195),  # Appleton
            (45.3047, -96.4439),  # Ortonville / Big Stone Lake
        ],
    ),
    (
        "Southern Minnesota: Houston to western line of Minnesota",
        "glo_1878_sheet8",
        "14 Stat. 87; 59 Cong. Rec. 1401 (def. loc. 1866-1871); GLO 1878 Sheet 8 (1071.010)",
        [
            (43.7636, -91.5715),  # Houston
            (43.7205, -91.9768),  # Lanesboro
            (43.6869, -92.3888),  # Spring Valley
            (43.6666, -92.9746),  # Austin
            (43.6480, -93.3683),  # Albert Lea
            (43.7458, -93.7266),  # Wells
            (43.7666, -94.1655),  # Winnebago
            (43.6522, -94.4611),  # Fairmont
            (43.6208, -94.9886),  # Jackson
            (43.8705, -95.5994),  # Fulda
            (44.0005, -96.3175),  # Pipestone
            (44.0005, -96.4530),  # West line of MN
        ],
    ),
    (
        "St. Joseph and Denver City: Elwood via Marysville to Union Pacific junction",
        "glo_1878_sheet11",
        "14 Stat. 210; 114 U.S. 373 (def. loc. Mar 25 1870); GLO KS 1876 (11179.005) & Sheet 11 (1071.013)",
        [
            (39.7503, -94.8727),  # Elwood, KS
            (39.7861, -95.0905),  # Troy
            (39.8525, -95.5358),  # Hiawatha
            (39.8344, -96.0644),  # Seneca
            (39.8414, -96.6472),  # Marysville
            (40.1386, -97.1781),  # Fairbury, NE
            (40.2528, -97.5586),  # Belvidere
            (40.3700, -97.9711),  # Edgar
            (40.4314, -98.1056),  # Fairfield
            (40.5861, -98.3892),  # Hastings
            (40.9264, -98.3420),  # Grand Island (UP junction)
        ],
    ),
    (
        "Central Branch Union Pacific: Atchison 100 miles west",
        "glo_ks_1876_11179005",
        "12 Stat. 489 sec. 13; 13 Stat. 356; S. Rep. 169 (1874); GLO State of Kansas 1876 (11179.005)",
        [
            (39.5631, -95.1216),  # Atchison
            (39.5228, -95.4005),  # Effingham
            (39.5975, -95.7192),  # Netawaka
            (39.7250, -96.1297),  # Centralia
            (39.7058, -96.4181),  # Frankfort
            (39.6822, -96.6595),  # Blue Rapids
            (39.6928, -96.7506),  # Waterville (100-mi grant terminus)
        ],
    ),
]


def main() -> None:
    rows = []

    for road, source, citation, latlon_pts in ROUTES:
        line = LineString([(lon, lat) for lat, lon in latlon_pts])
        length_mi = round(
            gpd.GeoSeries([line], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).length.iloc[0] / METRES_PER_MILE,
            1,
        )
        rows.append({
            "road": road,
            "alignment_source": source,
            "source_citation": citation,
            "atack_independent": True,
            "length_miles": length_mi,
            "geometry": line,
        })

    # Assemble Northern Pacific Columbia River route: existing NP_1890 (Wallula->Portland) + Kalama->Tacoma
    np_columbia_coords = extract_np1890_wallula_to_portland(CORRIDOR_FILE)
    pacific_div_latlon = [
        (45.5152, -122.6784), # Portland
        (46.0084, -122.8445), # Kalama (def. loc. Sept 13 1873, 41 F. 842)
        (46.1468, -122.9084), # Kelso
        (46.6620, -122.9640), # Chehalis
        (46.7162, -122.9543), # Centralia
        (46.8568, -122.8529), # Tenino
        (47.2529, -122.4443), # Tacoma (def. loc. remainder Sept 22 1882, 193 U.S. 1)
    ]
    full_columbia = LineString(np_columbia_coords + [(lon, lat) for lat, lon in pacific_div_latlon])
    col_len = round(
        gpd.GeoSeries([full_columbia], crs=STORAGE_EPSG).to_crs(EQUAL_AREA_EPSG).length.iloc[0] / METRES_PER_MILE,
        1,
    )
    rows.append({
        "road": "Northern Pacific Columbia River route: Wallula to Portland to Tacoma",
        "alignment_source": "glo_wa_1883_and_loc_98688749",
        "source_citation": "13 Stat. 365; 193 U.S. 1; existing NP_1890 forfeited_segments (Wallula-Portland) + Kalama-Tenino-Tacoma (GLO WA 3528.000)",
        "atack_independent": True,
        "length_miles": col_len,
        "geometry": full_columbia,
    })

    gdf = gpd.GeoDataFrame(rows, crs=STORAGE_EPSG)
    gdf.to_file(OUT_GPKG, layer="verified_centerlines", driver="GPKG")
    print(f"Wrote {len(gdf)} Wave-1 centerlines to {OUT_GPKG}\n")
    print(gdf[["road", "length_miles", "alignment_source"]].to_string(index=False))


if __name__ == "__main__":
    main()