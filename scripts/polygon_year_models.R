library(tidyverse)
library(estimatr)
library(modelsummary)

data_directory <- "data"
table_directory <- "tables"
dir.create(table_directory, showWarnings = FALSE)

# Polygon-year panel ####

polygon_years <- read_csv(
  file.path(data_directory, "polygon_year_panel.csv"),
  show_col_types = FALSE
) |>
  arrange(royce_id, year) |>
  mutate(
    unceded = year <= last_cession_year,
    ceded_this_year = as.numeric(year == last_cession_year),
    ceded_by_year = as.numeric(year >= last_cession_year),
    under_grant = !is.na(grant_year) & year >= grant_year,
    under_grant_unceded = under_grant & unceded,
    track_in_cession_area = !is.na(first_track_year) & year >= first_track_year,
    settled = !is.na(settlement_year) & year >= settlement_year,
    asinh_engagements = asinh(engagements),
    asinh_regular_army_engagements = asinh(regular_army_engagements),
    any_engagement = as.numeric(engagements > 0),
    region_year = paste(west_of_98th_meridian, year),
    grant_event_bin = case_when(
      is.na(grant_year) ~ "-3",
      TRUE ~ as.character(pmin(pmax((year - grant_year) %/% 3 * 3, -15), 18))
    ),
    grant_event_bin = relevel(factor(grant_event_bin), ref = "-3"),
    cession_event_bin = case_when(
      last_cession_year < 1850 ~ "-15",
      TRUE ~ as.character(pmin(pmax((year - last_cession_year) %/% 3 * 3, -15), 18))
    ),
    cession_event_bin = relevel(factor(cession_event_bin), ref = "-15"),
    railroad_event_bin = case_when(
      is.na(first_track_year) ~ "-15",
      TRUE ~ as.character(pmin(pmax((year - first_track_year) %/% 3 * 3, -15), 18))
    ),
    railroad_event_bin = relevel(factor(railroad_event_bin), ref = "-15")
  ) |>
  group_by(royce_id) |>
  mutate(
    engagements_previous_three_years =
      lag(engagements, 1, default = 0) +
      lag(engagements, 2, default = 0) +
      lag(engagements, 3, default = 0)
  ) |>
  ungroup()

unceded_polygon_years <- polygon_years |>
  filter(unceded)

# Cession hazard: unceded polygon-years ####

cession_hazard_baseline <- lm_robust(
  ceded_this_year ~ under_grant + track_in_cession_area + settled,
  data = unceded_polygon_years,
  fixed_effects = ~ year,
  clusters = royce_id,
  se_type = "stata"
)

cession_hazard_engagements <- lm_robust(
  ceded_this_year ~ under_grant + track_in_cession_area + settled +
    asinh(engagements_previous_three_years),
  data = unceded_polygon_years,
  fixed_effects = ~ year,
  clusters = royce_id,
  se_type = "stata"
)

cession_hazard_region_year <- lm_robust(
  ceded_this_year ~ under_grant + track_in_cession_area + settled +
    asinh(engagements_previous_three_years),
  data = unceded_polygon_years,
  fixed_effects = ~ region_year,
  clusters = royce_id,
  se_type = "stata"
)

# Cumulative cession with polygon and year fixed effects ####

ceded_by_year_two_way <- lm_robust(
  ceded_by_year ~ under_grant + track_in_cession_area + settled,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

ceded_by_year_two_way_engagements <- lm_robust(
  ceded_by_year ~ under_grant + track_in_cession_area + settled +
    asinh(engagements_previous_three_years),
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

modelsummary(
  list(
    "Cession hazard" = cession_hazard_baseline,
    "Cession hazard " = cession_hazard_engagements,
    "Cession hazard  " = cession_hazard_region_year,
    "Ceded by year" = ceded_by_year_two_way,
    "Ceded by year " = ceded_by_year_two_way_engagements
  ),
  coef_map = c(
    "under_grantTRUE" = "Under a railroad land grant",
    "track_in_cession_areaTRUE" = "Track in the cession area",
    "settledTRUE" = "Two persons per square mile",
    "asinh(engagements_previous_three_years)" = "Engagements, previous three years (asinh)"
  ),
  gof_map = c("nobs", "r.squared"),
  stars = c("*" = 0.1, "**" = 0.05, "***" = 0.01),
  notes = "Standard errors clustered by Royce polygon. Columns 1 and 2: year fixed effects; column 3: region-by-year fixed effects; columns 4 and 5: polygon and year fixed effects.",
  output = file.path(table_directory, "cession_models.tex")
)

# Engagements: polygon and year fixed effects ####

engagements_two_way <- lm_robust(
  asinh_engagements ~ under_grant_unceded + ceded_by_year +
    track_in_cession_area + settled,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

any_engagement_two_way <- lm_robust(
  any_engagement ~ under_grant_unceded + ceded_by_year +
    track_in_cession_area + settled,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

regular_army_engagements_two_way <- lm_robust(
  asinh_regular_army_engagements ~ under_grant_unceded + ceded_by_year +
    track_in_cession_area + settled,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

modelsummary(
  list(
    "Engagements (asinh)" = engagements_two_way,
    "Any engagement" = any_engagement_two_way,
    "Regular Army engagements (asinh)" = regular_army_engagements_two_way
  ),
  coef_map = c(
    "under_grant_uncededTRUE" = "Under a grant, before cession",
    "ceded_by_year" = "After the last cession",
    "track_in_cession_areaTRUE" = "Track in the cession area",
    "settledTRUE" = "Two persons per square mile"
  ),
  gof_map = c("nobs", "r.squared"),
  stars = c("*" = 0.1, "**" = 0.05, "***" = 0.01),
  notes = "Polygon and year fixed effects. Standard errors clustered by Royce polygon.",
  output = file.path(table_directory, "engagement_models.tex")
)

# Engagements around the grant: event study ####

engagements_grant_event_study <- lm_robust(
  asinh_engagements ~ grant_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

regular_army_engagements_grant_event_study <- lm_robust(
  asinh_regular_army_engagements ~ grant_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

bind_rows(
  tidy(engagements_grant_event_study) |>
    mutate(sample = "All sources"),
  tidy(regular_army_engagements_grant_event_study) |>
    mutate(sample = "Regular Army")
) |>
  filter(str_starts(term, "grant_event_bin")) |>
  mutate(years_from_grant = as.integer(str_remove(term, "grant_event_bin"))) |>
  bind_rows(
    tibble(
      sample = c("All sources", "Regular Army"),
      years_from_grant = -3L,
      estimate = 0,
      conf.low = 0,
      conf.high = 0
    )
  ) |>
  select(sample, years_from_grant, estimate, std.error, conf.low, conf.high) |>
  arrange(sample, years_from_grant) |>
  write_csv(file.path(data_directory, "grant_event_study_coefficients.csv"))

# Engagements around the last cession and the first track: event studies ####

engagements_cession_event_study <- lm_robust(
  asinh_engagements ~ cession_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

regular_army_engagements_cession_event_study <- lm_robust(
  asinh_regular_army_engagements ~ cession_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

engagements_railroad_event_study <- lm_robust(
  asinh_engagements ~ railroad_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

regular_army_engagements_railroad_event_study <- lm_robust(
  asinh_regular_army_engagements ~ railroad_event_bin,
  data = polygon_years,
  fixed_effects = ~ royce_id + year,
  clusters = royce_id,
  se_type = "stata"
)

bind_rows(
  tidy(engagements_cession_event_study) |>
    mutate(sample = "All sources", event = "Years from the last cession"),
  tidy(regular_army_engagements_cession_event_study) |>
    mutate(sample = "Regular Army", event = "Years from the last cession"),
  tidy(engagements_railroad_event_study) |>
    mutate(sample = "All sources", event = "Years from the first track in the cession area"),
  tidy(regular_army_engagements_railroad_event_study) |>
    mutate(sample = "Regular Army", event = "Years from the first track in the cession area")
) |>
  filter(str_starts(term, "cession_event_bin|railroad_event_bin")) |>
  mutate(years_from_event = as.integer(str_remove(term, "cession_event_bin|railroad_event_bin"))) |>
  bind_rows(
    tibble(
      sample = rep(c("All sources", "Regular Army"), 2),
      event = rep(c("Years from the last cession", "Years from the first track in the cession area"), each = 2),
      years_from_event = -15L,
      estimate = 0,
      conf.low = 0,
      conf.high = 0
    )
  ) |>
  select(event, sample, years_from_event, estimate, std.error, conf.low, conf.high) |>
  arrange(event, sample, years_from_event) |>
  write_csv(file.path(data_directory, "cession_railroad_event_study_coefficients.csv"))
