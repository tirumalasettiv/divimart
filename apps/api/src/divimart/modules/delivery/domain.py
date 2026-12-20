"""How far a delivery photo was taken from where it should have been."""

from math import asin, cos, radians, sin, sqrt

_EARTH_RADIUS_M = 6_371_000


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> int:
    """Between two (latitude, longitude) points, over the ground."""
    lat_a, lng_a, lat_b, lng_b = map(radians, (*a, *b))
    h = sin((lat_b - lat_a) / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin((lng_b - lng_a) / 2) ** 2
    return round(2 * _EARTH_RADIUS_M * asin(sqrt(h)))
