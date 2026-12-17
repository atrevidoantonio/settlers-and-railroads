library(tidyverse)
library(sf)
library(rnaturalearth)
library(ggrepel)
library(jsonlite)
library(smoothr)
library(units)
library(lwgeom)

sf_use_s2(FALSE)

data_directory <- "data"
dir.create(data_directory, recursive = TRUE, showWarnings = FALSE)

map_year <- 1851

map_crs <- st_crs(
  "+proj=aea +lat_0=40 +lon_0=-101 +lat_1=33 +lat_2=47 +datum=WGS84 +units=m +no_defs"
)

map_extent <- st_as_sfc(
  st_bbox(
    c(xmin = -115.5, ymin = 34.6, xmax = -87.5, ymax = 49.3),
    crs = 4326
  )
) |>
  st_transform(map_crs)

map_box <- st_bbox(map_extent)

states <- ne_states(
  country = c("United States of America", "Canada"),
  returnclass = "sf"
) |>
  filter(!name %in% c("Alaska", "Hawaii", "Puerto Rico")) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  st_crop(map_box)

natural_earth_directory <- file.path(data_directory, "natural_earth")

dir.create(
  natural_earth_directory,
  recursive = TRUE,
  showWarnings = FALSE
)

natural_earth_layers <- c(
  "ne_10m_rivers_lake_centerlines",
  "ne_10m_rivers_north_america",
  "ne_10m_lakes",
  "ne_10m_lakes_north_america"
)

for (layer in natural_earth_layers) {
  layer_path <- file.path(
    natural_earth_directory,
    paste0(layer, ".shp")
  )

  if (!file.exists(layer_path)) {
    archive_path <- file.path(
      natural_earth_directory,
      paste0(layer, ".zip")
    )

    download.file(
      paste0(
        "https://naturalearth.s3.amazonaws.com/",
        "10m_physical/",
        layer,
        ".zip"
      ),
      archive_path,
      mode = "wb"
    )

    unzip(
      archive_path,
      exdir = natural_earth_directory
    )
  }
}

major_rivers <- c(
  "Missouri",
  "Mississippi",
  "Yellowstone",
  "Platte",
  "North Platte",
  "South Platte",
  "Arkansas"
)

rivers <- bind_rows(
  st_read(
    file.path(
      natural_earth_directory,
      "ne_10m_rivers_lake_centerlines.shp"
    ),
    quiet = TRUE
  ) |>
    select(name),
  st_read(
    file.path(
      natural_earth_directory,
      "ne_10m_rivers_north_america.shp"
    ),
    quiet = TRUE
  ) |>
    select(name)
) |>
  st_transform(map_crs) |>
  st_crop(map_box) |>
  mutate(
    river_class = if_else(
      name %in% major_rivers,
      "major",
      "minor"
    ),
    feature = "Rivers"
  )

labelled_rivers <- rivers |>
  filter(
    name %in%
      c(
        "Yellowstone",
        "Powder",
        "Musselshell",
        "Heart",
        "North Platte",
        "South Platte",
        "Platte",
        "Arkansas",
        "Bighorn",
        "Milk",
        "Cheyenne",
        "White",
        "Republican",
        "Kansas",
        "Mississippi",
        "Sweetwater",
        "Tongue"
      )
  ) |>
  group_by(name) |>
  summarise()

lakes <- bind_rows(
  st_read(
    file.path(
      natural_earth_directory,
      "ne_10m_lakes.shp"
    ),
    quiet = TRUE
  ) |>
    select(name),
  st_read(
    file.path(
      natural_earth_directory,
      "ne_10m_lakes_north_america.shp"
    ),
    quiet = TRUE
  ) |>
    select(name)
) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  st_crop(map_box)

railroad_directory <- file.path(
  data_directory,
  "railroads"
)

railroad_zip <- file.path(
  data_directory,
  "RR1826-1911Modified103123.zip"
)

railroad_path <- file.path(
  railroad_directory,
  "RR1826-1911Modified103123.shp"
)

dir.create(
  railroad_directory,
  recursive = TRUE,
  showWarnings = FALSE
)

if (!file.exists(railroad_path)) {
  if (!file.exists(railroad_zip)) {
    download.file(
      paste0(
        "https://cdn.vanderbilt.edu/t2-my/my-prd/",
        "wp-content/uploads/sites/133/2024/09/",
        "RR1826-1911Modified103123.zip"
      ),
      railroad_zip,
      mode = "wb"
    )
  }

  unzip(
    railroad_zip,
    exdir = railroad_directory
  )
}

railroads <- st_read(
  railroad_path,
  quiet = TRUE
) |>
  st_transform(map_crs) |>
  st_crop(map_box) |>
  transmute(
    railroad_name = RRname,
    in_operation_by = suppressWarnings(
      as.integer(as.character(InOpBy))
    )
  ) |>
  filter(
    !is.na(in_operation_by),
    in_operation_by > 0,
    in_operation_by <= map_year
  ) |>
  mutate(
    feature = paste(
      "Railroads in operation by",
      map_year
    )
  )

oregon_trail_path <- file.path(
  data_directory,
  "oregon_trail_nps.geojson"
)

if (!file.exists(oregon_trail_path)) {
  download.file(
    paste0(
      "https://services1.arcgis.com/",
      "fBc8EJBxQRMcHlei/arcgis/rest/services/",
      "OREG_NHT/FeatureServer/0/query?",
      "where=1%3D1",
      "&outFields=OBJECTID",
      "&outSR=4326",
      "&f=geojson"
    ),
    oregon_trail_path,
    mode = "wb"
  )
}

oregon_trail <- st_read(
  oregon_trail_path,
  quiet = TRUE
) |>
  st_transform(map_crs) |>
  st_crop(map_box) |>
  mutate(
    feature = "Oregon Trail"
  )

sioux_path <- file.path(
  data_directory,
  "fort_laramie_1851.geojson"
)

if (!file.exists(sioux_path)) {
  download.file(
    paste0(
      "https://services2.arcgis.com/",
      "yL7v93RXrxlqkeDx/arcgis/rest/services/",
      "Historical_Sioux_Reservations/FeatureServer/0/query?",
      "where=1%3D1",
      "&outFields=*",
      "&returnGeometry=true",
      "&outSR=4326",
      "&f=geojson"
    ),
    sioux_path,
    mode = "wb"
  )
}

sioux_territory <- st_read(
  sioux_path,
  quiet = TRUE
) |>
  filter(
    Treaty == "1851 Fort Laramie Treaty"
  ) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  transmute(
    nation = "Sioux"
  )

article_five_cessions <- tribble(
  ~cessnum , ~nation                       ,
  "426"    , "Cheyenne and Arapaho"        ,
  "477"    , "Cheyenne and Arapaho"        ,
  "517"    , "Crow"                        ,
  "585"    , "Crow"                        ,
  "619"    , "Crow"                        ,
  "635"    , "Crow"                        ,
  "714"    , "Crow"                        ,
  "715"    , "Crow"                        ,
  "529"    , "Arikara, Hidatsa and Mandan" ,
  "620"    , "Arikara, Hidatsa and Mandan" ,
  "621"    , "Arikara, Hidatsa and Mandan" ,
  "300"    , "Assiniboine"                 ,
  "398"    , "Blackfeet"                   ,
  "399"    , "Blackfeet"
)

royce_path <- file.path(
  data_directory,
  "royce_cessions_1851.geojson"
)

if (!file.exists(royce_path)) {
  download.file(
    paste0(
      "https://apps.fs.usda.gov/arcx/rest/services/EDW/",
      "EDW_TribalCessionLands_01/MapServer/1/query?",
      "where=cessnum+IN+%28%27",
      paste(
        article_five_cessions$cessnum,
        collapse = "%27%2C%27"
      ),
      "%27%29",
      "&outFields=cessnum",
      "&outSR=4326",
      "&f=geojson"
    ),
    royce_path,
    mode = "wb"
  )
}

royce_cessions <- st_read(
  royce_path,
  quiet = TRUE
) |>
  st_make_valid() |>
  st_transform(map_crs) |>
  mutate(
    cessnum = as.character(cessnum)
  ) |>
  group_by(cessnum) |>
  summarise()

missouri_river <- rivers |>
  filter(
    name == "Missouri"
  ) |>
  st_union()

cession_621_south_of_missouri <- royce_cessions |>
  filter(
    cessnum == "621"
  ) |>
  st_geometry() |>
  st_split(missouri_river) |>
  st_collection_extract("POLYGON") |>
  st_cast("POLYGON") |>
  st_sf() |>
  st_filter(
    st_buffer(
      filter(
        royce_cessions,
        cessnum == "620"
      ),
      3000
    )
  ) |>
  mutate(
    cessnum = "621"
  )

royce_territories <- royce_cessions |>
  filter(
    cessnum != "621"
  ) |>
  bind_rows(
    cession_621_south_of_missouri
  ) |>
  inner_join(
    article_five_cessions,
    by = "cessnum"
  ) |>
  group_by(nation) |>
  summarise() |>
  st_buffer(2000) |>
  st_buffer(-2000) |>
  fill_holes(
    threshold = set_units(30000, km^2)
  )

nation_order <- c(
  "Sioux",
  "Cheyenne and Arapaho",
  "Crow",
  "Arikara, Hidatsa and Mandan",
  "Assiniboine",
  "Blackfeet"
)

treaty_territories <- bind_rows(
  sioux_territory,
  royce_territories
) |>
  st_crop(map_box) |>
  mutate(
    nation = factor(
      nation,
      levels = nation_order
    )
  )

bison_ranges <- st_read(
  file.path(
    data_directory,
    "bison",
    "hornaday_bison_ranges_1889.geojson"
  ),
  quiet = TRUE
) |>
  st_make_valid() |>
  st_transform(map_crs)

bison_range_original <- bison_ranges |>
  filter(range == "original") |>
  st_crop(map_box)

bison_range_original_boundary <- bison_ranges |>
  filter(range == "original") |>
  st_cast("MULTILINESTRING") |>
  st_crop(map_box) |>
  mutate(feature = "Original bison range")

bison_range_1870_boundary <- bison_ranges |>
  filter(range %in% c("north_1870", "south_1870")) |>
  st_cast("MULTILINESTRING") |>
  st_crop(map_box) |>
  mutate(feature = "Bison range, 1870")

landmarks <- tribble(
  ~place                     , ~longitude , ~latitude ,
  "Independence"             ,  -94.42    , 39.09     ,
  "St. Joseph"               ,  -94.85    , 39.77     ,
  "Council Bluffs"           ,  -95.86    , 41.26     ,
  "Fort Kearny"              ,  -98.99    , 40.65     ,
  "Fort Laramie"             , -104.56    , 42.21     ,
  "Horse Creek council site" , -103.98    , 41.93     ,
  "South Pass"               , -108.93    , 42.37     ,
  "Fort Pierre"              , -100.37    , 44.35     ,
  "Fort Union"               , -104.04    , 47.99     ,
  "Bent's Fort"              , -103.43    , 38.04     ,
  "Santa Fe"                 , -105.94    , 35.69     ,
  "Chicago"                  ,  -87.63    , 41.88     ,
  "St. Louis"                ,  -90.20    , 38.63
) |>
  st_as_sf(
    coords = c("longitude", "latitude"),
    crs = 4326
  ) |>
  st_transform(map_crs)

water_colour <- "#6F9AB3"

ggplot() +
  geom_sf(
    data = states,
    fill = "#F5F2EB",
    colour = "#BDB6A8",
    linewidth = 0.2
  ) +
  geom_sf(
    data = bison_range_original,
    fill = "#BCD979",
    colour = NA,
    alpha = 0.28
  ) +
  geom_sf(
    data = treaty_territories,
    aes(fill = nation),
    colour = "grey30",
    linewidth = 0.3,
    alpha = 0.55
  ) +
  geom_sf(
    data = bison_range_original_boundary,
    aes(colour = feature, linetype = feature),
    linewidth = 0.5,
    key_glyph = "path"
  ) +
  geom_sf(
    data = bison_range_1870_boundary,
    aes(colour = feature, linetype = feature),
    linewidth = 0.65,
    key_glyph = "path"
  ) +
  geom_sf(
    data = lakes,
    fill = "#CFE0EA",
    colour = water_colour,
    linewidth = 0.15
  ) +
  geom_sf(
    data = filter(
      rivers,
      river_class == "minor"
    ),
    aes(
      colour = feature,
      linetype = feature
    ),
    linewidth = 0.2,
    alpha = 0.8,
    key_glyph = "path"
  ) +
  geom_sf(
    data = filter(
      rivers,
      river_class == "major"
    ),
    aes(
      colour = feature,
      linetype = feature
    ),
    linewidth = 0.5,
    key_glyph = "path",
    show.legend = FALSE
  ) +
  geom_sf(
    data = oregon_trail,
    aes(
      colour = feature,
      linetype = feature
    ),
    linewidth = 0.7,
    key_glyph = "path"
  ) +
  geom_sf(
    data = railroads,
    aes(
      colour = feature,
      linetype = feature
    ),
    linewidth = 0.6,
    key_glyph = "path"
  ) +
  geom_text_repel(
    data = labelled_rivers,
    aes(
      geometry = geometry,
      label = name
    ),
    stat = "sf_coordinates",
    fun.geometry = st_point_on_surface,
    family = "Arial",
    fontface = "italic",
    size = 2.8,
    colour = "black",
    min.segment.length = Inf,
    seed = 1
  ) +
  geom_text_repel(
    data = st_as_sf(
      tibble(
        name = "Missouri",
        longitude = -107.4,
        latitude = 47.75
      ),
      coords = c("longitude", "latitude"),
      crs = 4326
    ) |>
      st_transform(map_crs),
    aes(
      geometry = geometry,
      label = name
    ),
    stat = "sf_coordinates",
    family = "Arial",
    fontface = "italic",
    size = 2.8,
    colour = "black",
    min.segment.length = Inf,
    seed = 1
  ) +
  geom_sf(
    data = landmarks,
    colour = "#252525",
    size = 1.4
  ) +
  geom_text_repel(
    data = landmarks,
    aes(
      geometry = geometry,
      label = place
    ),
    stat = "sf_coordinates",
    family = "Arial",
    size = 3.2,
    colour = "black",
    seed = 1,
    box.padding = 0.4,
    point.padding = 0.2,
    segment.colour = "grey50",
    segment.size = 0.2,
    max.overlaps = Inf
  ) +
  scale_fill_manual(
    name = "Territory recognized under Article 5",
    values = c(
      "Sioux" = "#C9874A",
      "Cheyenne and Arapaho" = "#D9BE5C",
      "Crow" = "#6E9A6A",
      "Arikara, Hidatsa and Mandan" = "#8A79B3",
      "Assiniboine" = "#C06C7E",
      "Blackfeet" = "#5F8C8C"
    ),
    drop = FALSE
  ) +
  scale_colour_manual(
    name = NULL,
    values = c(
      "Original bison range" = "#8FB050",
      "Bison range, 1870" = "#3F5E2E",
      "Oregon Trail" = "#7A4A26",
      "Railroads in operation by 1851" = "#B03A2E",
      "Rivers" = water_colour
    )
  ) +
  scale_linetype_manual(
    name = NULL,
    values = c(
      "Original bison range" = "solid",
      "Bison range, 1870" = "42",
      "Oregon Trail" = "22",
      "Railroads in operation by 1851" = "solid",
      "Rivers" = "solid"
    )
  ) +
  guides(
    fill = guide_legend(
      order = 1,
      ncol = 2
    ),
    colour = guide_legend(
      order = 2,
      ncol = 1,
      override.aes = list(
        linewidth = 0.6,
        alpha = 1
      )
    ),
    linetype = guide_legend(
      order = 2,
      ncol = 1
    )
  ) +
  coord_sf(
    crs = map_crs,
    xlim = c(
      map_box["xmin"],
      map_box["xmax"]
    ),
    ylim = c(
      map_box["ymin"],
      map_box["ymax"]
    ),
    expand = FALSE,
    datum = NA
  ) +
  # labs(
  #   title = "Territories Defined by the Treaty of Fort Laramie, 1851",
  #   caption = paste0(
  #     "Territories recognized under Article 5 of the 1851 Fort Laramie Treaty. ",
  #     "Sioux territory: Historical Sioux Reservations GIS. ",
  #     "Other territories: reconstruction from Royce (1899), ",
  #     "USDA Forest Service digitization.\n",
  #     "Bison ranges digitized from Hornaday, Map Illustrating the Extermination of the American Bison (1889), ",
  #     "original range after J. A. Allen; georeferenced on 13 control points, polyconic fit, RMS error about 13 km.\n",
  #     "The Blackfeet did not attend the treaty council. ",
  #     "Oregon Trail: National Park Service. ",
  #     "Railroads: Jeremy Atack, Historical Transportation GIS. ",
  #     "Hydrography: Natural Earth."
  #   )
  # ) +
  theme_void(
    base_family = "Arial"
  ) +
  theme(
    plot.background = element_rect(
      fill = "white",
      colour = NA
    ),
    panel.background = element_rect(
      fill = "white",
      colour = NA
    ),
    plot.title = element_text(
      size = 13,
      colour = "black",
      face = "bold",
      margin = margin(b = 6)
    ),
    plot.title.position = "plot",
    legend.position = "bottom",
    legend.box = "horizontal",
    legend.box.just = "top",
    legend.title.position = "top",
    legend.background = element_rect(
      fill = alpha("white", 0.85),
      colour = NA
    ),
    legend.box.background = element_rect(
      fill = alpha("white", 0.85),
      colour = NA
    ),
    legend.margin = margin(4, 6, 4, 6),
    legend.title = element_text(
      size = 9.5,
      colour = "black"
    ),
    legend.text = element_text(
      size = 9,
      colour = "#252525"
    ),
    legend.key.width = unit(
      1.4,
      "lines"
    ),
    legend.key.height = unit(
      0.9,
      "lines"
    ),
    legend.spacing.y = unit(
      4,
      "pt"
    ),
    plot.caption = element_text(
      size = 6.5,
      colour = "grey30",
      hjust = 0,
      lineheight = 1.15,
      margin = margin(t = 6)
    ),
    plot.caption.position = "plot",
    plot.margin = margin(
      10,
      10,
      8,
      10
    )
  )

ggsave(
  file.path("figures", "fort_laramie_1851_bison.png"),
  plot = last_plot(),
  width = 7.28,
  height = 6.05,
  dpi = 200,
  bg = "white"
)
