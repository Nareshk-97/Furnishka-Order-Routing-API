import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def extract_csv(filename):
    """Extract a CSV file from the data directory."""

    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    dataframe = pd.read_csv(file_path)

    logger.info(
        "Extracted %s | Rows: %s | Columns: %s",
        filename,
        len(dataframe),
        len(dataframe.columns)
    )

    return dataframe


def extract_all():
    """Extract all fleet and order datasets."""

    datasets = {
        "drivers": extract_csv("drivers.csv"),
        "trucks": extract_csv("trucks.csv"),
        "orders": extract_csv("orders.csv")
    }

    logger.info("All datasets extracted successfully.")

    return datasets