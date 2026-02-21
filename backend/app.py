from __future__ import annotations

import logging
from typing import Any

from flask import Flask, jsonify
from flask_cors import CORS

from backend.config import from_env
from backend.extensions import db
from backend.services.vector_store import create_vector_store


def create_app(config_object: Any | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(from_env())
    CORS(app)

    if config_object is not None:
        if isinstance(config_object, dict):
            app.config.update(config_object)
        else:
            app.config.from_object(config_object)

    _configure_logging(app)

    db.init_app(app)

    with app.app_context():
        from backend.db import models  # noqa: F401

        db.create_all()
        app.extensions["vector_store"] = create_vector_store(app.config)

        # InMemoryVectorStore is ephemeral — rebuild the event index on every startup
        # so that recommend/plan scripts work without running ingest.py first.
        if (app.config.get("VECTOR_DB_PROVIDER") or "").lower() == "inmemory":
            from backend.pipeline.embed import build_event_index
            build_event_index()

    register_routes(app)
    register_error_handlers(app)
    return app


def register_routes(app: Flask) -> None:
    from backend.pipeline.routes.admin import admin_bp
    from backend.pipeline.routes.feedback import feedback_bp
    from backend.pipeline.routes.group import group_bp
    from backend.pipeline.routes.health import health_bp
    from backend.pipeline.routes.plan import plan_bp
    from backend.pipeline.routes.recommend import recommend_bp
    from backend.pipeline.routes.friends import friends_bp
    from backend.pipeline.routes.search import search_bp
    from backend.pipeline.routes.user import user_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(plan_bp)
    app.register_blueprint(recommend_bp)
    app.register_blueprint(feedback_bp)
    app.register_blueprint(group_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(friends_bp)


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ValueError)
    def handle_value_error(error: ValueError):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(404)
    def handle_not_found(_error):
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(Exception)
    def handle_unknown_error(error: Exception):
        app.logger.exception("Unhandled server error", exc_info=error)
        return jsonify({"error": "internal server error"}), 500


def _configure_logging(app: Flask) -> None:
    logging.basicConfig(level=app.config.get("LOG_LEVEL", "INFO"))
