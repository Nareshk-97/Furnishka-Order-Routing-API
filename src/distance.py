import math

# Earth's radius in kilometers
EARTH_RADIUS_KM = 6371

# Depot coordinates
DEPOT_COORDINATES = {
    "DEL": (28.6139, 77.2090),
    "BOM": (19.0760, 72.8777),
    "BLR": (12.9716, 77.5946),
    "HYD": (17.3850, 78.4867)
}


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate straight-line distance between two coordinates.
    Returns distance in kilometers.
    """

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return EARTH_RADIUS_KM * c


def calculate_trip_distance(depot, pickup_lat, pickup_lon,
                            drop_lat, drop_lon):
    """
    Calculate total trip distance:
    Depot to pickup + Pickup to drop.
    """

    if depot not in DEPOT_COORDINATES:
        raise ValueError(f"Unknown depot: {depot}")

    depot_lat, depot_lon = DEPOT_COORDINATES[depot]

    depot_to_pickup = haversine_distance(
        depot_lat,
        depot_lon,
        pickup_lat,
        pickup_lon
    )

    pickup_to_drop = haversine_distance(
        pickup_lat,
        pickup_lon,
        drop_lat,
        drop_lon
    )

    return {
        "depot_to_pickup_km": round(depot_to_pickup, 2),
        "pickup_to_drop_km": round(pickup_to_drop, 2),
        "total_distance_km": round(
            depot_to_pickup + pickup_to_drop, 2
        )
    }


def estimate_trip_hours(total_distance_km):
    """
    Estimate driving time at 40 km/h
    plus 0.5 hours handling time.
    """

    return round((total_distance_km / 40) + 0.5, 2)