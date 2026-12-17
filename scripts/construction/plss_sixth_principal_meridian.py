import math
def section_center(section, township_south, range_west, quarter=""):
    meridian, baseline, mile = -97.368889, 40.0, 1.609344
    row = (section - 1) // 6
    position = (section - 1) % 6
    column_from_east = position if row % 2 == 0 else 5 - position
    north_km = -((township_south - 1) * 6 + row + 0.5) * mile
    offsets = {"NE": (0.25, 0.25), "NW": (-0.25, 0.25), "SE": (0.25, -0.25), "SW": (-0.25, -0.25), "E": (0.25, 0), "W": (-0.25, 0), "N": (0, 0.25), "S": (0, -0.25), "": (0, 0), "C": (0, 0)}
    east_offset, north_offset = offsets[quarter]
    north_km += north_offset * mile
    latitude = baseline + north_km / 111.0
    west_km = ((range_west - 1) * 6 + column_from_east + 0.5 - east_offset) * mile
    longitude = meridian - west_km / (111.32 * math.cos(math.radians(latitude)))
    return round(latitude, 5), round(longitude, 5)
if __name__ == "__main__":
    import sys
    print("Pond Creek E 26-13-39", section_center(26, 13, 39, "E"), "Wikipedia NRHP 38.91035,-101.58325 (moved ~0.5 mile)")
    print("Monument SW 33-14-31", section_center(33, 14, 31, "SW"))
    print("Fort Fletcher SE 27-14-16", section_center(27, 14, 16, "SE"))
    print("Fort Harker SE 27-15-5", section_center(27, 15, 5, "SE"), "gazetteer 38.7097,-98.1569")
