import logging
import pandas as pd

logger = logging.getLogger(__name__)

VALID_DEPOTS = {"DEL", "BOM", "BLR", "HYD"}
VALID_LICENCES = {"LMV", "HMV"}
VALID_TRUCK_STATUSES = {"available", "maintenance"}
VALID_PRIORITIES = {"standard", "express"}


def validate_dataset(dataframe, dataset_name, id_column):
    """Validate records and quarantine invalid or duplicate records."""

    df = dataframe.copy().reset_index(drop=True)

    reasons = [[] for _ in range(len(df))]

    # Check missing values
    for column in df.columns:
        for index in df.index[df[column].isna()]:
            reasons[index].append(f"Missing value: {column}")

    # Quarantine every record belonging to a duplicate ID group
    duplicate_mask = df[id_column].duplicated(keep=False)

    for index in df.index[duplicate_mask]:
        reasons[index].append(
            f"Duplicate {id_column}: {df.loc[index, id_column]}"
        )

    # Dataset-specific validation
    if dataset_name == "drivers":

        for i, row in df.iterrows():

            if row["depot"] not in VALID_DEPOTS:
                reasons[i].append("Invalid depot")

            if row["licence_class"] not in VALID_LICENCES:
                reasons[i].append("Invalid licence class")

            if not 0 <= row["hours_driven_today"] <= 9:
                reasons[i].append("Invalid driving hours")

            if not 1 <= row["rating"] <= 5:
                reasons[i].append("Invalid driver rating")

            if not isinstance(row["on_duty"], bool):
                reasons[i].append("Invalid on_duty value")

            if not isinstance(row["hazmat_certified"], bool):
                reasons[i].append("Invalid hazmat_certified value")

    elif dataset_name == "trucks":

        for i, row in df.iterrows():

            if row["depot"] not in VALID_DEPOTS:
                reasons[i].append("Invalid depot")

            if row["status"] not in VALID_TRUCK_STATUSES:
                reasons[i].append("Invalid truck status")

            if row["capacity_kg"] <= 0:
                reasons[i].append("Invalid weight capacity")

            if row["capacity_m3"] <= 0:
                reasons[i].append("Invalid volume capacity")

            if row["gvw_kg"] <= 0:
                reasons[i].append("Invalid GVW")

            if not isinstance(row["refrigerated"], bool):
                reasons[i].append("Invalid refrigerated value")

            if not isinstance(row["hazmat_approved"], bool):
                reasons[i].append("Invalid hazmat_approved value")

    elif dataset_name == "orders":

        for i, row in df.iterrows():

            if row["priority"] not in VALID_PRIORITIES:
                reasons[i].append("Invalid order priority")

            if row["weight_kg"] <= 0:
                reasons[i].append("Invalid order weight")

            if row["volume_m3"] <= 0:
                reasons[i].append("Invalid order volume")

            if not -90 <= row["pickup_lat"] <= 90:
                reasons[i].append("Invalid pickup latitude")

            if not -180 <= row["pickup_lon"] <= 180:
                reasons[i].append("Invalid pickup longitude")

            if not -90 <= row["drop_lat"] <= 90:
                reasons[i].append("Invalid drop latitude")

            if not -180 <= row["drop_lon"] <= 180:
                reasons[i].append("Invalid drop longitude")

            if not isinstance(row["temp_controlled"], bool):
                reasons[i].append("Invalid temp_controlled value")

            if not isinstance(row["hazmat"], bool):
                reasons[i].append("Invalid hazmat value")

    # Separate valid and rejected records
    rejected_indices = [
        index for index, errors in enumerate(reasons) if errors
    ]

    valid_indices = [
        index for index, errors in enumerate(reasons) if not errors
    ]

    valid = df.loc[valid_indices].copy()

    rejected = df.loc[rejected_indices].copy()

    rejected["dataset"] = dataset_name
    rejected["rejection_reason"] = [
        "; ".join(reasons[index])
        for index in rejected_indices
    ]

    logger.info(
        "%s validation: %s valid, %s rejected",
        dataset_name,
        len(valid),
        len(rejected)
    )

    return valid, rejected


def validate_all(datasets):
    """Validate all datasets and return valid and rejected records."""

    valid_datasets = {}
    rejected_datasets = []

    configurations = {
        "drivers": "driver_id",
        "trucks": "truck_id",
        "orders": "order_id"
    }

    for dataset_name, id_column in configurations.items():

        valid, rejected = validate_dataset(
            datasets[dataset_name],
            dataset_name,
            id_column
        )

        valid_datasets[dataset_name] = valid
        rejected_datasets.append(rejected)

    rejected_records = pd.concat(
        rejected_datasets,
        ignore_index=True
    )

    logger.info("All dataset validations completed.")

    return {
        "valid": valid_datasets,
        "rejected": rejected_records
    }