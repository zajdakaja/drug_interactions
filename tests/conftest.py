import pytest
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.data_store import Base, get_db

# Mock database for tests
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    
    yield session
    
    session.close()
    transaction.rollback()
    connection.close()

from fastapi import Request

@pytest.fixture
def client(db_session):
    def override_get_db(request: Request):
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        # Mock app state clients
        c.app.state.db_engine = MagicMock()
        c.app.state.mongo_client = MagicMock()
        c.app.state.qdrant_client = MagicMock()
        yield c
    app.dependency_overrides.clear()

@pytest.fixture
def mock_qdrant(mocker):
    return mocker.patch("app.vector_search.get_qdrant_client")

@pytest.fixture
def mock_mongo(mocker):
    return mocker.patch("app.data_store.get_mongo_client")

@pytest.fixture
def mock_fda(mocker):
    return mocker.patch("app.data_fetch.requests.get")

@pytest.fixture
def mock_openai(mocker):
    return mocker.patch("openai.ChatCompletion.create")
