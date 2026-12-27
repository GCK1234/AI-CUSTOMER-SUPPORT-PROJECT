import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.tools import seed_orders


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    seed_orders(db)
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_order_lookup(client):
    response = client.get("/api/orders/ORD-1001")
    assert response.status_code == 200
    assert response.json()["status"] == "Shipped"


def test_order_chat(client):
    response = client.post("/api/chat", json={"message": "Where is my order ORD-1001?"})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "order_lookup"
    assert data["status"] == "resolved"
    assert "ORD-1001" in data["reply"]


def test_knowledge_chat(client):
    response = client.post("/api/chat", json={"message": "What is the return policy?"})
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "returns"
    assert "30 days" in data["reply"]


def test_escalation_creates_ticket(client):
    chat = client.post("/api/chat", json={"message": "I need to speak to a human agent"})
    assert chat.status_code == 200
    data = chat.json()
    assert data["requires_human"] is True
    assert data["status"] == "escalated"

    tickets = client.get("/api/tickets")
    assert tickets.status_code == 200
    assert len(tickets.json()) == 1
