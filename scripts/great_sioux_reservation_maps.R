library(sf)
library(tidyverse)

sf_use_s2(FALSE)

data_directory <- "data"
dir.create(data_directory, showWarnings = FALSE)

royce_path <- file.path(data_directory, "royce_dakota.geojson")
if (!file.exists(royce_path)) {
  download.file(
    paste0(
      "https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_TribalCessionLands_01/MapServer/0/query?",
      "where=1%3D1&geometry=-106,42,-95,47.5&geometryType=esriGeometryEnvelope&inSR=4326",
      "&spatialRel=esriSpatialRelIntersects&outFields=*&outSR=4326&f=geojson"
    ),
    royce_path, mode = "wb"
  )
}

railroad_zip <- file.path(data_directory, "RR1826-1911Modified103123.zip")
if (!file.exists(railroad_zip)) {
  download.file(
    "https://cdn.vanderbilt.edu/t2-my/my-prd/wp-content/uploads/sites/133/2024/09/RR1826-1911Modified103123.zip",
    railroad_zip, mode = "wb"
  )
}
unzip(railroad_zip, exdir = file.path(data_directory, "railroads"))

for (natural_earth_layer in c("physical/ne_10m_rivers_lake_centerlines", "cultural/ne_10m_admin_1_states_provinces_lines")) {
  natural_earth_zip <- file.path(data_directory, paste0(basename(natural_earth_layer), ".zip"))
  if (!file.exists(natural_earth_zip)) {
    download.file(paste0("https://naciscdn.org/naturalearth/10m/", natural_earth_layer, ".zip"), natural_earth_zip, mode = "wb")
  }
  unzip(natural_earth_zip, exdir = file.path(data_directory, "natural_earth"))
}

map_crs <- st_crs("+proj=aea +lat_0=40 +lon_0=-100.5 +lat_1=42 +lat_2=46 +datum=WGS84 +units=m")

map_extent_lonlat <- st_as_sfc(st_bbox(c(xmin = -105.2, ymin = 40.7, xmax = -96.3, ymax = 47.1), crs = 4326))
map_box <- st_bbox(st_transform(st_make_grid(map_extent_lonlat, n = c(20, 20), what = "corners"), map_crs))

royce <- st_read(royce_path, quiet = TRUE)
names(royce) <- make.unique(sub(".*\\.", "", names(royce)))
royce <- st_make_valid(royce)

treaty_limits <- st_as_sfc(st_bbox(c(xmin = -106, ymin = 42.999, xmax = -95, ymax = 46.0), crs = 4326))

reservation_1868 <- royce |>
  filter(cessnum %in% c("598", "699", "700", "701", "702", "703", "704", "705")) |>
  st_union() |>
  st_intersection(treaty_limits) |>
  st_transform(map_crs)

royce <- st_transform(royce, map_crs)

reservation_1877 <- royce |>
  filter(cessnum %in% c("699", "700", "701", "702", "703", "704", "705")) |>
  st_union()

reservations_1889 <- royce |>
  filter(cessnum %in% c("700", "701", "702", "703", "704", "705")) |>
  st_union()

panel_titles <- c(
  "1868" = "1868: Fort Laramie Treaty",
  "1873" = "1873: Northern Pacific reaches Bismarck",
  "1877" = "1877: Black Hills seized",
  "1881" = "1881: Railheads on the Missouri",
  "1889" = "1889: Sioux Agreement",
  "1911" = "1911: Lines cross the ceded land"
)

panel_years <- as.integer(names(panel_titles))

sioux_land <- st_sf(
  panel_year = panel_years,
  geometry = c(reservation_1868, reservation_1868, reservation_1877, reservation_1877, reservations_1889, reservations_1889)
) |>
  mutate(panel = factor(panel_titles[as.character(panel_year)], levels = panel_titles))

original_boundary <- st_sf(
  panel = factor(panel_titles, levels = panel_titles),
  geometry = rep(st_cast(reservation_1868, "MULTILINESTRING"), length(panel_titles))
)

railroads_all <- st_read(file.path(data_directory, "railroads", "RR1826-1911Modified103123.shp"), quiet = TRUE) |>
  st_transform(map_crs) |>
  st_crop(map_box) |>
  select(railroad_name = RRname, in_operation_by = InOpBy)

railroads_by_panel <- bind_rows(lapply(seq_along(panel_years), function(panel_index) {
  railroads_all |>
    filter(in_operation_by <= panel_years[panel_index]) |>
    mutate(
      newly_built = if (panel_index == 1) FALSE else in_operation_by > panel_years[panel_index - 1],
      panel = factor(panel_titles[panel_index], levels = panel_titles)
    )
}))

rivers <- st_read(file.path(data_directory, "natural_earth", "ne_10m_rivers_lake_centerlines.shp"), quiet = TRUE) |>
  filter(name %in% c("Missouri", "Cheyenne", "White", "Niobrara", "Platte", "North Platte", "Yellowstone", "Belle Fourche", "Grand", "Moreau", "Cannonball", "Bad", "James")) |>
  st_crop(st_bbox(map_extent_lonlat) + c(-1, -1, 1, 1)) |>
  st_transform(map_crs)

state_lines <- st_read(file.path(data_directory, "natural_earth", "ne_10m_admin_1_states_provinces_lines.shp"), quiet = TRUE) |>
  st_crop(st_bbox(map_extent_lonlat) + c(-1, -1, 1, 1)) |>
  st_transform(map_crs)

towns <- data.frame(
  town = c("Bismarck", "Pierre", "Chamberlain", "Rapid City", "Deadwood", "Fort Laramie"),
  longitude = c(-100.784, -100.351, -99.331, -103.231, -103.729, -104.518),
  latitude = c(46.808, 44.368, 43.811, 44.080, 44.377, 42.212),
  first_panel = c(1873, 1881, 1881, 1889, 1877, 1868),
  label_nudge_x = c(9000, 9000, 9000, 9000, -9000, 9000),
  label_hjust = c(0, 0, 0, 0, 1, 0)
) |>
  st_as_sf(coords = c("longitude", "latitude"), crs = 4326) |>
  st_transform(map_crs)

towns_by_panel <- bind_rows(lapply(seq_along(panel_years), function(panel_index) {
  towns |>
    filter(first_panel <= panel_years[panel_index]) |>
    mutate(panel = factor(panel_titles[panel_index], levels = panel_titles))
}))

towns_by_panel <- cbind(towns_by_panel, st_coordinates(towns_by_panel))

ggplot() +
  geom_sf(data = sioux_land, fill = "#d9cdb4", colour = NA) +
  geom_sf(data = original_boundary, colour = "#5a4a32", linewidth = 0.35) +
  geom_sf(data = rivers, colour = "#7f9fb5", linewidth = 0.3) +
  geom_sf(data = state_lines, colour = "grey70", linewidth = 0.2) +
  geom_sf(data = filter(railroads_by_panel, !newly_built), colour = "grey15", linewidth = 0.25) +
  geom_sf(data = filter(railroads_by_panel, newly_built), colour = "#b2182b", linewidth = 0.25) +
  geom_point(data = towns_by_panel, aes(X, Y), size = 0.8, colour = "grey10") +
  geom_label(
    data = towns_by_panel,
    aes(X + label_nudge_x, Y + 9000, label = town, hjust = label_hjust),
    size = 2.3, family = "Arial", colour = "grey10", fill = alpha("white", 0.75),
    label.size = 0, label.padding = unit(0.6, "pt")
  ) +
  facet_wrap(~panel, ncol = 3) +
  coord_sf(
    crs = map_crs,
    xlim = c(map_box["xmin"], map_box["xmax"]),
    ylim = c(map_box["ymin"], map_box["ymax"]),
    expand = FALSE, datum = NA
  ) +
  labs(
    title = "The Railway and the Dispossession of the Great Sioux Reservation, 1868–1911",
    subtitle = "Sioux reservation land (shaded), 1868 treaty boundary (outline), railroads in operation (black) and built since the previous panel (red)",
    caption = paste0(
      "Sources: Royce, Indian Land Cessions in the United States (1899), digitized by the USDA Forest Service; ",
      "Atack, Historical Transportation GIS (railroads, 1826–1911); Natural Earth.\n",
      "Notes: 1868 boundary per Article 2 of the treaty (43°N to 46°N); the Ponca lands between 43°N and the Niobrara are not reconstructed.\n",
      "1877 and 1881 include the 1875 executive-order extension to the Cannonball River. 1911 panel shows 1889 exterior boundaries; the surplus-land openings of 1904–1910 are not shown.\n"
    )
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.title = element_text(size = 12, face = "bold", colour = "black", margin = margin(b = 4)),
    plot.subtitle = element_text(size = 8.5, colour = "grey20", margin = margin(b = 8)),
    plot.caption = element_text(size = 6.5, colour = "grey30", hjust = 0, lineheight = 1.15, margin = margin(t = 8)),
    plot.caption.position = "plot",
    plot.title.position = "plot",
    strip.text = element_text(size = 9, face = "plain", colour = "black", hjust = 0, margin = margin(b = 3)),
    panel.border = element_rect(fill = NA, colour = "grey60", linewidth = 0.3),
    panel.spacing = unit(6, "pt"),
    plot.background = element_rect(fill = "white", colour = NA),
    plot.margin = margin(12, 12, 10, 12)
  )

ggsave(file.path("figures", "great_sioux_reservation_railways.png"), plot = last_plot(), width = 10, height = 7.6, dpi = 300, bg = "white")