import os

os.environ["JWT_SECRET"] = "x" * 40
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from fastapi.testclient import TestClient

from app.database import Base, engine
from app.deps import write_limiter
from app.main import app


def test_flow():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        r = c.post("/api/auth/register", json={"name": "A", "email": "a@example.com",
                   "password": "rahasia123", "password_confirmation": "rahasia123"})
        assert r.status_code == 201, r.text
        r = c.post("/api/auth/login", json={"email": "a@example.com", "password": "rahasia123"})
        old = r.json()["data"]["refresh_token"]
        bad = {"Authorization": "Bearer " + old}
        assert c.post("/api/auth/logout", headers=bad).status_code == 401
        r = c.post("/api/auth/refresh", json={"refresh_token": old})
        assert r.status_code == 200, r.text
        new = r.json()["data"]["refresh_token"]
        assert c.post("/api/auth/refresh", json={"refresh_token": old}).status_code == 401
        h = {"Authorization": "Bearer " + r.json()["data"]["authentication_token"]}
        item = {"title": "Kaos", "price": 99.99, "category": "Clothes",
                "images": ["https://example.com/a.jpg"]}
        assert c.post("/api/products", json=item).status_code == 401
        r = c.post("/api/products", json=item, headers=h)
        assert r.status_code == 201, r.text
        url = f"/api/products/{r.json()['data']['id']}"
        assert c.post("/api/products", json=item, headers=h).status_code == 429
        assert c.get("/api/products?search=kao").json()["meta"]["total"] == 1
        assert c.get(url).status_code == 200
        write_limiter.hits.clear()
        assert c.put(url, json={"price": 50}, headers=h).json()["data"]["price"] == 50
        assert c.get(url).json()["data"]["price"] == 50
        write_limiter.hits.clear()
        r = c.put(url, json={"title": None}, headers=h)
        assert r.status_code == 400 and "title" in r.json()["errors"]
        write_limiter.hits.clear()
        assert c.delete(url, headers=h).status_code == 200
        assert c.get(url).status_code == 404
        assert c.post("/api/auth/logout", headers=h).status_code == 200
        assert c.post("/api/auth/logout", headers=h).status_code == 401
        assert c.post("/api/auth/refresh", json={"refresh_token": new}).status_code == 401
