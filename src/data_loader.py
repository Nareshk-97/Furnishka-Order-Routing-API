import logging

logger = logging.getLogger(__name__)


REQUIRED_COLUMNS = {
    "drivers": [
        "driver_id", "name", "licence_class",
        "hazmat_certified", "depot",
        "hours_driven_today", "on_duty", "rating"
    ],
    "trucks": [
        "truck_id", "type", "capacity_kg",
        "capacity_m3", "gvw_kg", "refrigerated",
        "hazmat_approved", "depot", "status"
    ],
    "orders": [
        "order_id", "customer", "pickup_lat",
        "pickup_lon", "drop_lat", "drop_lon",
        "weight_kg", "volume_m3",
        "temp_controlled", "hazmat", "priority"
    ]
}


def validate_columns(datasets):
    """Check whether all required CSV columns exist."""

    for dataset_name, required in REQUIRED_COLUMNS.items():
        dataframe = datasets[dataset_name]

        missing = set(required) - set(dataframe.columns)

        if missing:
            raise ValueError(
                f"{dataset_name} missing columns: {sorted(missing)}"
            )

        logger.info(
            "%s column validation successful.",
            dataset_name
        )

    return True


def load_fleet_data(datasets):
    """Prepare driver, truck and order datasets."""

    validate_columns(datasets)

    drivers = datasets["drivers"].copy()
    trucks = datasets["trucks"].copy()
    orders = datasets["orders"].copy()

    logger.info("Fleet data loaded successfully.")

    return {
        "drivers": drivers,
        "trucks": trucks,
        "orders": orders
    }