library(tidyverse)
library(sf)
library(tigris)
library(readxl)
library(scales)
library(ggpubr)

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

project_directory <- "."
data_directory <- file.path(project_directory, "data")
figure_directory <- file.path(project_directory, "figures")

map_crs <- st_crs(5070)

# Buffalo hide exports ####

buffalo_hides <- read_excel(
  file.path(data_directory, "taylor2012", "Buffalo_Hide_Exports.xls")
) |>
  transmute(
    year = Year,
    buffalo_hides = `Number of Buffalo Hides (Constructed)`
  ) |>
  filter(
    !is.na(buffalo_hides)
  )

buffalo_hides |>
  ggplot(
    aes(
      x = year,
      y = buffalo_hides / 1000
    )
  ) +
  geom_line(colour = "#7A3B22") +
  geom_point(colour = "#7A3B22") +
  geom_bracket(
    xmin = 1871,
    xmax = 1878,
    y.position = 1150,
    label = "Southern herd",
    tip.length = 0.02,
    label.size = 3,
    inherit.aes = FALSE
  ) +
  geom_bracket(
    xmin = 1880,
    xmax = 1884,
    y.position = 400,
    label = "Northern herd",
    tip.length = 0.02,
    label.size = 3,
    inherit.aes = FALSE
  ) +
  scale_x_continuous(
    breaks = seq(1870, 1886, 2),
    minor_breaks = seq(1870, 1886, 1),
    labels = label_number(big.mark = "")
  ) +
  scale_y_continuous(
    limits = c(0, 1250),
    breaks = seq(0, 1200, 200),
    minor_breaks = seq(0, 1250, 50),
    labels = label_number(big.mark = ",")
  ) +
  guides(
    x = guide_axis(minor.ticks = TRUE),
    y = guide_axis(minor.ticks = TRUE)
  ) +
  labs(
    title = "Buffalo Hides Exported from the United States, 1870–1886",
    x = NULL,
    y = "Thousands of Hides",
    caption = "Source: Taylor (2011)."
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "buffalo_hide_exports.png"),
  last_plot(),
  width = 10,
  height = 6,
  dpi = 300,
  bg = "#FFFFFF"
)

# Cession and railroad access in the 1870 herd ranges ####

herd_ranges <- st_read(
  file.path(data_directory, "bison", "hornaday_bison_ranges_1889.geojson"),
  quiet = TRUE
) |>
  filter(
    range %in% c("south_1870", "north_1870")
  ) |>
  st_transform(map_crs) |>
  st_make_valid() |>
  transmute(
    herd = if_else(
      range == "south_1870",
      "Southern range",
      "Northern range"
    )
  )

lower_48_land <- states(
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
  st_make_valid() |>
  st_union() |>
  st_make_valid()

range_points <- st_make_grid(
  lower_48_land,
  cellsize = 15000,
  what = "centers"
) |>
  st_sf(geometry = _) |>
  st_join(
    herd_ranges,
    join = st_intersects,
    left = FALSE
  ) |>
  mutate(
    point_id = row_number()
  )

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

point_cession <- range_points |>
  select(point_id) |>
  st_join(
    st_read(
      file.path(data_directory, "indian_land_cessions.gpkg"),
      quiet = TRUE
    ) |>
      st_make_valid() |>
      st_transform(map_crs) |>
      transmute(
        cession_year = pmax(
          as.integer(format(as.Date(cessdate1, tz = "UTC"), "%Y")),
          as.integer(format(as.Date(cessdate2, tz = "UTC"), "%Y")),
          as.integer(format(as.Date(cessdate3, tz = "UTC"), "%Y")),
          as.integer(format(as.Date(cessdate4, tz = "UTC"), "%Y")),
          as.integer(format(as.Date(cessdate5, tz = "UTC"), "%Y")),
          na.rm = TRUE
        )
      ) |>
      filter(
        !is.na(cession_year)
      ),
    join = st_intersects,
    left = FALSE
  ) |>
  st_drop_geometry() |>
  summarize(
    cession_year = max(cession_year),
    .by = point_id
  )

point_rail <- range_points |>
  select(point_id) |>
  st_buffer(16093.4, nQuadSegs = 4) |>
  st_join(
    st_read(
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
      ),
    join = st_intersects,
    left = FALSE
  ) |>
  st_drop_geometry() |>
  summarize(
    rail_year = min(in_operation_by),
    .by = point_id
  )

herd_range_timing <- range_points |>
  mutate(
    on_reservation = lengths(st_intersects(geometry, reservations)) > 0
  ) |>
  st_drop_geometry() |>
  left_join(point_cession, by = "point_id") |>
  left_join(point_rail, by = "point_id") |>
  mutate(
    cession_year = if_else(on_reservation, NA_integer_, cession_year)
  )

write_csv(
  herd_range_timing,
  file.path(data_directory, "herd_range_timing.csv")
)

herd_range_colors <- c(
  "Southern range, ceded" = "#C38A1E",
  "Southern range, railroad access" = "#7A3B22",
  "Northern range, ceded" = "#6F9BB8",
  "Northern range, railroad access" = "#2F4F6F"
)

herd_range_timing |>
  cross_join(
    tibble(year = 1860:1890)
  ) |>
  summarize(
    ceded = mean(!is.na(cession_year) & cession_year <= year),
    `railroad access` = mean(!is.na(rail_year) & rail_year <= year),
    .by = c(herd, year)
  ) |>
  pivot_longer(
    c(ceded, `railroad access`),
    names_to = "measure",
    values_to = "share"
  ) |>
  mutate(
    series = factor(
      paste0(herd, ", ", measure),
      levels = names(herd_range_colors)
    )
  ) |>
  ggplot(
    aes(
      x = year,
      y = share,
      colour = series
    )
  ) +
  geom_step() +
  scale_x_continuous(
    breaks = seq(1860, 1890, 5),
    minor_breaks = 1860:1890,
    labels = label_number(big.mark = "")
  ) +
  scale_y_continuous(
    limits = c(0, 1),
    breaks = seq(0, 1, 0.2),
    minor_breaks = seq(0, 1, 0.05),
    labels = label_percent()
  ) +
  scale_colour_manual(
    values = herd_range_colors,
    name = NULL
  ) +
  guides(
    x = guide_axis(minor.ticks = TRUE),
    y = guide_axis(minor.ticks = TRUE),
    colour = guide_legend(nrow = 1)
  ) +
  labs(
    title = "Cession and Railroad Access Within Ten Miles in the 1870 Bison Ranges, 1860–1890",
    x = NULL,
    y = "Share of Range Area",
    caption = paste0(
      "Source: Hornaday (1889); Royce (1899), digitized by the USDA Forest Service; ",
      "Atack (2016); U.S. Census Bureau TIGER/Line."
    )
  ) +
  custom_theme()

ggsave(
  file.path(figure_directory, "bison_range_cession_railroad.png"),
  last_plot(),
  width = 10,
  height = 6,
  dpi = 300,
  bg = "#FFFFFF"
)
