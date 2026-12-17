library(tidyverse)
library(sf)
library(tigris)
library(rnaturalearth)
library(extrafont)

sf_use_s2(FALSE)
options(tigris_use_cache = TRUE)

data_directory <- "data"
figure_directory <- "figures"
dir.create(data_directory, showWarnings = FALSE)
dir.create(figure_directory, showWarnings = FALSE)

map_crs <- st_crs(
  "+proj=aea +lat_0=44 +lon_0=-100.5 +lat_1=42 +lat_2=46 +datum=NAD83 +units=m +no_defs"
)

map_box <- st_bbox(
  c(xmin = -104.6, ymin = 42.15, xmax = -96.5, ymax = 47.2),
  crs = 4326
) |>
  st_as_sfc() |>
  st_transform(map_crs) |>
  st_bbox()

royce_path <- file.path(data_directory, "royce_great_sioux_reservation.geojson")

if (!file.exists(royce_path)) {
  download.file(
    paste0(
      "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_TribalCessionLands_01/MapServer/1/query?",
      "where=cessnum+IN+%28%27598%27%2C%27599%27%2C%27632%27%2C%27699%27%2C%27700%27%2C",
      "%27701%27%2C%27702%27%2C%27703%27%2C%27704%27%2C%27711%27%29",
      "&outFields=cessnum&outSR=4326&f=geojson"
    ),
    royce_path,
    mode = "wb"
  )
}

badlands_path <- file.path(data_directory, "badlands_nps.geojson")

if (!file.exists(badlands_path)) {
  download.file(
    paste0(
      "https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/",
      "NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service/FeatureServer/2/query?",
      "where=UNIT_CODE%3D%27BADL%27&outFields=UNIT_NAME&outSR=4326&f=geojson"
    ),
    badlands_path,
    mode = "wb"
  )
}

all_counties <- counties(year = 2023) |>
  st_transform(map_crs)

all_tribal_lands <- native_areas(year = 2023) |>
  st_transform(map_crs) |>
  st_make_valid()

royce_cessions <- st_read(royce_path, quiet = TRUE) |>
  st_make_valid() |>
  st_transform(map_crs)

treaty_frame_1868 <- st_bbox(
  c(xmin = -104, ymin = 43, xmax = -96, ymax = 46),
  crs = 4326
) |>
  st_as_sfc() |>
  st_segmentize(units::set_units(1, km)) |>
  st_transform(map_crs)

keya_paha_river <- bind_rows(
  linear_water("NE", "Keya Paha", year = 2023),
  linear_water("NE", "Boyd", year = 2023)
) |>
  filter(FULLNAME == "Keya Paha Riv") |>
  st_transform(map_crs) |>
  st_union()

nebraska_strip_1868 <- all_counties |>
  filter(GEOID %in% c("31103", "31015")) |>
  st_union() |>
  st_difference(st_buffer(keya_paha_river, 300)) |>
  st_cast("POLYGON") |>
  st_sf() |>
  st_filter(st_transform(
    st_sfc(st_point(c(-98.6, 42.95)), crs = 4326),
    map_crs
  )) |>
  st_geometry()

west_of_104th_meridian <- st_bbox(
  c(xmin = -104, ymin = 42, xmax = -96, ymax = 46),
  crs = 4326
) |>
  st_as_sfc() |>
  st_segmentize(units::set_units(1, km)) |>
  st_transform(map_crs)

western_border_counties <- all_counties |>
  filter(GEOID %in% c("46063", "46019", "46081", "46103", "46033", "46047")) |>
  st_union() |>
  st_intersection(west_of_104th_meridian)

pine_ridge_and_rosebud_counties <- all_counties |>
  filter(GEOID %in% c("46102", "46007", "46121", "46095", "46123", "46053")) |>
  st_union()

pine_ridge_reservation <- all_tribal_lands |>
  filter(GEOID == "2810R") |>
  st_union()

reservation_1868 <- royce_cessions |>
  st_union() |>
  st_intersection(treaty_frame_1868) |>
  st_union(western_border_counties) |>
  st_union(pine_ridge_and_rosebud_counties) |>
  st_union(nebraska_strip_1868) |>
  st_buffer(50) |>
  st_buffer(-50) |>
  st_make_valid()

reservation_after_1877 <- royce_cessions |>
  filter(cessnum %in% c("632", "699", "702", "703", "704", "711")) |>
  st_union() |>
  st_union(pine_ridge_and_rosebud_counties) |>
  st_union(pine_ridge_reservation) |>
  st_union(nebraska_strip_1868) |>
  st_intersection(reservation_1868)

reservations_1889 <- royce_cessions |>
  filter(cessnum %in% c("702", "703", "704", "711")) |>
  st_union() |>
  st_union(pine_ridge_and_rosebud_counties) |>
  st_union(pine_ridge_reservation) |>
  st_intersection(reservation_1868) |>
  st_make_valid()

current_tribal_lands <- all_tribal_lands |>
  st_crop(map_box) |>
  summarise()

lost_1877 <- reservation_1868 |>
  st_difference(reservation_after_1877) |>
  st_collection_extract("POLYGON") |>
  st_cast("POLYGON") |>
  st_sf() |>
  st_filter(filter(royce_cessions, cessnum %in% c("598", "599"))) |>
  st_union()

lost_after_1889 <- reservations_1889 |>
  st_difference(st_geometry(current_tribal_lands)) |>
  st_collection_extract("POLYGON") |>
  st_union()

lost_1910 <- lost_after_1889 |>
  st_difference(pine_ridge_and_rosebud_counties) |>
  st_buffer(-1500) |>
  st_buffer(1500) |>
  st_union(pine_ridge_and_rosebud_counties) |>
  st_intersection(lost_after_1889) |>
  st_collection_extract("POLYGON") |>
  st_union()

lost_1889 <- reservation_1868 |>
  st_difference(lost_1877) |>
  st_difference(reservations_1889) |>
  st_union(st_difference(lost_after_1889, lost_1910)) |>
  st_collection_extract("POLYGON") |>
  st_union()

land_status <- st_sf(
  status = factor(
    c("Lost in 1877", "Lost in 1889", "Lost in 1910", "Current tribal lands"),
    levels = c(
      "Lost in 1877",
      "Lost in 1889",
      "Lost in 1910",
      "Current tribal lands"
    )
  ),
  geometry = c(
    lost_1877,
    lost_1889,
    lost_1910,
    st_geometry(current_tribal_lands)
  )
)

counties <- all_counties |>
  filter(STATEFP %in% c("19", "27", "30", "31", "38", "46", "56")) |>
  st_crop(map_box)

states <- counties |>
  group_by(STATEFP) |>
  summarise()

badlands <- st_read(badlands_path, quiet = TRUE) |>
  st_transform(map_crs)

rivers <- bind_rows(
  ne_download(
    scale = 10,
    type = "rivers_lake_centerlines",
    category = "physical",
    returnclass = "sf"
  ) |>
    select(name),
  ne_download(
    scale = 10,
    type = "rivers_north_america",
    category = "physical",
    returnclass = "sf"
  ) |>
    select(name)
) |>
  st_transform(map_crs) |>
  st_crop(map_box) |>
  mutate(river_class = if_else(name == "Missouri", "major", "minor"))

lakes <- bind_rows(
  ne_download(
    scale = 10,
    type = "lakes",
    category = "physical",
    returnclass = "sf"
  ) |>
    select(name),
  ne_download(
    scale = 10,
    type = "lakes_north_america",
    category = "physical",
    returnclass = "sf"
  ) |>
    select(name)
) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  st_crop(map_box)

map_labels <- tribble(
  ~label           , ~longitude , ~latitude , ~label_type          , ~angle ,
  "NORTH DAKOTA"   , -100.9     , 46.55     , "state"              ,      0 ,
  "SOUTH DAKOTA"   ,  -98.15    , 44.9      , "state"              ,      0 ,
  "NEBRASKA"       , -100.3     , 42.6      , "state"              ,      0 ,
  "Standing Rock"  , -101.05    , 45.8      , "reservation_inside" ,      0 ,
  "Cheyenne River" , -101.15    , 45.0      , "reservation_inside" ,      0 ,
  "Pine Ridge"     , -102.25    , 43.3      , "reservation_inside" ,      0 ,
  "Rosebud"        , -100.9     , 43.25     , "reservation_inside" ,      0 ,
  "Lower Brule"    ,  -99.95    , 43.93     , "reservation"        ,      0 ,
  "Crow Creek"     ,  -99.0     , 44.35     , "reservation"        ,      0 ,
  "Yankton"        ,  -98.05    , 43.3      , "reservation"        ,      0 ,
  "Santee"         ,  -97.4     , 42.72     , "reservation"        ,      0 ,
  "Lake\nTraverse" ,  -97.75    , 45.6      , "reservation"        ,      0 ,
  "Black Hills"    , -103.75    , 44.05     , "feature"            ,     72 ,
  "Badlands N.P."  , -102.15    , 43.98     , "feature"            ,      0 ,
  "Missouri River" , -100.15    , 45.6      , "feature"            ,    -80 ,
  "Pierre"         , -100.12    , 44.45     , "city"               ,      0
) |>
  st_as_sf(coords = c("longitude", "latitude"), crs = 4326) |>
  st_transform(map_crs) |>
  mutate(
    x = st_coordinates(geometry)[, 1],
    y = st_coordinates(geometry)[, 2]
  ) |>
  st_drop_geometry()

pierre <- st_sfc(st_point(c(-100.351, 44.368)), crs = 4326) |>
  st_transform(map_crs) |>
  st_coordinates() |>
  as_tibble()


ggplot() +
  geom_sf(
    data = counties,
    fill = "#F7F6F2",
    colour = "#E6E3DC",
    linewidth = 0.2
  ) +
  geom_sf(
    data = states,
    fill = NA,
    colour = "#BDBDB4",
    linewidth = 0.35
  ) +
  geom_sf(
    data = land_status,
    aes(fill = status),
    colour = NA
  ) +
  geom_sf(
    data = badlands,
    fill = "#DCE8C4",
    colour = NA
  ) +
  geom_sf(
    data = lakes,
    fill = "#DCE9EC",
    colour = "#8BAFBE",
    linewidth = 0.15
  ) +
  geom_sf(
    data = filter(rivers, river_class == "minor"),
    colour = "#8BAFBE",
    linewidth = 0.2
  ) +
  geom_sf(
    data = filter(rivers, river_class == "major"),
    colour = "#648FA4",
    linewidth = 0.45
  ) +
  geom_sf(
    data = st_boundary(reservation_1868),
    aes(colour = "1868 reservation boundary"),
    linewidth = 0.5
  ) +
  geom_point(
    data = pierre,
    aes(X, Y),
    size = 1.1,
    colour = "#343D43"
  ) +
  geom_text(
    data = filter(map_labels, label_type == "state"),
    aes(x, y, label = label),
    family = "Arial",
    size = 3,
    colour = "#A7A59D"
  ) +
  geom_text(
    data = filter(map_labels, label_type == "reservation_inside"),
    aes(x, y, label = label),
    family = "Arial",
    size = 2.5,
    colour = "#263C32"
  ) +
  geom_text(
    data = filter(map_labels, label_type %in% c("reservation", "city")),
    aes(x, y, label = label),
    family = "Arial",
    size = 2.5,
    lineheight = 0.9,
    colour = "#343D43"
  ) +
  geom_text(
    data = filter(map_labels, label_type == "feature"),
    aes(x, y, label = label, angle = angle),
    family = "Arial",
    fontface = "italic",
    size = 2.5,
    colour = "#5B6665"
  ) +
  scale_colour_manual(
    values = c(
      "1868 reservation boundary" = "#343D43"
    ),
    name = NULL
  ) +
  scale_fill_manual(
    values = c(
      "Lost in 1877" = "#F3E3B4",
      "Lost in 1889" = "#E8CF86",
      "Lost in 1910" = "#BA6D3F",
      "Current tribal lands" = "#B7CD89"
    ),
    labels = c(
      "Lost in 1877" = "Ceded 1877",
      "Lost in 1889" = "Ceded 1889",
      "Lost in 1910" = "Opened to settlement, 1904–1910",
      "Current tribal lands" = "Current tribal lands"
    ),
    name = NULL
  ) +
  guides(
    colour = guide_legend(
      order = 1,
      override.aes = list(linewidth = 0.5)
    ),
    fill = guide_legend(
      order = 2,
      nrow = 2,
      override.aes = list(
        colour = NA,
        linewidth = 0
      )
    )
  ) +
  coord_sf(
    crs = map_crs,
    xlim = map_box[c("xmin", "xmax")],
    ylim = map_box[c("ymin", "ymax")],
    expand = FALSE,
    datum = NA
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.background = element_rect(
      fill = "#F7F6F2",
      colour = NA
    ),
    panel.background = element_rect(
      fill = "#F7F6F2",
      colour = NA
    ),
    legend.position = "bottom",
    legend.box.just = "left",
    legend.spacing.y = unit(0, "pt"),
    legend.box.background = element_rect(
      fill = NA,
      colour = NA
    ),
    legend.box.margin = margin(6, 8, 6, 6),
    legend.margin = margin(0, 0, 0, 0),
    legend.text = element_text(
      size = 8.5,
      colour = "#343D43"
    ),
    legend.key = element_rect(
      fill = NA,
      colour = NA
    ),
    legend.key.width = unit(1.6, "lines"),
    legend.key.height = unit(0.9, "lines"),
    legend.key.spacing.y = unit(2, "pt"),
    plot.margin = margin(6, 6, 6, 6)
  )

ggsave(
  file.path(figure_directory, "great_sioux_reservation.png"),
  plot = last_plot(),
  width = 8,
  height = 8 *
    (map_box[["ymax"]] - map_box[["ymin"]]) /
    (map_box[["xmax"]] - map_box[["xmin"]]) +
    0.5,
  dpi = 300,
  bg = "#F7F6F2"
)