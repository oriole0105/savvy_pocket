import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import app.db as app_db
import app.main as app_main
from app.db import Base, get_db
from app.main import app


def _make_test_engine(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragma(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    return engine


@pytest.fixture(scope="function")
def client(tmp_path, monkeypatch):
    engine = _make_test_engine(tmp_path)
    TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    # Patch everywhere the engine / SessionLocal is referenced
    monkeypatch.setattr(app_db, "engine", engine)
    monkeypatch.setattr(app_db, "SessionLocal", TestSession)
    monkeypatch.setattr(app_main, "engine", engine)       # lifespan: create_all(bind=engine)
    monkeypatch.setattr(app_main, "SessionLocal", TestSession)  # lifespan: SessionLocal()

    def override_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
