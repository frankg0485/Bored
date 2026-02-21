from __future__ import annotations

import pathlib

import pytest

from backend.app import create_app
from backend.extensions import db


@pytest.fixture()
def app(tmp_path: pathlib.Path):
    db_file = tmp_path / "test.db"
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "VECTOR_DB_PROVIDER": "inmemory",
            "DEFAULT_CANDIDATE_K": 50,
            "DEFAULT_PLAN_K": 5,
            "EMBEDDING_DIM": 32,
        }
    )

    with app.app_context():
        db.drop_all()
        db.create_all()

    return app


@pytest.fixture()
def client(app):
    return app.test_client()
