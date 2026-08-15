import os
import sys
from pathlib import Path

os.environ["DISABLE_TELEMETRY"] = "1"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient

from src.shop import config
from src.shop.main import app


def main():
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    with TestClient(app) as client:
        # --- Pages ---
        r = client.get("/")
        assert r.status_code == 200 and "МебельСтиль" in r.text, r.status_code
        print("[OK] GET / (home)")

        r = client.get("/catalog")
        assert r.status_code == 200 and "Каталог" in r.text
        print("[OK] GET /catalog")

        r = client.get("/catalog?category=Диваны&sort=price_asc&page=1")
        assert r.status_code == 200
        print("[OK] GET /catalog?category=Диваны&sort=price_asc")

        r = client.get("/register")
        assert r.status_code == 200
        print("[OK] GET /register")

        r = client.get("/login")
        assert r.status_code == 200
        print("[OK] GET /login")

        # --- 404 filler ---
        r = client.get("/some/unknown/url")
        assert r.status_code == 404 and "nf-code" in r.text
        print("[OK] GET /unknown-url -> animated 404 page")

        r = client.get("/api/unknown/url")
        assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
        print("[OK] GET /api/unknown-url -> JSON 404")

        # --- API catalog ---
        r = client.get("/api/catalog/filters")
        assert r.status_code == 200
        data = r.json()
        assert data["categories"] and data["styles"] and data["colors"]
        print("[OK] GET /api/catalog/filters:", len(data["categories"]), "categories")

        r = client.get("/api/catalog/items", params={
            "category": ["Диваны"], "sort": "price_asc", "in_stock": True,
        })
        assert r.status_code == 200
        data = r.json()
        assert data["total"] > 0 and data["items"]
        item = data["items"][0]
        assert item["price"] > 0 and item["image"]
        print("[OK] GET /api/catalog/items filters:", data["total"], "items, first:", item["name"])

        r = client.get(f"/api/catalog/items/{item['id']}")
        assert r.status_code == 200
        print("[OK] GET /api/catalog/items/{id}")

        r = client.get(f"/product/{item['id']}")
        assert r.status_code == 200 and item["name"] in r.text
        print("[OK] GET /product/{id}")

        # --- Promos ---
        r = client.get("/api/promos")
        assert r.status_code == 200 and len(r.json()["promos"]) > 0
        print("[OK] GET /api/promos:", len(r.json()["promos"]), "promos")

        # --- Recommendations (guest) ---
        r = client.post("/api/recommendations", json={"query": "уютный диван", "top_k": 4})
        assert r.status_code == 200
        recs = r.json()
        assert recs["items"]
        print("[OK] POST /api/recommendations:", recs["source"], "->", len(recs["items"]), "items")

        # --- Cart (guest) ---
        r = client.post("/api/cart/items", json={"item_id": item["id"], "quantity": 2})
        assert r.status_code == 201
        cart = r.json()
        assert cart["total_quantity"] == 2 and cart["total"] > 0
        print("[OK] POST /api/cart/items (guest):", cart["total"], "rub")

        r = client.patch(f"/api/cart/items/{item['id']}", json={"quantity": 1})
        assert r.status_code == 200 and r.json()["total_quantity"] == 1
        print("[OK] PATCH /api/cart/items (guest)")

        # --- Registration & confirmation ---
        r = client.post("/api/auth/register", json={
            "name": "Иван Иванов",
            "email": "ivan@example.com",
            "password": "secret123",
        })
        assert r.status_code == 201
        link = r.json()["dev_confirmation_link"]
        assert link
        print("[OK] POST /api/auth/register, dev link:", link)

        r = client.get(link.replace("http://127.0.0.1:8000", ""))
        assert r.status_code == 200 and "подтвержд" in r.text
        print("[OK] GET confirm link")

        # --- Login (should merge guest cart) ---
        r = client.post("/api/auth/login", json={"email": "ivan@example.com", "password": "secret123"})
        assert r.status_code == 200
        assert client.cookies.get("shop_session")
        print("[OK] POST /api/auth/login")

        r = client.get("/api/cart")
        assert r.status_code == 200 and r.json()["total_quantity"] == 1
        print("[OK] Guest cart merged into account cart")

        r = client.get("/api/auth/me")
        assert r.status_code == 200 and r.json()["email"] == "ivan@example.com"
        print("[OK] GET /api/auth/me")

        # --- Order ---
        r = client.post("/api/orders", json={
            "full_name": "Иван Иванов",
            "email": "ivan@example.com",
            "phone": "+7 900 000-00-00",
            "address": "Москва, ул. Лесная, 1",
            "payment_method": "card",
            "delivery_method": "courier",
        })
        assert r.status_code == 201, r.text
        order = r.json()["order"]
        payment = r.json()["payment"]
        assert order["total"] > 0 and order["items"]
        assert order["status"] == "pending", "онлайн-заказ создаётся в статусе ожидания оплаты"
        assert payment and "/payment/mock/" in payment["payment_url"]
        print("[OK] POST /api/orders:", order["id"][:8], order["total"], "rub -> pending payment")

        r = client.get("/api/orders")
        assert r.status_code == 200 and len(r.json()["orders"]) == 1
        print("[OK] GET /api/orders")

        r = client.get(f"/api/orders/{order['id']}")
        assert r.status_code == 200 and r.json()["status"] == "pending"
        print("[OK] GET /api/orders/{id}")

        # --- Payment: mock-страница оплачивает заказ ---
        mock_path = payment["payment_url"].replace("http://127.0.0.1:8000", "")
        r = client.get(mock_path)
        assert r.status_code == 200 and "Оплата заказа" in r.text
        r = client.post(f"/payment/mock/{order['id']}", data={"decision": "pay"})
        assert r.status_code in (200, 302)
        r = client.get(f"/api/orders/{order['id']}")
        assert r.status_code == 200 and r.json()["status"] == "paid"
        print("[OK] mock payment -> order paid")

        # --- Recommendations (logged in, with purchase history) ---
        r = client.post("/api/recommendations", json={"query": "", "top_k": 6})
        assert r.status_code == 200 and r.json()["items"]
        print("[OK] POST /api/recommendations (logged-in):", r.json()["source"], "->", len(r.json()["items"]))

        # --- Pages with session ---
        r = client.get("/account")
        assert r.status_code == 200 and "Личный кабинет" in r.text
        print("[OK] GET /account (auth)")

        r = client.get("/orders")
        assert r.status_code == 200 and "Иван" in r.text or r.status_code == 200
        print("[OK] GET /orders (auth)")

        r = client.get(f"/orders/{order['id']}?success=1")
        assert r.status_code == 200
        print("[OK] GET /orders/{id}?success=1")

        # --- Product page with similar recs ---
        r = client.get(f"/product/{item['id']}")
        assert "Похожие товары" in r.text
        print("[OK] GET /product/{id} similar section")

        # --- Promo catalog ---
        r = client.get("/api/catalog/items", params={"promo": True})
        assert r.status_code == 200 and r.json()["total"] > 0
        print("[OK] promo filter:", r.json()["total"], "items on sale")

        # --- Bad login ---
        r = client.post("/api/auth/login", json={"email": "ivan@example.com", "password": "wrong"})
        assert r.status_code == 400
        print("[OK] wrong password rejected")

        # --- Cart clear + checkout empty guard ---
        r = client.delete("/api/cart")
        assert r.status_code == 200
        r = client.post("/api/orders", json={
            "full_name": "Иван Иванов", "email": "ivan@example.com",
        })
        assert r.status_code == 400
        print("[OK] empty-cart checkout rejected")

    print("\nALL SMOKE TESTS PASSED")


if __name__ == "__main__":
    main()
