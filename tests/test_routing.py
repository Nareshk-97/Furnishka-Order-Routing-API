import pytest

from src.routing_engine import (
    check_eligibility,
    calculate_pair_score
)


@pytest.fixture
def order():
    return {
        "order_id": "TEST001",
        "weight_kg": 1000,
        "volume_m3": 5,
        "temp_controlled": False,
        "hazmat": False,
        "pickup_lat": 28.60,
        "pickup_lon": 77.20,
        "drop_lat": 28.70,
        "drop_lon": 77.30,
    }


@pytest.fixture
def driver():
    return {
        "driver_id": "D001",
        "depot": "DEL",
        "on_duty": True,
        "licence_class": "LMV",
        "hazmat_certified": False,
        "hours_driven_today": 2,
        "rating": 4.5,
    }


@pytest.fixture
def truck():
    return {
        "truck_id": "T001",
        "depot": "DEL",
        "status": "available",
        "capacity_kg": 2000,
        "capacity_m3": 10,
        "refrigerated": False,
        "hazmat_approved": False,
        "gvw_kg": 5000,
    }


# 1. Valid driver-truck assignment
def test_valid_assignment(order, driver, truck):
    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is True
    assert result["reasons"] == []


# 2. Driver must be on duty
def test_driver_not_on_duty(order, driver, truck):
    driver["on_duty"] = False

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Driver is not on duty" in result["reasons"]


# 3. Truck must be available
def test_truck_not_available(order, driver, truck):
    truck["status"] = "maintenance"

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Truck is not available" in result["reasons"]


# 4. Weight capacity validation
def test_insufficient_weight_capacity(order, driver, truck):
    truck["capacity_kg"] = 500

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Insufficient weight capacity" in result["reasons"]


# 5. Volume capacity validation
def test_insufficient_volume_capacity(order, driver, truck):
    truck["capacity_m3"] = 2

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Insufficient volume capacity" in result["reasons"]


# 6. Refrigerated truck requirement
def test_refrigeration_required(order, driver, truck):
    order["temp_controlled"] = True

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Refrigerated truck required" in result["reasons"]


# 7. Hazmat-approved truck requirement
def test_hazmat_truck_requirement(order, driver, truck):
    order["hazmat"] = True

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Hazmat-approved truck required" in result["reasons"]


# 8. Hazmat-certified driver requirement
def test_hazmat_driver_requirement(order, driver, truck):
    order["hazmat"] = True
    truck["hazmat_approved"] = True

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Hazmat-certified driver required" in result["reasons"]


# 9. HMV licence requirement
def test_hmv_requirement(order, driver, truck):
    truck["gvw_kg"] = 9000

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "HMV licence required" in result["reasons"]


# 10. Driver and truck must belong to same depot
def test_driver_truck_depot_mismatch(order, driver, truck):
    truck["depot"] = "BOM"

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Driver and truck depot mismatch" in result["reasons"]


# 11. Pickup must be within 100 km of depot
def test_pickup_exceeds_depot_radius(order, driver, truck):
    order["pickup_lat"] = 30.50

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Pickup exceeds 100 km depot radius" in result["reasons"]


# 12. Driver cannot exceed 9 daily driving hours
def test_driver_hours_limit(order, driver, truck):
    driver["hours_driven_today"] = 8.5

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is False
    assert "Driver exceeds 9-hour daily driving limit" in result["reasons"]


# 13. Driver already assigned to another order
def test_assigned_driver_unavailable(order, driver, truck):
    result = check_eligibility(
        order,
        driver,
        truck,
        assigned_drivers={"D001"}
    )

    assert result["eligible"] is False
    assert "Driver already assigned to an open order" in result["reasons"]


# 14. Truck already assigned to another order
def test_assigned_truck_unavailable(order, driver, truck):
    result = check_eligibility(
        order,
        driver,
        truck,
        assigned_trucks={"T001"}
    )

    assert result["eligible"] is False
    assert "Truck already assigned to an open order" in result["reasons"]


# 15. Valid hazmat combination
def test_valid_hazmat_assignment(order, driver, truck):
    order["hazmat"] = True
    truck["hazmat_approved"] = True
    driver["hazmat_certified"] = True

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is True


# 16. Valid HMV combination
def test_valid_hmv_assignment(order, driver, truck):
    truck["gvw_kg"] = 9000
    driver["licence_class"] = "HMV"

    result = check_eligibility(order, driver, truck)

    assert result["eligible"] is True


# 17. Pair scoring
def test_pair_score_is_numeric(order, driver, truck):
    score = calculate_pair_score(order, driver, truck)

    assert isinstance(score, (int, float))
    assert score >= 0


# 18. Journey estimation
def test_trip_estimation(order, driver, truck):
    result = check_eligibility(order, driver, truck)

    assert result["estimated_hours"] is not None
    assert result["distances"]["total_distance_km"] > 0