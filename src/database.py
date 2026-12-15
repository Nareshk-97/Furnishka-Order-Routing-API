import json
import logging
import sqlite3

from pathlib import Path

import pandas as pd

from src.routing_engine import find_best_assignment

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "output"
DATABASE_PATH = DATABASE_DIR / "routing_database.db"


def get_connection():
    """Create a SQLite database connection."""

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30,
        isolation_level=None
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database(datasets):
    """Create database tables and load initial validated datasets."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute("""
            CREATE TABLE IF NOT EXISTS drivers (
                driver_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                licence_class TEXT NOT NULL,
                hazmat_certified INTEGER NOT NULL,
                depot TEXT NOT NULL,
                hours_driven_today REAL NOT NULL,
                on_duty INTEGER NOT NULL,
                rating REAL NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS trucks (
                truck_id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                capacity_kg REAL NOT NULL,
                capacity_m3 REAL NOT NULL,
                gvw_kg REAL NOT NULL,
                refrigerated INTEGER NOT NULL,
                hazmat_approved INTEGER NOT NULL,
                depot TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer TEXT NOT NULL,
                pickup_lat REAL NOT NULL,
                pickup_lon REAL NOT NULL,
                drop_lat REAL NOT NULL,
                drop_lon REAL NOT NULL,
                weight_kg REAL NOT NULL,
                volume_m3 REAL NOT NULL,
                temp_controlled INTEGER NOT NULL,
                hazmat INTEGER NOT NULL,
                priority TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS assignments (
                assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL UNIQUE,
                driver_id TEXT NOT NULL,
                truck_id TEXT NOT NULL,
                estimated_hours REAL NOT NULL,
                total_distance_km REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'assigned',
                result_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT,
                FOREIGN KEY(order_id) REFERENCES orders(order_id),
                FOREIGN KEY(driver_id) REFERENCES drivers(driver_id),
                FOREIGN KEY(truck_id) REFERENCES trucks(truck_id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_assignment_status
            ON assignments(status)
        """)

        # Load initial data only when each table is empty.
        for table_name in ("drivers", "trucks", "orders"):

            count = connection.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            ).fetchone()[0]

            if count == 0:

                dataframe = datasets[table_name]

                dataframe.to_sql(
                    table_name,
                    connection,
                    if_exists="append",
                    index=False
                )

                logger.info(
                    "Loaded %s records into %s.",
                    len(dataframe),
                    table_name
                )

        connection.commit()

        logger.info("Database initialized successfully.")

    except Exception:
        connection.rollback()
        logger.exception("Database initialization failed.")
        raise

    finally:
        connection.close()


def get_table_dataframe(connection, table_name):
    """Read a database table into a pandas DataFrame."""

    allowed_tables = {"drivers", "trucks", "orders"}

    if table_name not in allowed_tables:
        raise ValueError("Invalid table name")

    return pd.read_sql_query(
        f"SELECT * FROM {table_name}",
        connection
    )


def route_order(order_id):
    """Route an order and save its assignment atomically."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        # Check for an existing assignment.
        existing = connection.execute(
            """
            SELECT result_json, status
            FROM assignments
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        # Handle existing assignments.
        if existing:

            connection.commit()

            if existing["status"] == "cancelled":
                return {
                    "routed": False,
                    "order_id": order_id,
                    "status": "cancelled",
                    "reason": (
                        "This order's assignment has been cancelled."
                    )
                }

            result = json.loads(existing["result_json"])
            result["idempotent_retry"] = True
            result["status"] = existing["status"]

            return result

        # Retrieve the requested order.
        order_row = connection.execute(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id,)
        ).fetchone()

        if not order_row:

            connection.rollback()

            return {
                "routed": False,
                "order_id": order_id,
                "reason": "Order not found."
            }

        order = dict(order_row)

        # Load current fleet information.
        drivers = get_table_dataframe(connection, "drivers")
        trucks = get_table_dataframe(connection, "trucks")

        # Find resources assigned to open orders.
        open_assignments = connection.execute("""
            SELECT driver_id, truck_id
            FROM assignments
            WHERE status = 'assigned'
        """).fetchall()

        assigned_drivers = {
            row["driver_id"] for row in open_assignments
        }

        assigned_trucks = {
            row["truck_id"] for row in open_assignments
        }

        # Execute routing engine.
        result = find_best_assignment(
            order=order,
            drivers=drivers,
            trucks=trucks,
            assigned_drivers=assigned_drivers,
            assigned_trucks=assigned_trucks
        )

        # Unroutable order.
        if not result["routed"]:
            connection.commit()
            return result

        # Store successful assignment.
        connection.execute(
            """
            INSERT INTO assignments (
                order_id,
                driver_id,
                truck_id,
                estimated_hours,
                total_distance_km,
                status,
                result_json
            )
            VALUES (?, ?, ?, ?, ?, 'assigned', ?)
            """,
            (
                order_id,
                result["driver"]["driver_id"],
                result["truck"]["truck_id"],
                result["estimated_hours"],
                result["distances"]["total_distance_km"],
                json.dumps(result)
            )
        )

        connection.commit()

        result["idempotent_retry"] = False
        result["status"] = "assigned"

        logger.info("Order %s successfully assigned.", order_id)

        return result

    except Exception:
        connection.rollback()
        logger.exception("Routing failed for order %s", order_id)
        raise

    finally:
        connection.close()


def route_batch(order_ids):
    """Route multiple orders, prioritizing express orders."""

    if not order_ids:
        return []

    connection = get_connection()

    try:
        placeholders = ",".join("?" for _ in order_ids)

        rows = connection.execute(
            f"""
            SELECT order_id, priority
            FROM orders
            WHERE order_id IN ({placeholders})
            """,
            order_ids
        ).fetchall()

        priority_order = {
            "express": 0,
            "standard": 1
        }

        sorted_orders = sorted(
            rows,
            key=lambda row: (
                priority_order.get(row["priority"], 2),
                row["order_id"]
            )
        )

    finally:
        connection.close()

    results = []

    for row in sorted_orders:
        results.append(route_order(row["order_id"]))

    return results


def get_assignment(order_id):
    """Retrieve an assignment using its order ID."""

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM assignments
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not row:
            return None

        assignment = dict(row)

        assignment["result"] = json.loads(
            assignment.pop("result_json")
        )

        return assignment

    finally:
        connection.close()


def get_all_assignments():
    """Retrieve all assignments."""

    connection = get_connection()

    try:
        rows = connection.execute("""
            SELECT *
            FROM assignments
            ORDER BY created_at DESC
        """).fetchall()

        results = []

        for row in rows:

            assignment = dict(row)

            assignment["result"] = json.loads(
                assignment.pop("result_json")
            )

            results.append(assignment)

        return results

    finally:
        connection.close()


def cancel_assignment(order_id):
    """Cancel an open assignment and release its resources."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT status
            FROM assignments
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not row:

            connection.rollback()

            return {
                "success": False,
                "reason": "Assignment not found."
            }

        if row["status"] != "assigned":

            connection.rollback()

            return {
                "success": False,
                "reason": "Only open assignments can be cancelled."
            }

        connection.execute(
            """
            UPDATE assignments
            SET status = 'cancelled'
            WHERE order_id = ?
            """,
            (order_id,)
        )

        connection.commit()

        logger.info("Order %s cancelled.", order_id)

        return {
            "success": True,
            "order_id": order_id,
            "status": "cancelled",
            "message": "Assignment cancelled. Resources released."
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def complete_assignment(order_id):
    """Complete an assignment and update driver working hours."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT driver_id, estimated_hours, status
            FROM assignments
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not row:

            connection.rollback()

            return {
                "success": False,
                "reason": "Assignment not found."
            }

        if row["status"] != "assigned":

            connection.rollback()

            return {
                "success": False,
                "reason": "Only open assignments can be completed."
            }

        driver_id = row["driver_id"]
        estimated_hours = row["estimated_hours"]

        # Update driver working hours.
        driver_row = connection.execute(
            """
            SELECT hours_driven_today
            FROM drivers
            WHERE driver_id = ?
            """,
            (driver_id,)
        ).fetchone()

        if not driver_row:
            raise ValueError("Assigned driver not found.")

        new_hours = (
            driver_row["hours_driven_today"] + estimated_hours
        )

        if new_hours > 9:
            raise ValueError(
                "Completing this assignment would exceed "
                "the driver's 9-hour daily limit."
            )

        connection.execute(
            """
            UPDATE drivers
            SET hours_driven_today = ?
            WHERE driver_id = ?
            """,
            (new_hours, driver_id)
        )

        # Mark assignment as completed.
        connection.execute(
            """
            UPDATE assignments
            SET status = 'completed',
                completed_at = CURRENT_TIMESTAMP
            WHERE order_id = ?
            """,
            (order_id,)
        )

        connection.commit()

        logger.info("Order %s completed.", order_id)

        return {
            "success": True,
            "order_id": order_id,
            "driver_id": driver_id,
            "updated_hours": round(new_hours, 2),
            "status": "completed",
            "message": "Order completed. Resources released."
        }

    except Exception:
        connection.rollback()
        logger.exception("Could not complete order %s", order_id)
        raise

    finally:
        connection.close()