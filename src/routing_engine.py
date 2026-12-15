import logging
from collections import Counter

from src.distance import (
    calculate_trip_distance,
    estimate_trip_hours
)

logger = logging.getLogger(__name__)

# Business constraints
MAX_PICKUP_DISTANCE_KM = 100
MAX_DRIVER_HOURS = 9
MAX_GVW_WITHOUT_HMV = 7500


def check_eligibility(
    order,
    driver,
    truck,
    assigned_drivers=None,
    assigned_trucks=None
):
    """Check whether a driver and truck can fulfil an order."""

    assigned_drivers = assigned_drivers or set()
    assigned_trucks = assigned_trucks or set()

    reasons = []

    # 1. Driver and truck availability
    if not bool(driver["on_duty"]):
        reasons.append("Driver is not on duty")

    if truck["status"] != "available":
        reasons.append("Truck is not available")

    if driver["driver_id"] in assigned_drivers:
        reasons.append("Driver already assigned to an open order")

    if truck["truck_id"] in assigned_trucks:
        reasons.append("Truck already assigned to an open order")

    # 2. Weight and volume capacity
    if truck["capacity_kg"] < order["weight_kg"]:
        reasons.append("Insufficient weight capacity")

    if truck["capacity_m3"] < order["volume_m3"]:
        reasons.append("Insufficient volume capacity")

    # 3. Temperature-controlled shipment
    if order["temp_controlled"] and not truck["refrigerated"]:
        reasons.append("Refrigerated truck required")

    # 4. Hazardous materials
    if order["hazmat"]:
        if not truck["hazmat_approved"]:
            reasons.append("Hazmat-approved truck required")

        if not driver["hazmat_certified"]:
            reasons.append("Hazmat-certified driver required")

    # 5. Heavy motor vehicle licence
    if (
        truck["gvw_kg"] > MAX_GVW_WITHOUT_HMV
        and driver["licence_class"] != "HMV"
    ):
        reasons.append("HMV licence required")

    # 6. Driver and truck must belong to the same depot
    if driver["depot"] != truck["depot"]:
        reasons.append("Driver and truck depot mismatch")

    distances = None
    estimated_hours = None

    try:
        # Calculate journey distances
        distances = calculate_trip_distance(
            truck["depot"],
            order["pickup_lat"],
            order["pickup_lon"],
            order["drop_lat"],
            order["drop_lon"]
        )

        # 7. Pickup must be within 100 km of depot
        if distances["depot_to_pickup_km"] > MAX_PICKUP_DISTANCE_KM:
            reasons.append("Pickup exceeds 100 km depot radius")

        # 8. Driver cannot exceed 9 driving hours
        estimated_hours = estimate_trip_hours(
            distances["total_distance_km"]
        )

        total_driver_hours = (
            float(driver["hours_driven_today"]) + estimated_hours
        )

        if total_driver_hours > MAX_DRIVER_HOURS:
            reasons.append("Driver exceeds 9-hour daily driving limit")

    except (ValueError, TypeError) as error:
        reasons.append(f"Distance calculation failed: {error}")

    return {
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "distances": distances,
        "estimated_hours": estimated_hours
    }


def calculate_pair_score(order, driver, truck):
    """
    Calculate driver-truck combination score.
    Lower score indicates a better combination.
    """

    weight_waste = (
        float(truck["capacity_kg"]) - float(order["weight_kg"])
    ) / float(truck["capacity_kg"])

    volume_waste = (
        float(truck["capacity_m3"]) - float(order["volume_m3"])
    ) / float(truck["capacity_m3"])

    capacity_waste = weight_waste + volume_waste

    rating_penalty = (
        5.0 - float(driver["rating"])
    ) * 0.1

    return round(capacity_waste + rating_penalty, 6)


def find_best_assignment(
    order,
    drivers,
    trucks,
    assigned_drivers=None,
    assigned_trucks=None
):
    """Find the best eligible driver-truck combination."""

    assigned_drivers = assigned_drivers or set()
    assigned_trucks = assigned_trucks or set()

    eligible_pairs = []
    rejection_counts = Counter()

    # Evaluate all possible combinations
    for _, driver in drivers.iterrows():

        for _, truck in trucks.iterrows():

            result = check_eligibility(
                order=order,
                driver=driver,
                truck=truck,
                assigned_drivers=assigned_drivers,
                assigned_trucks=assigned_trucks
            )

            if result["eligible"]:

                score = calculate_pair_score(
                    order,
                    driver,
                    truck
                )

                eligible_pairs.append({
                    "driver": driver,
                    "truck": truck,
                    "score": score,
                    "distances": result["distances"],
                    "estimated_hours": result["estimated_hours"]
                })

            else:
                rejection_counts.update(result["reasons"])

    # No eligible combination
    if not eligible_pairs:

        logger.warning(
            "Order %s could not be routed.",
            order["order_id"]
        )

        return {
            "routed": False,
            "order_id": order["order_id"],
            "reason": "No eligible driver-truck combination found.",
            "blocked_rules": [
                {
                    "rule": reason,
                    "combinations_blocked": count
                }
                for reason, count in rejection_counts.most_common()
            ]
        }

    # Select the best combination
    best_pair = min(
        eligible_pairs,
        key=lambda pair: (
            pair["score"],
            str(pair["driver"]["driver_id"]),
            str(pair["truck"]["truck_id"])
        )
    )

    driver = best_pair["driver"]
    truck = best_pair["truck"]

    logger.info(
        "Order %s assigned to Driver %s and Truck %s.",
        order["order_id"],
        driver["driver_id"],
        truck["truck_id"]
    )

    return {
        "routed": True,
        "order_id": order["order_id"],

        "driver": {
            "driver_id": driver["driver_id"],
            "name": driver["name"],
            "licence_class": driver["licence_class"],
            "rating": float(driver["rating"]),
            "depot": driver["depot"]
        },

        "truck": {
            "truck_id": truck["truck_id"],
            "type": truck["type"],
            "capacity_kg": int(truck["capacity_kg"]),
            "capacity_m3": float(truck["capacity_m3"]),
            "depot": truck["depot"]
        },

        "estimated_hours": best_pair["estimated_hours"],

        "distances": best_pair["distances"],

        "score": best_pair["score"],

        "reason": (
            "Selected the eligible driver-truck combination "
            "with the lowest capacity-waste and driver-rating score. "
            "All mandatory routing rules were satisfied."
        )
    }


def route_orders(
    orders,
    drivers,
    trucks,
    assigned_drivers=None,
    assigned_trucks=None
):
    """Route multiple orders, prioritizing express orders."""

    assigned_drivers = set(assigned_drivers or [])
    assigned_trucks = set(assigned_trucks or [])

    sorted_orders = orders.copy()

    sorted_orders["_priority_rank"] = (
        sorted_orders["priority"]
        .map({"express": 0, "standard": 1})
        .fillna(2)
    )

    sorted_orders = sorted_orders.sort_values(
        by=["_priority_rank", "order_id"],
        kind="stable"
    )

    results = []

    for _, order in sorted_orders.iterrows():

        result = find_best_assignment(
            order,
            drivers,
            trucks,
            assigned_drivers,
            assigned_trucks
        )

        results.append(result)

        # Reserve resources for subsequent batch orders
        if result["routed"]:

            assigned_drivers.add(
                result["driver"]["driver_id"]
            )

            assigned_trucks.add(
                result["truck"]["truck_id"]
            )

    return results