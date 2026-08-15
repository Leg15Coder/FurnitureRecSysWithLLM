from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from .. import config, db, security
from ..catalog import facets, get_item, parse_optional_int, search_items
from ..recommendations import StoreRecommendations
from ..schemas import (CartAddIn, CartUpdateIn, LoginIn, OrderIn, PromoIn, RecommendIn, RegisterIn)
from ..services import cart as cart_service
from ..services import orders as orders_service
from ..services import promo as promo_service

router = APIRouter(prefix="/api", tags=["Shop API"])


def get_recs(request: Request) -> StoreRecommendations:
    return request.app.state.recs


def public_item(item) -> dict:
    data = {k: v for k, v in item.items() if k != "search_text"}
    return data


# ------------------------- Auth -------------------------

@router.post("/auth/register", status_code=201)
def register(payload: RegisterIn, response: Response):
    existing = db.query("SELECT * FROM users WHERE email = ?", (payload.email.lower(),), one=True)
    if existing:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")

    password_hash = security.hash_password(payload.password)
    cur = db.execute(
        "INSERT INTO users (email, password_hash, name, is_confirmed, provider) VALUES (?, ?, ?, 0, 'email')",
        (payload.email.lower(), password_hash, payload.name.strip()),
    )
    user_id = cur.lastrowid

    token = security.create_confirmation_token(user_id, "confirm")
    from ..mail import send_confirmation_email
    link = send_confirmation_email(payload.email, payload.name, token)

    return {
        "id": user_id,
        "message": "Регистрация успешна. Подтвердите адрес электронной почты.",
        "dev_confirmation_link": link if config.DEV_SHOW_CONFIRMATION_LINK else None,
    }


@router.post("/auth/login")
def login(payload: LoginIn, request: Request, response: Response):
    user = db.query("SELECT * FROM users WHERE email = ?", (payload.email.lower(),), one=True)
    if not user or not security.verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Неверный email или пароль")
    if not user["is_confirmed"]:
        raise HTTPException(status_code=403, detail="Подтвердите адрес электронной почты перед входом")

    security.set_session_cookie(response, user["id"])

    # Перенос гостевой корзины в профиль
    guest_items = security.get_guest_cart(request)
    if guest_items:
        cart_service.merge_guest_cart(user["id"], guest_items)
        security.set_guest_cart_cookie(response, [])

    return {"id": user["id"], "email": user["email"], "name": user["name"]}


@router.post("/auth/logout")
def logout(response: Response):
    security.clear_session_cookie(response)
    return {"message": "Вы вышли из аккаунта"}


@router.get("/auth/me")
def me(request: Request):
    user = security.get_user_from_request(request)
    if not user:
        raise HTTPException(status_code=401, detail="Не авторизован")
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "is_confirmed": bool(user["is_confirmed"]),
        "created_at": user["created_at"],
    }


# ------------------------- Catalog -------------------------

@router.get("/catalog/items")
def list_items(
    category: Annotated[Optional[List[str]], Query()] = None,
    style: Annotated[Optional[List[str]], Query()] = None,
    color: Annotated[Optional[List[str]], Query()] = None,
    q: Optional[str] = None,
    price_min: Optional[str] = None,
    price_max: Optional[str] = None,
    in_stock: bool = False,
    promo: bool = False,
    sort: str = "popular",
    page: int = 1,
    per_page: int = 12,
):
    items, total, page, pages = search_items(
        category=category, style=style, color=color, q=q,
        price_min=parse_optional_int(price_min), price_max=parse_optional_int(price_max),
        in_stock=in_stock, promo=promo, sort=sort, page=page, per_page=min(per_page, 60),
    )
    return {
        "items": [public_item(i) for i in items],
        "total": total,
        "page": page,
        "pages": pages,
        "per_page": per_page,
    }


@router.get("/catalog/filters")
def get_filters():
    return facets()


@router.get("/catalog/suggest")
def suggest(q: Optional[str] = None, limit: int = 8):
    query = (q or "").strip()
    if not query:
        return {"items": []}
    items, total, _, _ = search_items(q=query, per_page=1000)
    ql = query.lower()
    name_matches = [i for i in items if ql in i["name"].lower()]
    rest = [i for i in items if ql not in i["name"].lower()]
    ordered = (
        sorted(name_matches, key=lambda i: i["sales"], reverse=True)
        + sorted(rest, key=lambda i: i["sales"], reverse=True)
    )
    slim = [
        {k: i[k] for k in ("id", "name", "category", "style", "image", "price", "old_price", "in_stock", "badge")}
        for i in ordered[: limit]
    ]
    return {"items": slim, "total": total}


@router.get("/catalog/items/{item_id}")
def get_item_detail(item_id: str):
    item = get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return public_item(item)


# ------------------------- Cart -------------------------

def _current_user_or_guest(request: Request):
    user = security.get_user_from_request(request)
    guest = security.get_guest_cart(request) if not user else None
    return user, guest


@router.get("/cart")
def get_cart(request: Request):
    user, guest = _current_user_or_guest(request)
    return cart_service.detail(user["id"] if user else None, guest)


@router.post("/cart/items", status_code=201)
def add_to_cart(payload: CartAddIn, request: Request, response: Response):
    user, guest = _current_user_or_guest(request)
    if not get_item(payload.item_id):
        raise HTTPException(status_code=404, detail="Товар не найден")

    if user:
        cart_service.add_item(user["id"], payload.item_id, payload.quantity)
        return cart_service.detail(user["id"])

    items = list(guest or [])
    for it in items:
        if it.get("id") == payload.item_id:
            it["qty"] = it.get("qty", 1) + payload.quantity
            break
    else:
        items.append({"id": payload.item_id, "qty": payload.quantity})
    security.set_guest_cart_cookie(response, items)
    return cart_service.detail(None, items)


@router.patch("/cart/items/{item_id}")
def update_cart_item(item_id: str, payload: CartUpdateIn, request: Request, response: Response):
    user, guest = _current_user_or_guest(request)
    if user:
        cart_service.set_quantity(user["id"], item_id, payload.quantity)
        return cart_service.detail(user["id"])

    items = list(guest or [])
    if payload.quantity <= 0:
        items = [i for i in items if i.get("id") != item_id]
    else:
        for it in items:
            if it.get("id") == item_id:
                it["qty"] = payload.quantity
                break
        else:
            items.append({"id": item_id, "qty": payload.quantity})
    security.set_guest_cart_cookie(response, items)
    return cart_service.detail(None, items)


@router.delete("/cart/items/{item_id}")
def delete_cart_item(item_id: str, request: Request, response: Response):
    user, guest = _current_user_or_guest(request)
    if user:
        cart_service.remove_item(user["id"], item_id)
        return {"message": "Товар удалён из корзины"}

    items = [i for i in (guest or []) if i.get("id") != item_id]
    security.set_guest_cart_cookie(response, items)
    return {"message": "Товар удалён из корзины"}


@router.delete("/cart")
def clear_cart(request: Request, response: Response):
    user, _ = _current_user_or_guest(request)
    if user:
        cart_service.clear(user["id"])
    else:
        security.set_guest_cart_cookie(response, [])
    return {"message": "Корзина очищена"}


# ------------------------- Orders -------------------------

@router.post("/orders", status_code=201)
def create_order(payload: OrderIn, user: Annotated[dict, Depends(security.current_confirmed_user)]):
    from ..services import payments as payments_service

    try:
        order = orders_service.create_order(user["id"], payload.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if payload.payment_method == "cash":
        payments_service.mark_paid(order["id"])
        order = orders_service.get_order(user["id"], order["id"])
        return {"order": order, "payment": None, "message": "Заказ оформлен. Оплата при получении."}

    return_url = f"{config.SITE_URL}/orders/{order['id']}?success=1"
    payment = payments_service.create_payment(order["id"], order["total"], payload.payment_method, return_url)
    return {
        "order": order,
        "payment": {"payment_url": payment["payment_url"], "provider": payment["provider"]},
        "message": "Заказ создан. Перейдите к оплате.",
    }


@router.post("/payments/webhook")
async def payments_webhook(request: Request):
    from ..services import payments as payments_service

    if payments_service.get_provider() != payments_service.PROVIDER_YOOKASSA:
        return {"message": "ignored"}

    try:
        data = await request.json()
    except Exception:
        return {"message": "ignored"}
    event = data.get("event", "") if isinstance(data, dict) else ""
    obj = data.get("object", {}) if isinstance(data, dict) else {}
    payment_id = obj.get("id", "")
    if not payment_id:
        return {"message": "ignored"}

    payment = db.query(
        "SELECT * FROM payments WHERE payment_id = ?", (payment_id,), one=True
    )
    if not payment:
        return {"message": "ignored"}
    order_id = payment["order_id"]
    if event == "payment.succeeded":
        payments_service.mark_paid(order_id)
    elif event == "payment.canceled":
        payments_service.mark_cancelled(order_id)
    return {"message": "ok"}


@router.get("/orders")
def list_orders(user: Annotated[dict, Depends(security.current_user)]):
    return {"orders": orders_service.get_orders(user["id"])}


@router.get("/orders/{order_id}")
def order_detail(order_id: str, user: Annotated[dict, Depends(security.current_user)]):
    order = orders_service.get_order(user["id"], order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order


# ------------------------- Recommendations -------------------------

@router.post("/recommendations")
def get_recommendations(payload: RecommendIn, request: Request):
    user = security.get_user_from_request(request)
    recs = get_recs(request)
    result = recs.get_for_user(user["id"] if user else None, query=payload.query, top_k=payload.top_k)
    return {
        "items": [public_item(i) for i in result["products"]],
        "text": result["text"],
        "source": result["source"],
    }


@router.get("/recommendations/popular")
def get_popular(request: Request, limit: int = 8):
    recs = get_recs(request)
    return {"items": [public_item(i) for i in recs.get_popular(limit)]}


@router.get("/recommendations/similar/{item_id}")
def get_similar(item_id: str, request: Request, limit: int = 6):
    item = get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    recs = get_recs(request)
    result = recs.get_similar(item, top_k=limit)
    return {"items": [public_item(i) for i in result["products"]], "text": result["text"]}


# ------------------------- Promos / Ads -------------------------

@router.get("/promos")
def list_promos(active_only: bool = True):
    promos = promo_service.get_active_promos() if active_only else promo_service.get_all_promos()
    return {"promos": promos}


@router.post("/promos", status_code=201)
def create_promo(payload: PromoIn, request: Request):
    _check_admin(request)
    return promo_service.create_promo(payload.model_dump())


@router.patch("/promos/{promo_id}")
def update_promo(promo_id: int, payload: PromoIn, request: Request):
    _check_admin(request)
    promo = promo_service.update_promo(promo_id, payload.model_dump())
    if not promo:
        raise HTTPException(status_code=404, detail="Промо не найдено")
    return promo


@router.delete("/promos/{promo_id}")
def delete_promo(promo_id: int, request: Request):
    _check_admin(request)
    if not promo_service.delete_promo(promo_id):
        raise HTTPException(status_code=404, detail="Промо не найдено")
    return {"message": "Промо удалено"}


def _check_admin(request: Request):
    token = request.headers.get("X-Admin-Token", "")
    if not config.ADMIN_TOKEN or token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
