import logging

from flask import Flask, jsonify

from src.extract import extract_all
from src.data_loader import load_fleet_data
from src.validation import validate_all
from src.database import initialize_database
from src.routes import api


def create_app():

    logging.basicConfig(level=logging.INFO)

    app = Flask(__name__)

    # Extract source datasets
    datasets = extract_all()

    # Load datasets
    loaded_data = load_fleet_data(datasets)

    # Validate datasets
    validation_result = validate_all(loaded_data)

    # Initialize database with valid records
    initialize_database(validation_result["valid"])

    # Register API routes
    app.register_blueprint(api)

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Endpoint not found"
        }), 404

    return app


app = create_app()


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )