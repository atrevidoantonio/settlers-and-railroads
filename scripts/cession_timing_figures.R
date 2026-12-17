library(tidyverse)
library(sf)
library(tigris)
library(rnaturalearth)
library(rnaturalearthdata)
library(scales)
library(extrafont)

sf_use_s2(FALSE)
options(tigris_use_cache = TRUE)

ggthemr::ggthemr(
  palette = "fresh",
  type = "outer",
  line_weight = 0.25,
  layout = "clean"
)


custom_theme <- function() {
  theme_minimal() +
    theme(
      text = element_text(family = "Arial", colour = "#111111"),
      plot.title = element_text(
        size = 14,
        face = "plain",
        colour = "#111111",
        margin = margin(b = 4)
      ),
      plot.subtitle = element_text(
        size = 9,
        colour = "#555555",
        lineheight = 1.4,
        margin = margin(b = 14)
      ),
      plot.caption = element_text(
        size = 8,
        colour = "#555555",
        hjust = 0,
        margin = margin(t = 10)
      ),
      plot.background = element_rect(fill = "white", colour = NA),
      panel.grid = element_blank(),
      panel.background = element_rect(fill = "white", colour = NA),
      panel.grid.major = element_blank(),
      panel.border = element_blank(),
      axis.line = element_line(colour = "#555555", linewidth = 0.4),
      axis.ticks = element_line(colour = "#555555", linewidth = 0.35),
      axis.ticks.length = unit(-5, "pt"),
      axis.title = element_text(size = 9, colour = "#444444"),
      axis.text = element_text(size = 8, colour = "#555555"),
      legend.background = element_rect(fill = "white", colour = NA),
      legend.position = "bottom",
      legend.key = element_rect(fill = NA, colour = NA),
      legend.title = element_text(size = 8, colour = "#444444"),
      legend.text = element_text(size = 8, colour = "#555555"),
      plot.margin = margin(16, 20, 12, 16)
    )
}

# Directories ####

data_directory <- "C:/Users/ageis/Documents/Great Sioux Nation/data"
figure_directory <- "C:/Users/ageis/Documents/Great Sioux Nation/figures"

map_crs <- st_crs(5070)

cession_timing <- read_csv(
  file.path(data_directory, "cession_timing.csv"),
  show_col_types = FALSE
)

# Map frame ####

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

map_extent <- st_bbox(lower_48_land)

map_extent[c("xmin", "ymin")] <-
  map_extent[c("xmin", "ymin")] - 150000

map_extent[c("xmax", "ymax")] <-
  map_extent[c("xmax", "ymax")] + 150000

major_lakes <- ne_download(
  scale = 10,
  type = "lakes",
  category = "physical",
  returnclass = "sf"
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  st_filter(st_as_sfc(map_extent)) |>
  filter(
    scalerank <= 4 |
      str_detect(
        coalesce(name, ""),
        regex(
          paste(
            c(
              "Superior",
              "Michigan",
              "Huron",
              "Erie",
              "Ontario",
              "Georgian Bay",
              "North Channel",
              "St. Clair",
              "Great Salt Lake",
              "Okeechobee"
            ),
            collapse = "|"
          ),
          ignore_case = TRUE
        )
      )
  ) |>
  st_union() |>
  st_make_valid() |>
  st_sf(geometry = _)

neighboring_countries <- ne_countries(
  scale = 50,
  country = c("Canada", "Mexico"),
  returnclass = "sf"
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  st_crop(map_extent)

map_graticule <- st_graticule(
  lon = seq(-130, -60, 10),
  lat = seq(20, 55, 5),
  crs = st_crs(4326)
) |>
  st_transform(map_crs)

state_labels <- lower_48_states |>
  filter(!STUSPS %in% c("DC", "RI", "DE", "CT", "NJ", "MD", "VT", "NH", "MA")) |>
  st_point_on_surface() |>
  mutate(state_label = str_replace_all(toupper(NAME), "(.)", "\\1 ") |> str_trim())

water_labels <- tibble(
  water_label = c("Pacific\nOcean", "Gulf of Mexico", "Atlantic\nOcean"),
  longitude = c(-121.3, -90.5, -72),
  latitude = c(30.2, 26.3, 32.5)
) |>
  st_as_sf(coords = c("longitude", "latitude"), crs = 4326) |>
  st_transform(map_crs)

# Share of ceded land where the railroad preceded settlement ####

acquisition_classes <- c(
  "Original states: colonial and state acquisition, 1607–1840s",
  "Kentucky, Tennessee, West Virginia: crown and state cessions, 1768–1785",
  "Gulf coast: acquired from France and Spain, 1803–1821",
  "Texas: Republic and state removal, 1836–1859",
  "California: no ratified treaty, 1848–1852",
  "Dakota: taken by executive order and settlement, 1870–1904"
)

rail_first_classes <- c(
  "Federal cession, railroad first on under 10 percent of land",
  "Federal cession, railroad first on 10 to 25 percent of land",
  "Federal cession, railroad first on 25 to 50 percent of land",
  "Federal cession, railroad first on 50 to 75 percent of land",
  "Federal cession, railroad first on 75 percent or more of land"
)

rail_first_areas <- st_read(
  file.path(data_directory, "rail_first_map.gpkg"),
  quiet = TRUE
) |>
  mutate(
    map_class = case_when(
      map_unit == "Federal cession" ~ as.character(
        cut(
          rail_first_share,
          breaks = c(0, 0.1, 0.25, 0.5, 0.75, 1),
          labels = rail_first_classes,
          include.lowest = TRUE,
          right = FALSE
        )
      ),
      TRUE ~ map_unit
    ),
    map_class = factor(
      map_class,
      levels = c(
        rail_first_classes,
        "Present-day reservation",
        acquisition_classes
      )
    ),
    draw_order = case_when(
      map_unit %in% acquisition_classes ~ 1,
      map_unit == "Federal cession" ~ 2,
      TRUE ~ 3
    )
  ) |>
  arrange(draw_order, cession_year)

rail_first_colors <- c(
  "Federal cession, railroad first on under 10 percent of land" = "#e2f3ea",
  "Federal cession, railroad first on 10 to 25 percent of land" = "#bce0cf",
  "Federal cession, railroad first on 25 to 50 percent of land" = "#76c69e",
  "Federal cession, railroad first on 50 to 75 percent of land" = "#1fab65",
  "Federal cession, railroad first on 75 percent or more of land" = "#0d7a45",
  "Present-day reservation" = "#f2e4e9",
  "Original states: colonial and state acquisition, 1607–1840s" = "white",
  "Kentucky, Tennessee, West Virginia: crown and state cessions, 1768–1785" = "white",
  "Gulf coast: acquired from France and Spain, 1803–1821" = "white",
  "Texas: Republic and state removal, 1836–1859" = "white",
  "California: no ratified treaty, 1848–1852" = "white",
  "Dakota: taken by executive order and settlement, 1870–1904" = "white"
)

acquisition_regions <- rail_first_areas |>
  filter(map_unit %in% acquisition_classes) |>
  group_by(map_unit) |>
  summarise() |>
  mutate(
    region_label = case_match(
      map_unit,
      acquisition_classes[1] ~ "Original states\n1607–1840s",
      acquisition_classes[2] ~ "Crown and state cessions\n1768–1785",
      acquisition_classes[3] ~ "Acquired from France\nand Spain, 1803–1821",
      acquisition_classes[4] ~ "Texas state removal\n1836–1859",
      acquisition_classes[5] ~ "No ratified treaty\n1848–1852",
      acquisition_classes[6] ~ "Executive order\n1870–1904"
    )
  )

ggplot() +
  geom_sf(data = map_graticule, colour = "#b7c4c4", linewidth = 0.15, linetype = "22") +
  geom_sf(data = neighboring_countries, fill = "#f3f5f5", colour = NA) +
  geom_sf(data = lower_48_states, fill = "white", colour = NA) +
  geom_sf(data = rail_first_areas, aes(fill = map_class), colour = NA) +
  geom_sf(
    data = filter(rail_first_areas, map_unit == "Present-day reservation"),
    fill = NA,
    colour = "#b0627c",
    linewidth = 0.2
  ) +
  geom_sf(data = lower_48_states, fill = NA, colour = "#aebbbb", linewidth = 0.15, linetype = "22") +
  geom_sf(data = major_lakes, fill = "#5f9aac", colour = NA) +
  geom_sf_text(
    data = acquisition_regions,
    aes(label = region_label),
    fun.geometry = st_point_on_surface,
    family = "Arial",
    size = 2.3,
    lineheight = 0.9,
    colour = "#6f7b7b"
  ) +
  geom_sf_text(
    data = water_labels,
    aes(label = water_label),
    family = "Arial",
    fontface = "italic",
    size = 2.8,
    lineheight = 0.9,
    colour = "#5f9aac"
  ) +
  scale_fill_manual(
    values = rail_first_colors,
    breaks = c(rail_first_classes, "Present-day reservation"),
    labels = c(
      "Under 10 percent",
      "10 to 25 percent",
      "25 to 50 percent",
      "50 to 75 percent",
      "75 percent or more",
      "Present-day reservation"
    ),
    na.translate = FALSE,
    name = "Federal cessions: share of land\nwhere the railroad came first"
  ) +
  guides(
    fill = guide_legend(
      ncol = 1,
      override.aes = list(
        colour = c(NA, NA, NA, NA, NA, "#b0627c"),
        linewidth = 0.3
      )
    )
  ) +
  coord_sf(
    crs = map_crs,
    xlim = unname(map_extent[c("xmin", "xmax")]),
    ylim = unname(map_extent[c("ymin", "ymax")]),
    expand = FALSE,
    datum = NA
  ) +
  labs(
    title = "Indigenous Land Dispossession and the Arrival of Railroads Before Settlement, 1607–1920",
    caption = paste0(
      "Source: Royce (1899), digitized by the USDA Forest Service; ",
      "Atack (2016); Haines and ICPSR (2010); ",
      "Newberry Library Atlas of Historical County Boundaries; ",
      "U.S. Census Bureau TIGER/Line; Natural Earth."
    )
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.background = element_rect(fill = "white", colour = NA),
    panel.background = element_rect(fill = "white", colour = NA),
    plot.title.position = "plot",
    plot.caption.position = "plot",
    plot.title = element_text(size = 12, colour = "black", margin = margin(b = 8)),
    plot.caption = element_text(size = 6.5, colour = "grey30", hjust = 0, margin = margin(t = 8)),
    legend.position = "inside",
    legend.position.inside = c(0.015, 0.03),
    legend.justification = c(0, 0),
    legend.background = element_blank(),
    legend.key = element_blank(),
    legend.title = element_text(size = 7.5, colour = "#3d4645", margin = margin(b = 4)),
    legend.text = element_text(size = 7.5, colour = "#3d4645"),
    plot.margin = margin(12, 12, 10, 12)
  )

ggsave(
  file.path(figure_directory, "cession_railroad_settlement_order.png"),
  last_plot(),
  width = 12,
  height = 8,
  dpi = 300,
  bg = "#FFFFFF"
)

# Cumulative share of ceded land reached by each event ####

event_labels <- c(
  "cession_year" = "Ceded",
  "rail_year" = "Railroad in operation",
  "settlement_year" = "Two persons per square mile",
  "manufacturing_year" = "One manufacturing worker per square mile"
)

event_colors <- c(
  "Ceded" = "#31333f",
  "Railroad in operation" = "#8f5715",
  "Two persons per square mile" = "#397893",
  "One manufacturing worker per square mile" = "#9c913f"
)

region_area <- cession_timing |>
  group_by(region) |>
  summarise(
    region_square_miles = sum(area_square_miles)
  )

cumulative_events <- cession_timing |>
  pivot_longer(
    c(
      cession_year,
      rail_year,
      settlement_year,
      manufacturing_year
    ),
    names_to = "event",
    values_to = "event_year"
  ) |>
  filter(
    !is.na(event_year)
  ) |>
  count(
    region,
    event,
    event_year,
    wt = area_square_miles,
    name = "square_miles"
  ) |>
  complete(
    region,
    event,
    event_year = 1784:1920,
    fill = list(square_miles = 0)
  ) |>
  arrange(event_year) |>
  group_by(region, event) |>
  mutate(
    square_miles = cumsum(square_miles)
  ) |>
  ungroup() |>
  left_join(region_area, by = "region") |>
  mutate(
    share = square_miles / region_square_miles,
    event = factor(
      event_labels[event],
      levels = event_labels
    )
  ) |>
  filter(
    !(event == "Railroad in operation" & !between(event_year, 1826, 1911)),
    !(event == "Two persons per square mile" & event_year < 1830),
    !(event == "One manufacturing worker per square mile" & event_year < 1850)
  )

cumulative_events |>
  filter(
    region == "West of the Mississippi"
  ) |>
  ggplot(
    aes(
      x = event_year,
      y = share,
      colour = event
    )
  ) +
  geom_step() +
  scale_x_continuous(
    limits = c(1780, 1920),
    breaks = seq(1780, 1920, 20),
    minor_breaks = seq(1780, 1920, 5),
    labels = label_number(big.mark = "")
  ) +
  scale_y_continuous(
    limits = c(0, 1),
    breaks = seq(0, 1, 0.2),
    minor_breaks = seq(0, 1, 0.05),
    labels = label_percent()
  ) +
  scale_colour_manual(
    values = event_colors,
    name = NULL
  ) +
  guides(
    x = guide_axis(minor.ticks = TRUE),
    y = guide_axis(minor.ticks = TRUE),
    colour = guide_legend(nrow = 1)
  ) +
  labs(
    title = "Cession, Railroads, Settlement, and Manufacturing in Ceded Lands West of the Mississippi, 1784–1920",
    x = NULL,
    y = "Share of Ceded Land Area",
    caption = paste0(
      "Source: Royce (1899), digitized by the USDA Forest Service; ",
      "Atack (2016); Haines and ICPSR (2010); ",
      "Newberry Library Atlas of Historical County Boundaries."
    )
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "cession_event_timing_west.png"),
  last_plot(),
  width = 10,
  height = 6,
  dpi = 300,
  bg = "#FFFFFF"
)

cumulative_events |>
  filter(
    region == "East of the Mississippi"
  ) |>
  ggplot(
    aes(
      x = event_year,
      y = share,
      colour = event
    )
  ) +
  geom_step() +
  scale_x_continuous(
    limits = c(1780, 1920),
    breaks = seq(1780, 1920, 20),
    minor_breaks = seq(1780, 1920, 5),
    labels = label_number(big.mark = "")
  ) +
  scale_y_continuous(
    limits = c(0, 1),
    breaks = seq(0, 1, 0.2),
    minor_breaks = seq(0, 1, 0.05),
    labels = label_percent()
  ) +
  scale_colour_manual(
    values = event_colors,
    name = NULL
  ) +
  guides(
    x = guide_axis(minor.ticks = TRUE),
    y = guide_axis(minor.ticks = TRUE),
    colour = guide_legend(nrow = 1)
  ) +
  labs(
    title = "Cession, Railroads, Settlement, and Manufacturing in Ceded Lands East of the Mississippi, 1784–1920",
    x = NULL,
    y = "Share of Ceded Land Area",
    caption = paste0(
      "Source: Royce (1899), digitized by the USDA Forest Service; ",
      "Atack (2016); Haines and ICPSR (2010); ",
      "Newberry Library Atlas of Historical County Boundaries."
    )
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "cession_event_timing_east.png"),
  last_plot(),
  width = 10,
  height = 6,
  dpi = 300,
  bg = "#FFFFFF"
)
# Railroad grant place limits: order of grant, cession, and railroad ####

grant_belts <- st_read(
  file.path(data_directory, "railroad_grants/grant_belt_royce_pieces.gpkg"),
  layer = "grant_belts",
  quiet = TRUE
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  mutate(map_class = "Ceded before grant")

grant_sequence_classes <- c(
  "Ceded before grant",
  "Cession preceded railroad",
  "Railroad preceded cession",
  "No railroad by 1916"
)

grant_sequence_pieces <- st_read(
  file.path(data_directory, "railroad_grants/grant_belt_royce_pieces.gpkg"),
  layer = "grant_belt_royce_pieces",
  quiet = TRUE
) |>
  filter(title_outstanding_at_grant) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  mutate(
    map_class = case_when(
      sequence_in_piece == "grant, track, then cession" ~ "Railroad preceded cession",
      sequence_in_piece == "no track in piece through 1916" ~ "No railroad by 1916",
      TRUE ~ "Cession preceded railroad"
    ),
    draw_order = match(map_class, grant_sequence_classes)
  ) |>
  arrange(desc(draw_order))

grant_sequence_colors <- c(
  "Ceded before grant" = "#f2e4e9",
  "Cession preceded railroad" = "#f6d3a6",
  "Railroad preceded cession" = "#e8962a",
  "No railroad by 1916" = "#bce7f1"
)

ggplot() +
  geom_sf(data = map_graticule, colour = "#b7c4c4", linewidth = 0.15, linetype = "22") +
  geom_sf(data = neighboring_countries, fill = "#f3f5f5", colour = NA) +
  geom_sf(data = lower_48_states, fill = "white", colour = NA) +
  geom_sf(data = lower_48_states, fill = NA, colour = "#c3cdcd", linewidth = 0.15, linetype = "22") +
  geom_sf(data = grant_belts, aes(fill = map_class), colour = NA) +
  geom_sf(data = grant_sequence_pieces, aes(fill = map_class), colour = NA) +
  geom_sf(data = st_union(grant_belts), fill = NA, colour = "#b0627c", linewidth = 0.2) +
  geom_sf(data = major_lakes, fill = "#5f9aac", colour = NA) +
  geom_sf_text(
    data = water_labels,
    aes(label = water_label),
    family = "Arial",
    fontface = "italic",
    size = 2.6,
    lineheight = 0.9,
    colour = "#5f9aac"
  ) +
  scale_fill_manual(
    values = grant_sequence_colors,
    breaks = grant_sequence_classes,
    name = NULL
  ) +
  guides(fill = guide_legend(ncol = 1, override.aes = list(colour = "#b0627c", linewidth = 0.3))) +
  coord_sf(
    crs = map_crs,
    xlim = unname(map_extent[c("xmin", "xmax")]),
    ylim = unname(map_extent[c("ymin", "ymax")]),
    expand = FALSE,
    datum = NA
  ) +
  labs(
    title = "Railroad Land Grants and the Order of Grant, Cession, and Railroad, 1850–1916",
    caption = paste0(
      "Source: United States Statutes at Large; Royce (1899), digitized by the USDA Forest Service; ",
      "Atack (2016); U.S. Census Bureau TIGER/Line; Natural Earth."
    )
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.background = element_rect(fill = "white", colour = NA),
    panel.background = element_rect(fill = "white", colour = NA),
    plot.title.position = "plot",
    plot.caption.position = "plot",
    plot.title = element_text(size = 12, colour = "black", margin = margin(b = 8)),
    plot.caption = element_text(size = 6.5, colour = "grey30", hjust = 0, margin = margin(t = 8)),
    legend.position = "inside",
    legend.position.inside = c(0.015, 0.03),
    legend.justification = c(0, 0),
    legend.background = element_blank(),
    legend.key = element_blank(),
    legend.text = element_text(size = 7.5, colour = "#3d4645"),
    plot.margin = margin(12, 12, 10, 12)
  )

ggsave(
  file.path(figure_directory, "grant_cession_railroad_order.png"),
  last_plot(),
  width = 10,
  height = 6.6,
  dpi = 300,
  bg = "#FFFFFF"
)

# Railroad track attributed to land grant companies ####

corridor_file <- file.path(data_directory, "railroad_grants/charter_corridors_fixed.gpkg")

grant_place_limits <- bind_rows(
  st_read(corridor_file, "corridor_grant_belts", quiet = TRUE) |>
    filter(road != "Colorado Chiquito headwaters along the 35th parallel to the Colorado") |>
    select(road),
  st_read(corridor_file, "fixed_corridor_belts", quiet = TRUE) |>
    select(road)
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  summarise() |>
  mutate(map_class = "Grant place limits")

track_in_operation_1911 <- st_read(
  file.path(data_directory, "railroads/RR1826-1911Modified103123.shp"),
  quiet = TRUE
) |>
  st_zm() |>
  st_transform(map_crs) |>
  mutate(map_class = "Other track in operation by 1911")

grantee_track_classes <- c(
  "Named for the grantee by Atack",
  "Assigned by statutory route",
  "Other track in operation by 1911"
)

grantee_track <- st_read(
  file.path(data_directory, "railroad_grants/atack_track_grantee_assignment.gpkg"),
  layer = "assigned_track",
  quiet = TRUE
) |>
  filter(!is.na(grantee)) |>
  st_transform(map_crs) |>
  st_difference(lower_48_states |> filter(STUSPS == "TX") |> st_union()) |>
  mutate(
    map_class = if_else(
      assignment_basis == "Atack company name",
      "Named for the grantee by Atack",
      "Assigned by statutory route"
    ),
    grantee_label = grantee |>
      str_remove(";.*") |>
      str_remove(" \\(.*\\)") |>
      str_remove_all(" R\\.R\\. Co\\.| Ry\\. Co\\.| Ry\\. & Telegraph Co\\.") |>
      str_replace_all(" & ", " and ")
  ) |>
  arrange(desc(map_class))

grantee_label_points <- grantee_track |>
  mutate(segment_miles = as.numeric(st_length(geom)) / 1609.344) |>
  group_by(grantee_label) |>
  summarise(grantee_miles = sum(segment_miles)) |>
  filter(grantee_miles >= 100) |>
  st_point_on_surface()

grantee_track_colors <- c(
  "Named for the grantee by Atack" = "#e8962a",
  "Assigned by statutory route" = "#17a9c9",
  "Other track in operation by 1911" = "#aebbbb"
)

ggplot() +
  geom_sf(data = map_graticule, colour = "#b7c4c4", linewidth = 0.15, linetype = "22") +
  geom_sf(data = neighboring_countries, fill = "#f3f5f5", colour = NA) +
  geom_sf(data = lower_48_states, fill = "white", colour = NA) +
  geom_sf(data = lower_48_states, fill = NA, colour = "#c3cdcd", linewidth = 0.15, linetype = "22") +
  geom_sf(data = grant_place_limits, aes(fill = map_class), colour = "#b0627c", linewidth = 0.2) +
  geom_sf(data = track_in_operation_1911, aes(colour = map_class), linewidth = 0.07) +
  geom_sf(data = grantee_track, aes(colour = map_class), linewidth = 0.45) +
  geom_sf(data = major_lakes, fill = "#cbd7d7", colour = NA) +
  ggrepel::geom_text_repel(
    data = grantee_label_points,
    aes(label = grantee_label, geometry = geom),
    stat = "sf_coordinates",
    family = "Arial",
    size = 1.9,
    colour = "#3d4645",
    segment.colour = "#6f7b7b",
    segment.size = 0.15,
    min.segment.length = 0.2,
    box.padding = 0.15,
    point.size = NA,
    max.overlaps = Inf,
    seed = 1862
  ) +
  geom_sf_text(
    data = water_labels,
    aes(label = water_label),
    family = "Arial",
    fontface = "italic",
    size = 2.6,
    lineheight = 0.9,
    colour = "#5f9aac"
  ) +
  scale_fill_manual(values = c("Grant place limits" = "#f2e4e9"), name = NULL) +
  scale_colour_manual(values = grantee_track_colors, breaks = grantee_track_classes, name = NULL) +
  guides(
    colour = guide_legend(order = 1, ncol = 1, override.aes = list(linewidth = 0.7)),
    fill = guide_legend(order = 2, override.aes = list(colour = "#b0627c", linewidth = 0.3))
  ) +
  coord_sf(
    crs = map_crs,
    xlim = unname(map_extent[c("xmin", "xmax")]),
    ylim = unname(map_extent[c("ymin", "ymax")]),
    expand = FALSE,
    datum = NA
  ) +
  labs(
    title = "Railroad Track Attributed to Land Grant Companies, 1850–1911",
    caption = "Source: Atack (2016); United States Statutes at Large; Dudgeon (1962); U.S. Census Bureau TIGER/Line; Natural Earth."
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.background = element_rect(fill = "white", colour = NA),
    panel.background = element_rect(fill = "white", colour = NA),
    plot.title.position = "plot",
    plot.caption.position = "plot",
    plot.title = element_text(size = 12, colour = "black", margin = margin(b = 8)),
    plot.caption = element_text(size = 6.5, colour = "grey30", hjust = 0, margin = margin(t = 8)),
    legend.position = "inside",
    legend.position.inside = c(0.015, 0.03),
    legend.justification = c(0, 0),
    legend.box.just = "left",
    legend.spacing.y = unit(2, "pt"),
    legend.background = element_blank(),
    legend.key = element_blank(),
    legend.text = element_text(size = 7.5, colour = "#3d4645"),
    plot.margin = margin(12, 12, 10, 12)
  )

ggsave(
  file.path(figure_directory, "grantee_track_attribution.png"),
  last_plot(),
  width = 10,
  height = 6.6,
  dpi = 300,
  bg = "#FFFFFF"
)

# Engagements and railroad grants ####

engagement_rates_by_window <- bind_rows(
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates.csv"),
    show_col_types = FALSE
  ) |>
    mutate(sample = "All sources"),
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_army.csv"),
    show_col_types = FALSE
  ) |>
    mutate(sample = "Regular Army")
) |>
  mutate(

    window = factor(
      window,
      levels = c(
        "before grant (from 1850)",
        "between grant and last cession",
        "after last cession (to 1902)"
      ),
      labels = c(
        "Before the grant",
        "Between the grant\nand the last cession",
        "After the last cession"
      )
    )
  )

ggplot(
  engagement_rates_by_window,
  aes(x = window, y = engagements_per_100_polygon_years / 100, fill = sample)
) +
  geom_col(width = 0.7, position = position_dodge(width = 0.75)) +
  geom_text(
    aes(label = number(engagements_per_100_polygon_years / 100, accuracy = 0.01)),
    position = position_dodge(width = 0.75),
    vjust = -0.6,
    family = "Arial",
    size = 2.8,
    colour = "#444444"
  ) +
  scale_fill_manual(
    values = c(
      "All sources" = "#8f5715",
      "Regular Army" = "#6ea8ab"
    )
  ) +
  scale_y_continuous(
    expand = expansion(mult = c(0, 0.12)),
    minor_breaks = seq(0, 0.5, 0.025),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements Relative to the Grant, 1850\u20131902",
    x = NULL,
    fill = NULL,
    y = "Engagements per territory per year",
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); railroad land grant acts, 1850 to 1871."
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "grant_engagement_rates_by_window.png"),
  last_plot(),
  width = 7,
  height = 5,
  dpi = 300,
  bg = "#FFFFFF"
)

engagement_rates_by_decade <- bind_rows(
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_decade.csv"),
    show_col_types = FALSE
  ) |>
    mutate(region = "All unceded land"),
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_decade_west_of_98.csv"),
    show_col_types = FALSE
  ) |>
    mutate(region = "West of the 98th meridian")
) |>
  filter(decade >= 1860, decade <= 1880) |>
  mutate(
    status = factor(
      status,
      levels = c("unceded, under a grant", "unceded, not under a grant"),
      labels = c("Promised to a railroad", "Not promised to a railroad")
    ),
    decade_label = paste0(decade, "s")
  )

ggplot(
  engagement_rates_by_decade,
  aes(x = decade_label, y = engagements_per_100_polygon_years / 100, colour = status, group = status)
) +
  geom_line() +
  geom_point(size = 1.6) +
  facet_wrap(~region) +
  scale_colour_manual(
    values = c(
      "Promised to a railroad" = "#8f5715",
      "Not promised to a railroad" = "#6ea8ab"
    )
  ) +
  scale_y_continuous(
    limits = c(0, NA),
    expand = expansion(mult = c(0, 0.08)),
    minor_breaks = seq(0, 0.8, 0.05),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements on Unceded Land by Grant Status, 1860\u20131889",
    x = NULL,
    y = "Engagements per territory per year",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); railroad land grant acts, 1850 to 1871."
  ) +
  custom_theme() +
  theme(
    strip.text = element_text(size = 9, colour = "#444444", hjust = 0)
  )

ggsave(
  file.path(figure_directory, "grant_engagement_rates_by_decade.png"),
  last_plot(),
  width = 8,
  height = 5,
  dpi = 300,
  bg = "#FFFFFF"
)

engagement_rates_by_decade_army <- bind_rows(
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_decade_army.csv"),
    show_col_types = FALSE
  ) |>
    mutate(region = "All unceded land"),
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_decade_west_of_98_army.csv"),
    show_col_types = FALSE
  ) |>
    mutate(region = "West of the 98th meridian")
) |>
  filter(decade >= 1860, decade <= 1880) |>
  mutate(
    status = factor(
      status,
      levels = c("unceded, under a grant", "unceded, not under a grant"),
      labels = c("Promised to a railroad", "Not promised to a railroad")
    ),
    decade_label = paste0(decade, "s")
  )

ggplot(
  engagement_rates_by_decade_army,
  aes(x = decade_label, y = engagements_per_100_polygon_years / 100, colour = status, group = status)
) +
  geom_line() +
  geom_point(size = 1.6) +
  facet_wrap(~region) +
  scale_colour_manual(
    values = c(
      "Promised to a railroad" = "#8f5715",
      "Not promised to a railroad" = "#6ea8ab"
    )
  ) +
  scale_y_continuous(
    limits = c(0, NA),
    expand = expansion(mult = c(0, 0.08)),
    minor_breaks = seq(0, 0.8, 0.05),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Regular Army Engagements on Unceded Land by Grant Status, 1860\u20131889",
    x = NULL,
    y = "Engagements per territory per year",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); railroad land grant acts, 1850 to 1871."
  ) +
  custom_theme() +
  theme(
    strip.text = element_text(size = 9, colour = "#444444", hjust = 0)
  )

ggsave(
  file.path(figure_directory, "grant_engagement_rates_by_decade_army.png"),
  last_plot(),
  width = 8,
  height = 5,
  dpi = 300,
  bg = "#FFFFFF"
)

engagement_map_rivers <- st_read(
  file.path(data_directory, "natural_earth", "ne_10m_rivers_lake_centerlines.shp"),
  quiet = TRUE
) |>
  filter(name %in% c(
    "Missouri", "Yellowstone", "Platte", "North Platte", "South Platte", "Republican", "Smoky Hill",
    "Kansas", "Arkansas", "Cimarron", "Canadian", "Red", "Brazos", "Pecos", "Rio Grande",
    "Colorado", "Gila", "Green", "Snake", "Columbia", "Cheyenne", "Niobrara", "Powder", "Humboldt"
  )) |>
  st_crop(st_bbox(c(xmin = -126, ymin = 24, xmax = -66, ymax = 50), crs = st_crs(4326))) |>
  st_transform(map_crs)

engagement_map_rivers <- st_intersection(engagement_map_rivers, lower_48_land)

engagement_map_grant_belts <- bind_rows(
  st_read(
    file.path(data_directory, "railroad_grants/charter_corridors_fixed.gpkg"),
    "corridor_grant_belts",
    quiet = TRUE
  ) |>
    filter(road != "Colorado Chiquito headwaters along the 35th parallel to the Colorado") |>
    select(road),
  st_read(
    file.path(data_directory, "railroad_grants/charter_corridors_fixed.gpkg"),
    "fixed_corridor_belts",
    quiet = TRUE
  ) |>
    select(road)
) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  st_union() |>
  st_intersection(lower_48_land)

engagement_map_points <- read_csv(
  file.path(data_directory, "railroad_grants/grant_belt_engagements.csv"),
  show_col_types = FALSE
) |>
  filter(row_basis == "located point") |>
  distinct(row_id, .keep_all = TRUE) |>
  mutate(
    window = factor(
      window,
      levels = c("before grant", "between grant and last cession", "after last cession"),
      labels = c("Before the grant", "Between the grant and the last cession", "After the last cession")
    )
  ) |>
  arrange(window == "Between the grant and the last cession") |>
  st_as_sf(coords = c("reported_longitude", "reported_latitude"), crs = 4326) |>
  st_transform(map_crs)

ggplot() +
  geom_sf(data = map_graticule, colour = "#b7c4c4", linewidth = 0.15, linetype = "22") +
  geom_sf(data = neighboring_countries, fill = "#f3f5f5", colour = NA) +
  geom_sf(data = lower_48_states, fill = "white", colour = NA) +
  geom_sf(data = lower_48_states, fill = NA, colour = "#c3cdcd", linewidth = 0.15, linetype = "22") +
  geom_sf(data = engagement_map_rivers, colour = "#9cc8d6", linewidth = 0.2) +
  geom_sf(
    data = st_sf(label = "Railroad grant place limits", geometry = engagement_map_grant_belts),
    aes(fill = label),
    colour = "#b0627c",
    linewidth = 0.2,
    alpha = 0.12
  ) +
  geom_sf_text(
    data = state_labels,
    aes(label = state_label),
    family = "Arial",
    size = 1.7,
    colour = "#9aa5a5"
  ) +
  geom_sf_text(
    data = water_labels,
    aes(label = water_label),
    family = "Arial",
    fontface = "italic",
    size = 2.6,
    lineheight = 0.9,
    colour = "#5f9aac"
  ) +
  geom_sf(data = major_lakes, fill = "#cbd7d7", colour = NA) +
  geom_sf(data = engagement_map_points, aes(fill = window, colour = window), shape = 21, size = 1.1, stroke = 0.25) +
  scale_fill_manual(
    values = c(
      "Railroad grant place limits" = "#b0627c",
      "Before the grant" = "#17a9c9",
      "Between the grant and the last cession" = "#e8962a",
      "After the last cession" = "#1fab65"
    ),
    breaks = c("Before the grant", "Between the grant and the last cession", "After the last cession", "Railroad grant place limits")
  ) +
  scale_colour_manual(
    values = c(
      "Before the grant" = "#0f7f98",
      "Between the grant and the last cession" = "#b56f12",
      "After the last cession" = "#137a47"
    ),
    guide = "none"
  ) +
  coord_sf(
    crs = map_crs,
    xlim = unname(map_extent[c("xmin", "xmax")]),
    ylim = unname(map_extent[c("ymin", "ymax")]),
    expand = FALSE,
    datum = NA
  ) +
  labs(
    title = "Engagements in Grant Cession Areas, 1850–1902",
    fill = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); railroad land grant acts, 1850 to 1871; U.S. Census Bureau, TIGER/Line; Natural Earth."
  ) +
  guides(
    fill = guide_legend(
      ncol = 1,
      override.aes = list(
        shape = c(21, 21, 21, 22),
        size = c(2.2, 2.2, 2.2, 4),
        colour = c("#0f7f98", "#b56f12", "#137a47", "#b0627c"),
        fill = c("#17a9c9", "#e8962a", "#1fab65", "#f2e4e9"),
        alpha = 1,
        linewidth = 0.3
      )
    )
  ) +
  theme_void(base_family = "Arial") +
  theme(
    plot.title = element_text(size = 12, colour = "black", margin = margin(b = 8)),
    plot.caption = element_text(size = 6.5, colour = "grey30", hjust = 0, margin = margin(t = 8)),
    plot.caption.position = "plot",
    plot.title.position = "plot",
    panel.background = element_rect(fill = "#cbd7d7", colour = NA),
    legend.position = "inside",
    legend.position.inside = c(0.015, 0.03),
    legend.justification = c(0, 0),
    legend.background = element_blank(),
    legend.key = element_blank(),
    legend.text = element_text(size = 7.5, colour = "#3d4645"),
    plot.background = element_rect(fill = "white", colour = NA),
    plot.margin = margin(12, 12, 10, 12)
  )

ggsave(
  file.path(figure_directory, "grant_engagement_map.png"),
  last_plot(),
  width = 10,
  height = 7,
  dpi = 300,
  bg = "white"
)

engagement_rates_by_railhead <- bind_rows(
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_railhead.csv"),
    show_col_types = FALSE
  ) |>
    mutate(sample = "All sources"),
  read_csv(
    file.path(data_directory, "railroad_grants/grant_belt_engagement_rates_by_railhead_army.csv"),
    show_col_types = FALSE
  ) |>
    mutate(sample = "Regular Army")
) |>
  mutate(
    window = factor(
      window,
      levels = c(
        "before grant (from 1850)",
        "after grant, before railroad",
        "after railroad, before last cession",
        "after last cession (to 1902)"
      ),
      labels = c(
        "Before the grant",
        "After the grant,\nbefore the railroad",
        "After the railroad,\nbefore the last cession",
        "After the last cession"
      )
    )
  )

ggplot(
  engagement_rates_by_railhead,
  aes(x = window, y = engagements_per_100_polygon_years / 100, fill = sample)
) +
  geom_col(width = 0.7, position = position_dodge(width = 0.75)) +
  geom_text(
    aes(label = number(engagements_per_100_polygon_years / 100, accuracy = 0.01)),
    position = position_dodge(width = 0.75),
    vjust = -0.6,
    family = "Arial",
    size = 2.8,
    colour = "#444444"
  ) +
  scale_fill_manual(
    values = c(
      "All sources" = "#8f5715",
      "Regular Army" = "#6ea8ab"
    )
  ) +
  scale_y_continuous(
    expand = expansion(mult = c(0, 0.12)),
    minor_breaks = seq(0, 0.5, 0.025),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements by Grant, Track and Cession Period, 1850\u20131902",
    x = NULL,
    fill = NULL,
    y = "Engagements per territory per year",
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); Atack (2016); railroad land grant acts, 1850 to 1871."
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "grant_engagement_rates_by_railhead.png"),
  last_plot(),
  width = 7.5,
  height = 5,
  dpi = 300,
  bg = "#FFFFFF"
)

engagement_event_time <- read_csv(
  file.path(data_directory, "railroad_grants/grant_belt_engagement_event_time.csv"),
  show_col_types = FALSE
) |>
  mutate(
    years_from_event_midpoint = years_from_event_bin + 1,
    event = factor(
      event,
      levels = c("grant", "railroad"),
      labels = c("Years from the railroad grant", "Years from the first track in the grant belts")
    )
  ) |>
  pivot_longer(
    c(engagements_per_100_polygon_years, baseline_per_100_polygon_years),
    names_to = "series",
    values_to = "rate"
  ) |>
  mutate(
    series = factor(
      series,
      levels = c("engagements_per_100_polygon_years", "baseline_per_100_polygon_years"),
      labels = c(
        "Cession areas unceded when the grant was enacted",
        "Unceded cession areas under no grant, same calendar years"
      )
    )
  )

ggplot(
  engagement_event_time,
  aes(x = years_from_event_midpoint, y = rate / 100, colour = series)
) +
  geom_line() +
  geom_point(size = 1.6) +
  facet_wrap(~event) +
  scale_colour_manual(
    values = c(
      "Cession areas unceded when the grant was enacted" = "#8f5715",
      "Unceded cession areas under no grant, same calendar years" = "#6ea8ab"
    )
  ) +
  scale_x_continuous(
    breaks = seq(-15, 20, 5),
    minor_breaks = seq(-15, 20, 1),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  scale_y_continuous(
    limits = c(0, NA),
    expand = expansion(mult = c(0, 0.08)),
    minor_breaks = seq(0, 0.8, 0.05),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements around the Grant and First Track, 1850\u20131902",
    x = NULL,
    y = "Engagements per territory per year",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); Atack (2016); railroad land grant acts, 1850 to 1871."
  ) +
  guides(colour = guide_legend(nrow = 2)) +
  custom_theme() +
  theme(
    strip.text = element_text(size = 9, colour = "#444444", hjust = 0)
  )

ggsave(
  file.path(figure_directory, "grant_engagement_event_time.png"),
  last_plot(),
  width = 9,
  height = 5.2,
  dpi = 300,
  bg = "#FFFFFF"
)

engagement_event_time_army <- read_csv(
  file.path(data_directory, "railroad_grants/grant_belt_engagement_event_time_army.csv"),
  show_col_types = FALSE
) |>
  mutate(
    years_from_event_midpoint = years_from_event_bin + 1,
    event = factor(
      event,
      levels = c("grant", "railroad"),
      labels = c("Years from the railroad grant", "Years from the first track in the grant belts")
    )
  ) |>
  pivot_longer(
    c(engagements_per_100_polygon_years, baseline_per_100_polygon_years),
    names_to = "series",
    values_to = "rate"
  ) |>
  mutate(
    series = factor(
      series,
      levels = c("engagements_per_100_polygon_years", "baseline_per_100_polygon_years"),
      labels = c(
        "Cession areas unceded when the grant was enacted",
        "Unceded cession areas under no grant, same calendar years"
      )
    )
  )

ggplot(
  engagement_event_time_army,
  aes(x = years_from_event_midpoint, y = rate / 100, colour = series)
) +
  geom_line() +
  geom_point(size = 1.6) +
  facet_wrap(~event) +
  scale_colour_manual(
    values = c(
      "Cession areas unceded when the grant was enacted" = "#8f5715",
      "Unceded cession areas under no grant, same calendar years" = "#6ea8ab"
    )
  ) +
  scale_x_continuous(
    breaks = seq(-15, 20, 5),
    minor_breaks = seq(-15, 20, 1),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  scale_y_continuous(
    limits = c(0, NA),
    expand = expansion(mult = c(0, 0.08)),
    minor_breaks = seq(0, 0.8, 0.05),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Regular Army Engagements around the Grant and First Track, 1850\u20131902",
    x = NULL,
    y = "Engagements per territory per year",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); Atack (2016); railroad land grant acts, 1850 to 1871."
  ) +
  guides(colour = guide_legend(nrow = 2)) +
  custom_theme() +
  theme(
    strip.text = element_text(size = 9, colour = "#444444", hjust = 0)
  )

ggsave(
  file.path(figure_directory, "grant_engagement_event_time_army.png"),
  last_plot(),
  width = 9,
  height = 5.2,
  dpi = 300,
  bg = "#FFFFFF"
)

# Engagements around the grant: event study ####

grant_event_study <- read_csv(
  file.path(data_directory, "grant_event_study_coefficients.csv"),
  show_col_types = FALSE
) |>
  mutate(years_from_grant_midpoint = years_from_grant + 1)

ggplot(
  grant_event_study,
  aes(x = years_from_grant_midpoint, y = estimate, colour = sample)
) +
  geom_linerange(
    aes(ymin = conf.low, ymax = conf.high),
    linewidth = 0.4,
    position = position_dodge(width = 0.8)
  ) +
  geom_line(linewidth = 0.5, position = position_dodge(width = 0.8)) +
  geom_point(size = 1.4, position = position_dodge(width = 0.8)) +
  scale_colour_manual(
    values = c(
      "All sources" = "#8f5715",
      "Regular Army" = "#6ea8ab"
    )
  ) +
  scale_x_continuous(
    breaks = seq(-15, 20, 5),
    minor_breaks = seq(-15, 20, 1),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  scale_y_continuous(
    minor_breaks = seq(-0.3, 0.3, 0.025),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements in Royce Cession Areas Relative to the Railroad Land Grant, 1850–1902",
    x = "Years from the railroad land grant",
    y = "Engagements (asinh)",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); railroad land grant acts, 1850 to 1871. Estimates relative to 1 to 3 years before the grant, with 95 percent intervals."
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "grant_engagement_event_study.png"),
  last_plot(),
  width = 8,
  height = 5,
  dpi = 300,
  bg = "#FFFFFF"
)

# Engagements around the last cession and the first track: event studies ####

cession_railroad_event_study <- read_csv(
  file.path(data_directory, "cession_railroad_event_study_coefficients.csv"),
  show_col_types = FALSE
) |>
  mutate(
    years_from_event_midpoint = years_from_event + 1,
    event = factor(
      event,
      levels = c("Years from the last cession", "Years from the first track in the cession area")
    )
  )

ggplot(
  cession_railroad_event_study,
  aes(x = years_from_event_midpoint, y = estimate, colour = sample)
) +
  geom_linerange(
    aes(ymin = conf.low, ymax = conf.high),
    linewidth = 0.4,
    position = position_dodge(width = 0.8)
  ) +
  geom_line(linewidth = 0.5, position = position_dodge(width = 0.8)) +
  geom_point(size = 1.4, position = position_dodge(width = 0.8)) +
  facet_wrap(~event) +
  scale_colour_manual(
    values = c(
      "All sources" = "#8f5715",
      "Regular Army" = "#6ea8ab"
    )
  ) +
  scale_x_continuous(
    breaks = seq(-15, 20, 5),
    minor_breaks = seq(-15, 20, 1),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  scale_y_continuous(
    minor_breaks = seq(-0.3, 0.3, 0.025),
    guide = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Engagements around the Last Cession and the First Track, 1850\u20131902",
    x = NULL,
    y = "Engagements (asinh)",
    colour = NULL,
    caption = "Source: Heitman (1903); Sheridan (1882); Madley (2016); Dyer (1908); secondary works cited for each engagement in the data;\nRoyce (1899); Atack (2016). Estimates relative to 15 or more years before the event, with 95 percent intervals."
  ) +
  custom_theme() +
  theme(
    strip.text = element_text(size = 9, colour = "#444444", hjust = 0)
  )

ggsave(
  file.path(figure_directory, "cession_railroad_engagement_event_study.png"),
  last_plot(),
  width = 9,
  height = 5.2,
  dpi = 300,
  bg = "#FFFFFF"
)
