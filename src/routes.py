from flask import Blueprint, jsonify, request
import sqlite3

from src.database import (
    get_connection,
    route_order,
    route_batch,
    get_assignment,
    get_all_assignments,
    cancel_assignment,
    complete_assignment
)

api = Blueprint("api", __name__)


@api.route("/health", methods=["GET"])
def health():

    return jsonify({
        "status": "healthy",
        "service": "Order Routing API"
    }), 200


@api.route("/drivers", methods=["GET"])
def get_drivers():

    connection = get_connection()

    try:
        available = request.args.get("available")

        query = "SELECT * FROM drivers"
        parameters = []

        if available is not None:
            if available.lower() not in ("true", "false"):
                return jsonify({
                    "error": "available must be true or false"
                }), 400

            query += " WHERE on_duty = ?"
            parameters.append(
                1 if available.lower() == "true" else 0
            )

        rows = connection.execute(
            query, parameters
        ).fetchall()

        return jsonify([
            dict(row) for row in rows
        ]), 200

    finally:
        connection.close()


@api.route("/trucks", methods=["GET"])
def get_trucks():

    connection = get_connection()

    try:
        available = request.args.get("available")

        query = "SELECT * FROM trucks"
        parameters = []

        if available is not None:
            if available.lower() not in ("true", "false"):
                return jsonify({
                    "error": "available must be true or false"
                }), 400

            query += " WHERE status = ?"
            parameters.append(
                "available" if available.lower() == "true"
                else "maintenance"
            )

        rows = connection.execute(
            query, parameters
        ).fetchall()

        return jsonify([
            dict(row) for row in rows
        ]), 200

    finally:
        connection.close()


@api.route("/orders/route", methods=["POST"])
def route_single_order():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request body must be a JSON object"
        }), 400

    order_id = data.get("order_id")

    if not isinstance(order_id, str) or not order_id.strip():
        return jsonify({
            "error": "A valid order_id is required"
        }), 400

    try:
        result = route_order(order_id.strip())

        return jsonify(result), 200

    except sqlite3.Error:
        return jsonify({
            "error": "Database operation failed"
        }), 500

    except Exception:
        return jsonify({
            "error": "Unexpected routing error"
        }), 500


@api.route("/orders/route-batch", methods=["POST"])
def route_multiple_orders():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request body must be a JSON object"
        }), 400

    order_ids = data.get("order_ids")

    if (
        not isinstance(order_ids, list)
        or not order_ids
        or not all(
            isinstance(item, str) and item.strip()
            for item in order_ids
        )
    ):
        return jsonify({
            "error": "order_ids must be a non-empty list of strings"
        }), 400

    if len(order_ids) != len(set(order_ids)):
        return jsonify({
            "error": "Duplicate order IDs are not allowed in a batch"
        }), 400

    try:
        results = route_batch(
            [item.strip() for item in order_ids]
        )

        return jsonify({
            "total_orders": len(results),
            "results": results
        }), 200

    except sqlite3.Error:
        return jsonify({
            "error": "Database operation failed"
        }), 500

    except Exception:
        return jsonify({
            "error": "Unexpected batch routing error"
        }), 500


@api.route("/assignments", methods=["GET"])
def list_assignments():

    return jsonify({
        "assignments": get_all_assignments()
    }), 200


@api.route("/assignments/<order_id>", methods=["GET"])
def assignment_details(order_id):

    assignment = get_assignment(order_id)

    if assignment is None:
        return jsonify({
            "error": "Assignment not found"
        }), 404

    return jsonify(assignment), 200


@api.route("/assignments/<order_id>", methods=["DELETE"])
def delete_assignment(order_id):

    result = cancel_assignment(order_id)

    status_code = 200 if result["success"] else 409

    if result.get("reason") == "Assignment not found.":
        status_code = 404

    return jsonify(result), status_code


@api.route(
    "/assignments/<order_id>/complete",
    methods=["POST"]
)
def complete_order_assignment(order_id):

    result = complete_assignment(order_id)

    status_code = 200 if result["success"] else 409

    if result.get("reason") == "Assignment not found.":
        status_code = 404

    return jsonify(result), status_code