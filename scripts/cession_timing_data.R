library(tidyverse)
library(sf)
library(haven)
library(tigris)

sf_use_s2(FALSE)
options(tigris_use_cache = TRUE)

# Directories ####

data_directory <- "data"
census_directory <- file.path(data_directory, "raw", "icpsr_2896_county_census")
boundary_directory <- file.path(data_directory, "raw", "newberry_county_boundaries")

map_crs <- st_crs(5070)
square_meters_per_square_mile <- 2589988.11

census_years <- c(
  1830,
  1840,
  1850,
  1860,
  1870,
  1880,
  1890,
  1900,
  1910,
  1920
)

manufacturing_years <- c(
  1850,
  1860,
  1870,
  1880,
  1890,
  1900,
  1920
)

census_files <- c(
  "1830" = "02896-0005-Data_1830_population.dta",
  "1840" = "02896-0006-Data_1840_population.dta",
  "1850" = "02896-0007-Data_1850_population.dta",
  "1860" = "02896-0009-Data_1860_population.dta",
  "1870" = "02896-0011-Data_1870_population.dta",
  "1880" = "02896-0015-Data_1880_population.dta",
  "1890" = "02896-0018-Data_1890_population.dta",
  "1900" = "02896-0020-Data_1900_population.dta",
  "1910" = "02896-0022-Data.dta",
  "1920" = "02896-0024-Data.dta"
)

# County name keys ####

standardize_county_name <- function(county_name) {
  county_name |>
    str_to_upper() |>
    str_remove_all("\\(.*?\\)") |>
    str_squish() |>
    str_remove("\\bCITY$") |>
    str_remove_all("\\b(COUNTY|PARISH|CO\\.?|CITY OF|DIST(RICT)?|ISLAND)\\b") |>
    str_replace_all("SAINTE", "STE") |>
    str_replace_all("SAINT", "ST") |>
    str_remove_all("[^A-Z]")
}

# Historical county boundaries ####

unzip(
  file.path(boundary_directory, "newberry_counties_1830_1920.zip"),
  exdir = boundary_directory
)

historical_counties <- st_read(
  file.path(boundary_directory, "newberry_counties_1830_1920.gpkg"),
  quiet = TRUE
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  mutate(
    start_date = as.Date(START_DATE),
    end_date = as.Date(END_DATE),
    state_key = STATE_TERR |>
      str_to_upper() |>
      str_remove("TERRITORY") |>
      str_remove_all("[^A-Z]"),
    county_key = paste0(
      state_key,
      "_",
      standardize_county_name(NAME)
    )
  )

st_geometry(historical_counties) <- "geometry"

# Royce cession areas ####

reservations <- native_areas(
  cb = TRUE,
  year = 2023
) |>
  filter(
    str_detect(NAMELSAD, "Reservation")
  ) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  select(geometry)

royce_areas <- st_read(
  file.path(
    data_directory,
    "indian_land_cessions.gpkg"
  ),
  quiet = TRUE
) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  mutate(
    cession_year = as.integer(
      format(
        as.Date(cessdate1, tz = "UTC"),
        "%Y"
      )
    )
  ) |>
  filter(
    !is.na(cession_year)
  ) |>
  transmute(
    royce_id = row_number(),
    royce_number = cessnum,
    nation = schdtrb,
    cession_year
  )

st_geometry(royce_areas) <- "geometry"

royce_areas <- royce_areas |>
  mutate(
    area_square_miles = as.numeric(st_area(geometry)) /
      square_meters_per_square_mile
  )

reservation_overlap <- royce_areas |>
  select(royce_id) |>
  st_intersection(reservations) |>
  mutate(
    reservation_square_miles = as.numeric(st_area(geometry)) /
      square_meters_per_square_mile
  ) |>
  st_drop_geometry() |>
  group_by(royce_id) |>
  summarize(
    reservation_square_miles = sum(reservation_square_miles)
  )

eastern_states <- c(
  "AL",
  "CT",
  "DC",
  "DE",
  "FL",
  "GA",
  "IL",
  "IN",
  "KY",
  "MA",
  "MD",
  "ME",
  "MI",
  "MS",
  "NC",
  "NH",
  "NJ",
  "NY",
  "OH",
  "PA",
  "RI",
  "SC",
  "TN",
  "VA",
  "VT",
  "WI",
  "WV"
)

royce_region <- royce_areas |>
  select(royce_id) |>
  st_point_on_surface() |>
  st_join(
    states(cb = TRUE, year = 2023) |>
      st_transform(map_crs) |>
      select(STUSPS)
  ) |>
  st_drop_geometry() |>
  distinct(royce_id, .keep_all = TRUE) |>
  transmute(
    royce_id,
    region = if_else(
      STUSPS %in% eastern_states,
      "East of the Mississippi",
      "West of the Mississippi"
    )
  )

# Sample points ####

lower_48_states <- states(
  cb = TRUE,
  year = 2023
) |>
  filter(
    !STUSPS %in%
      c(
        "AK",
        "HI",
        "PR",
        "VI",
        "GU",
        "MP",
        "AS"
      )
  ) |>
  st_transform(map_crs) |>
  st_make_valid()

lower_48_land <- lower_48_states |>
  st_union() |>
  st_make_valid()

grid_cell_points <- st_make_grid(
  lower_48_land,
  cellsize = 15000,
  what = "polygons"
) |>
  st_sf(geometry = _) |>
  mutate(
    cell_id = row_number()
  ) |>
  st_centroid() |>
  st_filter(lower_48_land)

uncovered_areas <- st_difference(
  lower_48_land,
  st_union(
    c(
      st_geometry(royce_areas),
      st_geometry(reservations)
    )
  )
) |>
  st_sf(geometry = _) |>
  st_intersection(
    lower_48_states |>
      select(STUSPS)
  ) |>
  st_collection_extract("POLYGON") |>
  st_cast("POLYGON") |>
  mutate(
    uncovered_id = row_number(),
    area_square_miles = as.numeric(st_area(geometry)) /
      square_meters_per_square_mile,
    longitude = st_coordinates(
      st_transform(st_point_on_surface(geometry), 4326)
    )[, 1],
    acquisition = case_when(
      STUSPS %in%
        c(
          "CT",
          "DE",
          "GA",
          "MA",
          "MD",
          "ME",
          "NC",
          "NH",
          "NJ",
          "NY",
          "PA",
          "RI",
          "SC",
          "VA",
          "VT"
        ) ~ "Original states: colonial and state acquisition, 1607–1840s",
      STUSPS %in%
        c(
          "KY",
          "TN",
          "WV"
        ) ~ "Kentucky, Tennessee, West Virginia: crown and state cessions, 1768–1785",
      STUSPS %in%
        c(
          "LA",
          "MS",
          "AL",
          "FL"
        ) ~ "Gulf coast: acquired from France and Spain, 1803–1821",
      STUSPS == "TX" ~ "Texas: Republic and state removal, 1836–1859",
      STUSPS == "CA" ~ "California: no ratified treaty, 1848–1852",
      STUSPS %in%
        c(
          "ND",
          "SD"
        ) &
        area_square_miles > 772 ~
        "Dakota: taken by executive order and settlement, 1870–1904"
    ),
    cession_year = case_when(
      STUSPS == "VT" ~ 1791L,
      str_starts(acquisition, "Original states") ~ 1783L,
      str_starts(acquisition, "Kentucky") ~ 1785L,
      STUSPS == "LA" ~ 1803L,
      STUSPS == "MS" ~ 1817L,
      STUSPS == "AL" ~ 1819L,
      STUSPS == "FL" ~ 1821L,
      STUSPS == "TX" & longitude > -98 ~ 1845L,
      STUSPS == "TX" ~ 1859L,
      STUSPS == "CA" ~ 1852L,
      str_starts(acquisition, "Dakota") ~ 1904L
    ),
    region = if_else(
      STUSPS %in% eastern_states,
      "East of the Mississippi",
      "West of the Mississippi"
    )
  )

sample_points <- bind_rows(
  grid_cell_points,
  st_sf(geometry = st_point_on_surface(st_geometry(royce_areas))),
  st_sf(geometry = st_point_on_surface(st_geometry(uncovered_areas)))
) |>
  mutate(
    point_id = row_number()
  )

# Railroad access ####

railroads <- st_read(
  file.path(
    data_directory,
    "railroads",
    "RR1826-1911Modified103123.shp"
  ),
  quiet = TRUE
) |>
  st_transform(map_crs) |>
  transmute(
    in_operation_by = suppressWarnings(
      as.integer(as.character(InOpBy))
    )
  ) |>
  filter(
    between(in_operation_by, 1826L, 1911L)
  )

point_rail <- sample_points |>
  select(point_id) |>
  st_buffer(16093.4, nQuadSegs = 4) |>
  st_join(
    railroads,
    join = st_intersects,
    left = FALSE
  ) |>
  st_drop_geometry() |>
  group_by(point_id) |>
  summarize(
    rail_year = min(in_operation_by)
  )

# County settlement and manufacturing ####

point_census <- map(
  census_years,
  function(census_year) {

    census <- read_dta(
      file.path(census_directory, census_files[[as.character(census_year)]])
    ) |>
      zap_labels()

    census$manufacturing_workers <- switch(
      as.character(census_year),
      "1850" = census$mfglabor,
      "1860" = census$mfglabm + census$mfglabf,
      "1870" = census$mfglabor,
      "1880" = census$mfglbm16 + census$mfglbf15 + census$mfglbch,
      "1890" = census$mfgavemp,
      "1900" = census$mfgavear,
      "1920" = census$mfgavear,
      NA_real_
    )

    census_date <- as.Date(paste0(census_year, "-06-01"))

    counties <- historical_counties |>
      filter(
        start_date <= census_date,
        end_date >= census_date
      ) |>
      select(county_key, state_key) |>
      mutate(
        square_miles = as.numeric(st_area(geometry)) /
          square_meters_per_square_mile
      )

    single_unit_states <- counties |>
      st_drop_geometry() |>
      distinct(county_key, state_key) |>
      add_count(state_key) |>
      filter(n == 1) |>
      select(state_key, single_unit_key = county_key)

    state_names <- census |>
      filter(county == 0) |>
      transmute(
        state,
        state_key = name |>
          str_to_upper() |>
          str_remove("TERRITORY") |>
          str_remove_all("[^A-Z]")
      )

    county_values <- census |>
      filter(county != 0) |>
      left_join(state_names, by = "state") |>
      mutate(
        name_key = paste0(state_key, "_", standardize_county_name(name)),
        last_alias_key = paste0(
          state_key,
          "_",
          standardize_county_name(str_extract(name, "[^/]+$"))
        ),
        first_alias_key = paste0(
          state_key,
          "_",
          standardize_county_name(str_extract(name, "^[^/]+"))
        )
      ) |>
      left_join(single_unit_states, by = "state_key") |>
      mutate(
        county_key = case_when(
          name_key %in% counties$county_key ~ name_key,
          last_alias_key %in% counties$county_key ~ last_alias_key,
          first_alias_key %in% counties$county_key ~ first_alias_key,
          !is.na(single_unit_key) ~ single_unit_key,
          TRUE ~ name_key
        )
      ) |>
      group_by(county_key) |>
      summarize(
        population = sum(totpop, na.rm = TRUE),
        manufacturing_workers = if (all(is.na(manufacturing_workers))) {
          NA_real_
        } else {
          sum(manufacturing_workers, na.rm = TRUE)
        }
      )

    counties <- counties |>
      mutate(
        county_square_miles = sum(square_miles),
        .by = county_key
      ) |>
      inner_join(county_values, by = "county_key") |>
      mutate(
        population_density = population / county_square_miles,
        manufacturing_density = manufacturing_workers / county_square_miles
      )

    message("Joined ", census_year)

    sample_points |>
      st_join(
        counties |>
          select(population_density, manufacturing_density),
        join = st_within,
        left = FALSE
      ) |>
      st_drop_geometry() |>
      mutate(
        year = census_year
      )
  }
) |>
  list_rbind()

point_settlement <- point_census |>
  filter(
    population_density >= 2
  ) |>
  summarize(
    settlement_year = min(year),
    .by = point_id
  )

point_manufacturing <- point_census |>
  filter(
    manufacturing_density >= 1
  ) |>
  summarize(
    manufacturing_year = min(year),
    .by = point_id
  )

# Cession timing dataset ####

point_timing <- sample_points |>
  st_join(
    royce_areas |>
      select(royce_id, cession_year),
    join = st_intersects,
    left = FALSE
  ) |>
  st_drop_geometry() |>
  left_join(point_rail, by = "point_id") |>
  left_join(point_settlement, by = "point_id") |>
  left_join(point_manufacturing, by = "point_id") |>
  mutate(
    sequence = case_when(
      rail_year < cession_year ~ "Railroad before cession",
      !is.na(rail_year) &
        (is.na(settlement_year) | rail_year <= settlement_year) ~
        "Railroad before settlement",
      !is.na(rail_year) & !is.na(settlement_year) ~
        "Settlement before railroad",
      !is.na(settlement_year) ~ "Settlement without railroad",
      TRUE ~ "Neither railroad nor settlement"
    )
  )

area_sequence <- point_timing |>
  count(royce_id, sequence) |>
  group_by(royce_id) |>
  mutate(
    sequence_share = n / sum(n)
  ) |>
  slice_max(sequence_share, n = 1, with_ties = FALSE) |>
  ungroup() |>
  select(royce_id, sequence, sequence_share)

area_timing <- point_timing |>
  summarize(
    sample_points = n(),
    rail_first_share = mean(
      sequence %in% c("Railroad before cession", "Railroad before settlement")
    ),
    across(
      c(rail_year, settlement_year, manufacturing_year),
      \(event_year) quantile(
        replace_na(as.numeric(event_year), Inf),
        0.5,
        type = 1,
        names = FALSE
      )
    ),
    .by = royce_id
  ) |>
  mutate(
    across(
      c(rail_year, settlement_year, manufacturing_year),
      \(event_year) na_if(event_year, Inf)
    )
  )

uncovered_points <- sample_points |>
  st_join(
    uncovered_areas |>
      select(uncovered_id),
    join = st_intersects,
    left = FALSE
  ) |>
  st_drop_geometry() |>
  left_join(point_rail, by = "point_id") |>
  left_join(point_settlement, by = "point_id") |>
  left_join(point_manufacturing, by = "point_id")

uncovered_timing <- uncovered_points |>
  summarize(
    sample_points = n(),
    rail_first_share = mean(
      !is.na(rail_year) &
        (is.na(settlement_year) | rail_year <= settlement_year)
    ),
    across(
      c(rail_year, settlement_year, manufacturing_year),
      \(event_year) quantile(
        replace_na(as.numeric(event_year), Inf),
        0.5,
        type = 1,
        names = FALSE
      )
    ),
    .by = uncovered_id
  ) |>
  mutate(
    across(
      c(rail_year, settlement_year, manufacturing_year),
      \(event_year) na_if(event_year, Inf)
    )
  )

cession_timing <- bind_rows(
  royce_areas |>
    st_drop_geometry() |>
    left_join(reservation_overlap, by = "royce_id") |>
    left_join(royce_region, by = "royce_id") |>
    left_join(area_timing, by = "royce_id") |>
    left_join(area_sequence, by = "royce_id") |>
    mutate(
      acquisition = "Federal cession",
      reservation_share = replace_na(reservation_square_miles, 0) /
        area_square_miles
    ) |>
    filter(
      reservation_share <= 0.5
    ) |>
    select(
      -reservation_square_miles
    ),
  uncovered_areas |>
    st_drop_geometry() |>
    filter(
      !is.na(acquisition)
    ) |>
    left_join(uncovered_timing, by = "uncovered_id") |>
    select(
      uncovered_id,
      acquisition,
      cession_year,
      area_square_miles,
      region,
      sample_points,
      rail_first_share,
      rail_year,
      settlement_year,
      manufacturing_year
    )
) |>
  mutate(
    rail_lag = rail_year - cession_year,
    settlement_lag = settlement_year - cession_year,
    manufacturing_lag = manufacturing_year - cession_year
  )

write_csv(
  cession_timing,
  file.path(data_directory, "cession_timing.csv")
)

# Railroad-first map units ####

rail_first_map <- bind_rows(
  royce_areas |>
    left_join(
      area_timing |>
        select(royce_id, rail_first_share),
      by = "royce_id"
    ) |>
    transmute(
      map_unit = "Federal cession",
      cession_year,
      rail_first_share
    ),
  uncovered_areas |>
    left_join(
      uncovered_timing |>
        select(uncovered_id, rail_first_share),
      by = "uncovered_id"
    ) |>
    transmute(
      map_unit = coalesce(acquisition, "Federal cession"),
      cession_year,
      rail_first_share
    ),
  reservations |>
    transmute(
      map_unit = "Present-day reservation",
      cession_year = NA_integer_,
      rail_first_share = NA_real_
    )
)

st_write(
  rail_first_map,
  file.path(data_directory, "rail_first_map.gpkg"),
  delete_dsn = TRUE,
  quiet = TRUE
)
