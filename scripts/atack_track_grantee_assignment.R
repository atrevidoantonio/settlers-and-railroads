library(tidyverse)
library(sf)
library(igraph)

sf_use_s2(FALSE)

# Directories ####

data_directory <- Sys.getenv(
  "GREAT_SIOUX_NATION_DATA",
  "data"
)
grant_directory <- file.path(data_directory, "railroad_grants")
corridor_file <- file.path(grant_directory, "charter_corridors_fixed.gpkg")
atack_file <- file.path(data_directory, "railroads", "RR1826-1911Modified103123.shp")

map_crs <- st_crs(5070)
meters_per_mile <- 1609.344
node_snap_meters <- 250
search_half_width_miles <- 60
named_search_half_width_miles <- 200
years_to_double_path_cost <- 10
named_grantee_weight <- 0.1

# Grantees ####

# Original grantees from Dudgeon (1962), table 12 (data/railroad_grants/grantee_statute_pairs.csv).
# atack_name_pattern matches the company names Atack gives this route; NA where the route has no named Atack track.
grantee_crosswalk <- tribble(
  ~road, ~grantee, ~atack_name_pattern,
  "Illinois Central main line", "Illinois Central R.R. Co.", "Illinois Central",
  "Illinois Central Chicago branch", "Illinois Central R.R. Co.", "Illinois Central",
  "Illinois Central Galena branch", "Illinois Central R.R. Co.", "Illinois Central",
  "Mobile and Ohio", "Mobile & Ohio R.R. Co.", "Mobile (&|and) Ohio",
  "Hannibal and St. Joseph", "Hannibal & St. Joseph R.R. Co.", "Hannibal",
  "Mississippi opposite the Ohio to Texas line near Fulton", "Cairo & Fulton R.R. Co.; St. Louis, Iron Mountain & Southern R.R. Co.", "Cairo|Iron Mountain",
  "Little Rock to Fort Smith", "Little Rock & Fort Smith Ry. Co.", "Little Rock (&|and) Fort Smith",
  "Burlington to the Missouri near the Platte", "Burlington & Missouri River R.R. Co.", "Burlington (&|and) Missouri",
  "Davenport to Council Bluffs", "Mississippi & Missouri R.R. Co.", "Mississippi (&|and) Missouri",
  "Lyons to the Missouri on the 42nd parallel", "Iowa Central Air Line R.R. Co.; Cedar Rapids & Missouri River R.R. Co.", "Air Line|Cedar Rapids|Chicago, Iowa (&|and) Nebraska",
  "Dubuque to Sioux City", "Dubuque & Pacific R.R. Co.", "Dubuque (&|and) Pacific",
  "Tete des Morts branch", "Dubuque & Pacific R.R. Co.", NA,
  "Jacksonville to Pensacola", "Florida, Atlantic & Gulf Central R.R. Co.; Pensacola & Georgia R.R. Co.", "Florida, Atlantic|Pensacola (&|and) Georgia",
  "Amelia Island to Tampa Bay", "Florida R.R. Co.", "^Florida( R|$)",
  "Cedar Key branch", "Florida R.R. Co.", "^Florida( R|$)",
  "Pensacola to Montgomery", "Alabama & Florida R.R. Co.", "Alabama (&|and) Florida|Florida (&|and) Alabama",
  "Gunter's Landing to Gadsden", "Tennessee & Coosa R.R. Co.", "Tennessee (&|and) Coosa",
  "Texas line to Vicksburg", "Vicksburg, Shreveport & Texas R.R. Co.", "Vicksburg, Shreveport",
  "New Orleans toward Jackson", NA, "New Orleans, Jackson",
  "Madison to Portage", "La Crosse & Milwaukee R.R. Co.; Madison & Portage R.R. Co.", "Crosse|Madison",
  "Fond du Lac north to the State line", "Chicago, St. Paul & Fond du Lac R.R. Co.", "Fond du Lac",
  "Little Bay de Noquet to Ontonagon", "Bay de Noquet & Marquette R.R. Co.; Marquette & Ontonagon Ry. Co.", "Marquette|Ontonagon",
  "Amboy to Traverse Bay", "Amboy, Lansing & Traverse Bay R.R. Co.", "Amboy, Lansing|Lansing",
  "Grand Rapids to Traverse Bay", "Grand Rapids & Indiana Ry. Co.", "Grand Rapids",
  "Grand Haven to Port Huron", "Detroit & Milwaukee R.R. Co.; Port Huron & Lake Michigan R.R. Co.", "Detroit (&|and) Milwaukee|Port Huron",
  "Pere Marquette to Flint", "Flint & Pere Marquette R.R. Co.", "Flint",
  "Stillwater to Big Stone Lake", "St. Paul & Pacific R.R. Co.; Stillwater & St. Paul R.R. Co.", "St. Paul (&|and) Pacific|formerly St. Paul",
  "Branch via St. Cloud and Crow Wing (named section only)", "St. Paul & Pacific R.R. Co.", "St. Paul (&|and) Pacific|formerly St. Paul",
  "Minneapolis toward the Big Sioux", "Minneapolis & Cedar Valley R.R. Co.; Minnesota Central Ry. Co.", "Cedar Valley|Minnesota Central",
  "Winona to St. Peter (named section only)", "Winona & St. Peter R.R. Co.", "Winona",
  "Eufaula to Montgomery", NA, NA,
  "Hannibal and St. Joseph extension (named section only)", "Hannibal & St. Joseph R.R. Co.", NA,
  "Leavenworth toward Galveston Bay", "Leavenworth, Lawrence & Galveston R.R. Co.", "Leavenworth, Lawrence",
  "Atchison via Topeka to the western line toward Fort Union", "Atchison, Topeka & Santa Fe R.R. Co.", "Atchison, Topeka",
  "Elyton to the Tennessee River at or near Beard's Bluff", NA, NA,
  "California and Oregon line through the named valleys", "California & Oregon R.R. Co.; Oregon & California R.R. Co.", "California (&|and) Oregon|Oregon (&|and) California",
  "St. Paul to Lake Superior", "Lake Superior & Mississippi R.R. Co.", "Lake Superior (&|and) Mississippi",
  "Houston through named counties", "Southern Minnesota R.R. Co.", "Southern Minnesota",
  "Hastings through named counties", "Hastings & Dakota Ry. Co.", "Hastings",
  "Elwood via Marysville (named section only)", "St. Joseph & Denver City R.R. Co.", "St. Joseph (&|and) Denver",
  "Kansas and Neosho Valley to Preston", "Kansas and Neosho Valley R.R. Co.", "Neosho",
  "Fort Riley to Fort Smith", "Union Pacific R.R. Co., Southern Branch", "Southern Branch",
  "Portland to Astoria", "Oregon Central R.R. Co.", "Oregon Central",
  "Forest Grove to McMinnville", "Oregon Central R.R. Co.", "Oregon Central",
  "Texas Pacific through the Territories", "Texas Pacific R.R. Co.", "Texas (&|and) Pacific",
  "Texas Pacific in California", "Texas Pacific R.R. Co.", "Texas (&|and) Pacific",
  "Southern Pacific branch", "Southern Pacific R.R. Co.", "^Southern Pacific|^South\\. Pacific",
  "Union Pacific: Iowa point to the 100th meridian to the common terminus", "Union Pacific R.R. Co.", "Union Pacific",
  "Leavenworth, Pawnee and Western: mouth of the Kansas River to the 100th meridian point", "Leavenworth, Pawnee & Western R.R. Co. (Kansas Pacific Ry. Co.)", "Kansas Pacific",
  "Central Pacific: Sacramento to the common terminus", "Central Pacific R.R. Co.", "Central Pacific|Cent\\. Pacific",
  "Sioux City branch", "Sioux City & Pacific R.R. Co.", "Sioux City",
  "Burlington and Missouri River in Nebraska", "Burlington & Missouri River R.R. Co.", "Burlington",
  "Northern Pacific main line", "Northern Pacific R.R. Co.", "Northern Pacific",
  "Atlantic and Pacific: Albuquerque along the thirty-fifth parallel to the Colorado crossing", "Atlantic & Pacific R.R. Co. (Western division)", "Atlantic (&|and) Pacific",
  "Central Pacific Western Division (Western Pacific): Sacramento to San Jose", "Central Pacific R.R. Co. (Western Pacific)", "Western Pacific|Central Pacific",
  "Kansas Pacific (UP Eastern Division): Kansas City via Smoky Hill to Denver", "Kansas Pacific Ry. Co. (UP Eastern Division)", "Kansas Pacific",
  "Denver Pacific: Denver to Cheyenne", "Denver Pacific Ry. & Telegraph Co.", "Denver Pacific",
  "Northern Pacific Columbia River route: Wallula to Portland to Tacoma", "Northern Pacific R.R. Co.", "Northern Pacific",
  "Northern Pacific Cascade branch: Lake Pend d'Oreille to Tacoma", "Northern Pacific R.R. Co.", "Northern Pacific",
  "Atlantic and Pacific Central Division: Springfield via Canadian River to Albuquerque", "Atlantic & Pacific R.R. Co. (Central division)", "Atlantic (&|and) Pacific",
  "Atlantic and Pacific California Division: Needles to Pacific Ocean", "Atlantic & Pacific R.R. Co. (California division)", "Atlantic (&|and) Pacific",
  "Southern Pacific Main Line: San Francisco via Mojave to Needles", "Southern Pacific R.R. Co.", "^Southern Pacific|^South\\. Pacific",
  "Winona and St. Peter: Winona to Big Sioux River (Watertown)", "Winona & St. Peter R.R. Co.", "Winona",
  "St. Paul and Pacific St. Vincent Extension", "St. Paul & Pacific R.R. Co.", "St. Paul (&|and) Pacific|formerly St. Paul",
  "Hastings and Dakota: Hastings to Big Stone Lake", "Hastings & Dakota Ry. Co.", "Hastings",
  "Southern Minnesota: Houston to western line of Minnesota", "Southern Minnesota R.R. Co.", "Southern Minnesota",
  "St. Joseph and Denver City: Elwood via Marysville to Union Pacific junction", "St. Joseph & Denver City R.R. Co.", "St. Joseph (&|and) Denver",
  "Central Branch Union Pacific: Atchison 100 miles west", "Central Branch Union Pacific R.R. Co.", "Central Branch",
  "Northern Pacific Columbia River route: Wallula to Portland", "Northern Pacific R.R. Co.", "Northern Pacific",
  "Northern Pacific Pacific Division: Portland via Kalama to Tacoma", "Northern Pacific R.R. Co.", "Northern Pacific",
  "Atlantic and Pacific Central Division: Springfield to Sapulpa", "Atlantic & Pacific R.R. Co. (Central division)", "Atlantic (&|and) Pacific",
  "Atlantic and Pacific Central Division: Sapulpa via Canadian River to Albuquerque", "Atlantic & Pacific R.R. Co. (Central division)", "Atlantic (&|and) Pacific"
)

# Forfeited grants keep their belts but are credited with no track: the grantee never built there.
grant_status <- read_csv(file.path(grant_directory, "grant_widths_spec.csv"), show_col_types = FALSE) |>
  select(road, grant_status)

# Grant belts and statutory routes ####

fixed_corridor_lines <- st_read(corridor_file, "fixed_corridor_lines", quiet = TRUE)

corridor_grant_belts <- st_read(corridor_file, "corridor_grant_belts", quiet = TRUE) |>
  filter(road != "Colorado Chiquito headwaters along the 35th parallel to the Colorado") |>
  select(act_date, citation, road, miles_each_side)

fixed_corridor_belts <- st_read(corridor_file, "fixed_corridor_belts", quiet = TRUE) |>
  group_by(citation, road) |>
  summarize(miles_each_side = max(miles_each_side), .groups = "drop") |>
  left_join(
    fixed_corridor_lines |> st_drop_geometry() |> select(road, act_date),
    by = "road"
  )

grant_belts <- bind_rows(corridor_grant_belts, fixed_corridor_belts) |>
  st_transform(map_crs) |>
  mutate(act_year = as.integer(str_sub(act_date, 1, 4))) |>
  left_join(grantee_crosswalk, by = "road") |>
  left_join(grant_status, by = "road") |>
  mutate(grant_status = replace_na(grant_status, "patented"))

corridor_lines_raw <- st_read(corridor_file, "corridor_lines", quiet = TRUE)
if (!"alignment_source" %in% names(corridor_lines_raw)) corridor_lines_raw$alignment_source <- NA_character_
if (!"alignment_source" %in% names(fixed_corridor_lines)) fixed_corridor_lines$alignment_source <- NA_character_

statutory_routes <- bind_rows(
  corridor_lines_raw |> select(road, point_sequence, alignment_source),
  fixed_corridor_lines |> select(road, point_sequence, alignment_source)
) |>
  filter(road %in% grant_belts$road) |>
  distinct(road, .keep_all = TRUE) |>
  st_transform(map_crs)

# Traced or hand-entered centerlines route between their own endpoints; legacy chords keep point_sequence
use_geom_endpoints <- statutory_routes |>
  mutate(
    needs_geom_ends = is.na(point_sequence) |
      str_trim(point_sequence) == "" |
      (!is.na(alignment_source) & alignment_source != "existing_chord_rebuffered")
  )

geom_routes_only <- use_geom_endpoints |> filter(needs_geom_ends)
geom_coords_list <- map(st_geometry(geom_routes_only), st_coordinates)
geom_endpoint_sf <- tibble(
  road = geom_routes_only$road,
  start_x = map_dbl(geom_coords_list, \(m) m[1, "X"]),
  start_y = map_dbl(geom_coords_list, \(m) m[1, "Y"]),
  end_x = map_dbl(geom_coords_list, \(m) m[nrow(m), "X"]),
  end_y = map_dbl(geom_coords_list, \(m) m[nrow(m), "Y"])
)

synthetic_points <- bind_rows(
  geom_endpoint_sf |> transmute(point_key = paste0(road, "__start"), x = start_x, y = start_y),
  geom_endpoint_sf |> transmute(point_key = paste0(road, "__end"), x = end_x, y = end_y)
) |>
  st_as_sf(coords = c("x", "y"), crs = map_crs, sf_column_name = "geom")

route_points <- bind_rows(
  st_read(corridor_file, "route_points", quiet = TRUE) |> select(point_key) |> st_transform(map_crs),
  st_read(corridor_file, "fixed_points", quiet = TRUE) |> select(point_key) |> st_transform(map_crs),
  synthetic_points
) |>
  distinct(point_key, .keep_all = TRUE)

legacy_legs <- use_geom_endpoints |>
  filter(!needs_geom_ends) |>
  st_drop_geometry() |>
  mutate(point_key = str_split(point_sequence, " > ")) |>
  unnest(point_key) |>
  group_by(road) |>
  mutate(
    leg_start = point_key,
    leg_end = lead(point_key),
    leg_number = row_number()
  ) |>
  ungroup() |>
  filter(!is.na(leg_end)) |>
  select(road, leg_number, leg_start, leg_end)

geom_legs <- geom_endpoint_sf |>
  transmute(
    road = road,
    leg_number = 1L,
    leg_start = paste0(road, "__start"),
    leg_end = paste0(road, "__end")
  )

route_legs <- bind_rows(legacy_legs, geom_legs)

# Atack track network ####

atack_track <- st_read(atack_file, quiet = TRUE) |>
  st_zm() |>
  st_transform(map_crs) |>
  mutate(
    atack_row = row_number(),
    RRname = str_squish(replace_na(RRname, ""))
  ) |>
  select(atack_row, FID_RR1826, RRname, InOpBy, ExactDate, Miles, STATENAM)

track_parts <- atack_track |>
  st_cast("MULTILINESTRING") |>
  st_cast("LINESTRING", warn = FALSE) |>
  mutate(
    part_row = row_number(),
    part_meters = as.numeric(st_length(geometry))
  )

part_endpoints <- st_coordinates(track_parts) |>
  as_tibble() |>
  group_by(L1) |>
  summarize(
    start_x = first(X),
    start_y = first(Y),
    end_x = last(X),
    end_y = last(Y)
  ) |>
  mutate(
    start_node = str_c(round(start_x / node_snap_meters), "_", round(start_y / node_snap_meters)),
    end_node = str_c(round(end_x / node_snap_meters), "_", round(end_y / node_snap_meters))
  )

track_parts <- track_parts |>
  mutate(
    start_node = part_endpoints$start_node,
    end_node = part_endpoints$end_node
  )

network_nodes <- bind_rows(
  part_endpoints |> select(node = start_node, x = start_x, y = start_y),
  part_endpoints |> select(node = end_node, x = end_x, y = end_y)
) |>
  distinct(node, .keep_all = TRUE) |>
  st_as_sf(coords = c("x", "y"), crs = map_crs)

search_corridors <- statutory_routes |>
  group_by(road) |>
  summarize() |>
  st_buffer(search_half_width_miles * meters_per_mile)

search_corridors <- search_corridors[match(grant_belts$road, search_corridors$road), ]

corridor_track_intersections <- st_intersects(search_corridors, track_parts)

named_search_track_intersections <- statutory_routes |>
  group_by(road) |>
  summarize() |>
  st_buffer(named_search_half_width_miles * meters_per_mile) |>
  slice(match(grant_belts$road, road)) |>
  st_intersects(track_parts)
belt_track_intersections <- st_intersects(grant_belts, track_parts)

# Path between statutory points in each search corridor ####

# Blind paths ignore Atack names and are used only for validation.
# Informed paths drop track Atack names for another company and favor track it names for the grantee.

assigned_parts <- list()
leg_results <- list()

for (belt_index in seq_len(nrow(grant_belts))) {
  belt <- grant_belts[belt_index, ]
  if (belt$grant_status == "forfeited_unbuilt") next
  statutory_route <- statutory_routes |> filter(road == belt$road)

  corridor_parts <- track_parts[corridor_track_intersections[[belt_index]], ] |>
    filter(InOpBy >= belt$act_year) |>
    mutate(
      chord_distance_meters = as.numeric(st_distance(st_centroid(geometry), statutory_route))[seq_len(n())],
      named_for_grantee = !is.na(belt$atack_name_pattern) & str_detect(RRname, coalesce(belt$atack_name_pattern, "^$")),
      named_for_other_company = RRname != "" & !named_for_grantee
    )

  if (nrow(corridor_parts) == 0) next

  for (path_mode in c("blind", "informed")) {
    candidate_parts <- corridor_parts |>
      filter(path_mode == "blind" | !named_for_other_company) |>
      mutate(
        path_weight = part_meters *
          (1 + chord_distance_meters / (search_half_width_miles * meters_per_mile)) *
          (1 + (InOpBy - belt$act_year) / years_to_double_path_cost) *
          if_else(path_mode == "informed" & named_for_grantee, named_grantee_weight, 1)
      )

    if (nrow(candidate_parts) == 0) next

    belt_graph <- graph_from_data_frame(
      candidate_parts |>
        st_drop_geometry() |>
        select(start_node, end_node, part_row, path_weight),
      directed = FALSE
    )

    graph_nodes <- network_nodes |>
      filter(node %in% names(V(belt_graph))) |>
      mutate(component = components(belt_graph)$membership[node])

    belt_legs <- route_legs |> filter(road == belt$road)

    for (leg_index in seq_len(nrow(belt_legs))) {
      leg <- belt_legs[leg_index, ]

      component_choice <- graph_nodes |>
        mutate(
          start_distance = as.numeric(st_distance(geometry, route_points |> filter(point_key == leg$leg_start))),
          end_distance = as.numeric(st_distance(geometry, route_points |> filter(point_key == leg$leg_end)))
        ) |>
        st_drop_geometry() |>
        group_by(component) |>
        summarize(
          start_node = node[which.min(start_distance)],
          end_node = node[which.min(end_distance)],
          start_distance = min(start_distance),
          end_distance = min(end_distance)
        ) |>
        slice_min(start_distance + end_distance, n = 1, with_ties = FALSE)

      leg_path <- shortest_paths(
        belt_graph,
        from = component_choice$start_node,
        to = component_choice$end_node,
        weights = E(belt_graph)$path_weight,
        output = "epath"
      )$epath[[1]]

      path_part_rows <- E(belt_graph)$part_row[as.integer(leg_path)]

      leg_results[[length(leg_results) + 1]] <- tibble(
        road = belt$road,
        path_mode = path_mode,
        leg_number = leg$leg_number,
        leg_start = leg$leg_start,
        leg_end = leg$leg_end,
        start_gap_miles = component_choice$start_distance / meters_per_mile,
        end_gap_miles = component_choice$end_distance / meters_per_mile,
        path_miles = sum(candidate_parts$part_meters[candidate_parts$part_row %in% path_part_rows]) / meters_per_mile
      )

      assigned_parts[[length(assigned_parts) + 1]] <- tibble(
        part_row = path_part_rows,
        road = belt$road,
        path_mode = path_mode
      )
    }
  }

  informed_path_rows <- bind_rows(assigned_parts) |>
    filter(road == belt$road, path_mode == "informed") |>
    pull(part_row)

  assigned_parts[[length(assigned_parts) + 1]] <- corridor_parts |>
    st_drop_geometry() |>
    filter(
      named_for_grantee,
      part_row %in% c(belt_track_intersections[[belt_index]], informed_path_rows)
    ) |>
    transmute(part_row, road = belt$road, path_mode = "named")

  assigned_parts[[length(assigned_parts) + 1]] <- track_parts[named_search_track_intersections[[belt_index]], ] |>
    filter(
      belt$act_year >= 1862,
      part_row %in% belt_track_intersections[[belt_index]] |
        !part_row %in% unlist(belt_track_intersections[-belt_index]),
      InOpBy >= belt$act_year,
      !is.na(belt$atack_name_pattern),
      str_detect(RRname, coalesce(belt$atack_name_pattern, "^$"))
    ) |>
    mutate(chord_distance_meters = as.numeric(st_distance(st_centroid(geometry), statutory_route))[seq_len(n())]) |>
    st_drop_geometry() |>
    transmute(part_row, road = belt$road, path_mode = "named candidate", chord_distance_meters)
}

leg_results <- bind_rows(leg_results)
assigned_parts <- bind_rows(assigned_parts)

# Named grantee track outside every belt and path goes to the nearest statutory route of a grant made in 1862 or later,
# unless it lies in another grant's place limits.
named_parts_credited <- assigned_parts |>
  filter(path_mode == "named") |>
  distinct(part_row)

assigned_parts <- assigned_parts |>
  filter(path_mode != "named candidate") |>
  bind_rows(
    assigned_parts |>
      filter(path_mode == "named candidate") |>
      anti_join(named_parts_credited, by = "part_row") |>
      group_by(part_row) |>
      slice_min(chord_distance_meters, n = 1, with_ties = FALSE) |>
      ungroup() |>
      transmute(part_row, road, path_mode = "named")
  )

legal_belt_parts <- tibble(
  road = rep(grant_belts$road, lengths(belt_track_intersections)),
  part_row = unlist(belt_track_intersections),
  in_legal_belt = TRUE
)

part_attributes <- track_parts |>
  st_drop_geometry() |>
  select(part_row, atack_row, FID_RR1826, RRname, InOpBy, ExactDate, STATENAM, part_meters)

blind_assignments <- assigned_parts |>
  filter(path_mode == "blind") |>
  distinct(part_row, road) |>
  left_join(grant_belts |> st_drop_geometry() |> select(road, atack_name_pattern), by = "road") |>
  left_join(part_attributes, by = "part_row") |>
  mutate(
    part_miles = part_meters / meters_per_mile,
    atack_name_matches_grantee = case_when(
      RRname == "" | is.na(atack_name_pattern) ~ NA,
      TRUE ~ str_detect(RRname, coalesce(atack_name_pattern, "^$"))
    )
  )

track_assignments <- assigned_parts |>
  filter(path_mode != "blind") |>
  group_by(part_row, road) |>
  summarize(
    assignment_basis = if_else(any(path_mode == "named"), "Atack company name", "path between statutory points"),
    .groups = "drop"
  ) |>
  left_join(legal_belt_parts, by = c("road", "part_row")) |>
  mutate(in_legal_belt = replace_na(in_legal_belt, FALSE)) |>
  left_join(
    grant_belts |> st_drop_geometry() |> select(road, citation, act_year, grantee),
    by = "road"
  ) |>
  left_join(part_attributes, by = "part_row") |>
  group_by(part_row) |>
  mutate(
    roads_assigned = n(),
    assignment_status = if_else(roads_assigned == 1, "single grant", "shared by overlapping grants")
  ) |>
  ungroup() |>
  mutate(part_miles = part_meters / meters_per_mile)

# Validation against named Atack track ####

named_grantee_track_in_belts <- map_dfr(seq_len(nrow(grant_belts)), \(belt_index) {
  track_parts[belt_track_intersections[[belt_index]], ] |>
    st_drop_geometry() |>
    filter(
      InOpBy >= grant_belts$act_year[belt_index],
      str_detect(RRname, coalesce(grant_belts$atack_name_pattern[belt_index], "^$"))
    ) |>
    transmute(part_row, road = grant_belts$road[belt_index], part_meters)
})

belt_validation <- grant_belts |>
  st_drop_geometry() |>
  select(road, grantee, act_year, miles_each_side) |>
  left_join(
    leg_results |>
      filter(path_mode == "informed") |>
      group_by(road) |>
      summarize(
        legs = n(),
        largest_terminus_gap_miles = max(pmax(start_gap_miles, end_gap_miles))
      ),
    by = "road"
  ) |>
  left_join(
    track_assignments |>
      group_by(road) |>
      summarize(
        assigned_miles = sum(part_miles),
        assigned_miles_by_atack_name = sum(part_miles[assignment_basis == "Atack company name"]),
        assigned_miles_by_path = sum(part_miles[assignment_basis == "path between statutory points"]),
        assigned_miles_in_legal_belt = sum(part_miles[in_legal_belt]),
        shared_miles = sum(part_miles[roads_assigned > 1])
      ),
    by = "road"
  ) |>
  left_join(
    blind_assignments |>
      group_by(road) |>
      summarize(
        blind_path_miles = sum(part_miles),
        blind_path_named_miles = sum(part_miles[!is.na(atack_name_matches_grantee)]),
        blind_path_matching_miles = sum(part_miles[atack_name_matches_grantee %in% TRUE])
      ),
    by = "road"
  ) |>
  left_join(
    named_grantee_track_in_belts |>
      left_join(blind_assignments |> select(part_row, road) |> mutate(on_blind_path = TRUE), by = c("part_row", "road")) |>
      group_by(road) |>
      summarize(
        grantee_named_miles_in_legal_belt = sum(part_meters) / meters_per_mile,
        grantee_named_miles_on_blind_path = sum(part_meters[on_blind_path %in% TRUE]) / meters_per_mile
      ),
    by = "road"
  ) |>
  mutate(
    blind_precision = blind_path_matching_miles / blind_path_named_miles,
    blind_recall = grantee_named_miles_on_blind_path / grantee_named_miles_in_legal_belt
  ) |>
  arrange(act_year, road)

# Outputs ####

write_csv(
  track_assignments |> select(-part_meters),
  file.path(grant_directory, "atack_track_grantee_assignment.csv")
)
write_csv(leg_results, file.path(grant_directory, "atack_track_grantee_legs.csv"))
write_csv(belt_validation, file.path(grant_directory, "atack_track_grantee_validation.csv"))

track_parts |>
  select(part_row, atack_row, FID_RR1826, RRname, InOpBy) |>
  inner_join(
    track_assignments |> select(part_row, road, grantee, act_year, assignment_basis, in_legal_belt, assignment_status),
    by = "part_row"
  ) |>
  st_write(
    file.path(grant_directory, "atack_track_grantee_assignment.gpkg"),
    layer = "assigned_track",
    delete_dsn = TRUE,
    quiet = TRUE
  )
