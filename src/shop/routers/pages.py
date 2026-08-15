from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from .. import config, db, security
from ..catalog import facets, get_item, parse_optional_int, search_items
from ..recommendations import StoreRecommendations
from ..services import cart as cart_service
from ..services import orders as orders_service
from ..services import promo as promo_service

router = APIRouter(tags=["Pages"])
templates = Jinja2Templates(directory=str(config.SHOP_DIR / "templates"))


def get_recs(request: Request) -> StoreRecommendations:
    return request.app.state.recs


def _base_context(request: Request, active: str = "") -> dict:
    user = security.get_user_from_request(request)
    cart = cart_service.detail(user["id"] if user else None,
                               security.get_guest_cart(request) if not user else None)
    return {
        "request": request,
        "user": user,
        "cart": cart,
        "active": active,
        "nav_categories": [c for c in facets()["categories"]][:10],
        "flash": security.pop_flashes(request),
        "site": {
            "email": config.CONTACT_EMAIL,
            "phone": config.CONTACT_PHONE,
            "address": config.CONTACT_ADDRESS,
            "hours": config.CONTACT_HOURS,
            "telegram": config.CONTACT_TELEGRAM,
            "vk": config.CONTACT_VK,
        },
    }


def render(request: Request, template: str, response: Response, active: str = "", **ctx):
    context = _base_context(request, active)
    context.update(ctx)
    response.delete_cookie(config.FLASH_COOKIE)
    return templates.TemplateResponse(request, template, context)


def _guest_cart_items(request: Request):
    return security.get_guest_cart(request)


# ------------------------- Home -------------------------

@router.get("/")
def home(request: Request):
    recs = get_recs(request)
    user = security.get_user_from_request(request)
    recommendation = recs.get_for_user(user["id"] if user else None, top_k=8) if user else None
    popular = recs.get_popular(8)
    promo_items = recs.get_promo_items(8)
    promos = promo_service.get_active_promos()

    return render(
        request, "home.html", Response(), active="home",
        recommendations=recommendation,
        popular=popular,
        promo_items=promo_items,
        promos=promos,
        cat_facets=facets(),
    )


# ------------------------- Catalog -------------------------

@router.get("/catalog")
def catalog(
    request: Request,
    category: Annotated[Optional[list[str]], Query()] = None,
    style: Annotated[Optional[list[str]], Query()] = None,
    color: Annotated[Optional[list[str]], Query()] = None,
    q: Optional[str] = None,
    price_min: Optional[str] = None,
    price_max: Optional[str] = None,
    in_stock: bool = False,
    promo: bool = False,
    sort: str = "popular",
    page: int = 1,
):
    price_min = parse_optional_int(price_min)
    price_max = parse_optional_int(price_max)
    items, total, page, pages = search_items(
        category=category, style=style, color=color, q=q,
        price_min=price_min, price_max=price_max,
        in_stock=in_stock, promo=promo, sort=sort, page=page, per_page=12,
    )
    selected = {
        "category": category or [],
        "style": style or [],
        "color": color or [],
        "q": q or "",
        "price_min": price_min,
        "price_max": price_max,
        "in_stock": in_stock,
        "promo": promo,
        "sort": sort,
        "page": page,
    }
    return render(
        request, "catalog.html", Response(), active="catalog",
        items=items, total=total, page=page, pages=pages,
        facets=facets(), selected=selected, sort=sort,
    )


# ------------------------- Promo -------------------------

@router.get("/promo")
def promo(request: Request, page: int = 1):
    items, total, page, pages = search_items(
        promo=True, sort="discount", page=page, per_page=12,
    )
    promos = promo_service.get_active_promos()
    return render(
        request, "promo.html", Response(), active="promo",
        items=items, total=total, page=page, pages=pages,
        promos=promos, cat_facets=facets(),
    )


# ------------------------- Product -------------------------

@router.get("/product/{item_id}")
def product(item_id: str, request: Request):
    item = get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    recs = get_recs(request)
    similar = recs.get_similar(item, top_k=6)

    # Синтетические отзывы
    import hashlib
    h = int(hashlib.md5(item["id"].encode()).hexdigest()[:8], 16)
    reviewer_seed = h % 1000
    ratings = item["rating"]
    reviews = [
        {
            "name": f"Покупатель {reviewer_seed + i * 13 % 900}",
            "stars": min(5, max(1, round(ratings + ((i * 37) % 3) / 2))),
            "text": "Товар полностью оправдал ожидания: отличное качество, быстрая доставка, упаковка целая.",
        }
        for i in range(3)
    ]

    return render(
        request, "product.html", Response(), active="",
        item=item, similar=similar, reviews=reviews,
    )


# ------------------------- Cart / Checkout -------------------------

@router.get("/cart")
def cart(request: Request):
    user = security.get_user_from_request(request)
    data = cart_service.detail(user["id"] if user else None,
                               security.get_guest_cart(request) if not user else None)
    return render(request, "cart.html", Response(), active="cart", cart_data=data)


@router.get("/checkout")
def checkout(request: Request):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/checkout", status_code=302)
    if not user["is_confirmed"]:
        return RedirectResponse("/auth/confirm/send?email=" + user["email"], status_code=302)
    data = cart_service.detail(user["id"])
    if not data["lines"]:
        return RedirectResponse("/cart", status_code=302)
    return render(request, "checkout.html", Response(), active="cart", cart_data=data)


@router.post("/checkout")
def checkout_post(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    address: str = Form(""),
    comment: str = Form(""),
    payment_method: str = Form("card"),
    delivery_method: str = Form("courier"),
):
    user = security.get_user_from_request(request)
    if not user or not user["is_confirmed"]:
        return RedirectResponse("/login?next=/checkout", status_code=302)

    payload = {
        "full_name": full_name, "email": email, "phone": phone,
        "address": address, "comment": comment,
        "payment_method": payment_method, "delivery_method": delivery_method,
    }
    try:
        order = orders_service.create_order(user["id"], payload)
    except ValueError:
        return RedirectResponse("/cart", status_code=302)

    from ..services import payments as payments_service

    if payment_method == "cash":
        resp = RedirectResponse(f"/orders/{order['id']}?success=1", status_code=302)
        security.set_flashes(resp, ["Заказ оформлен. Оплата при получении."])
        return resp

    return_url = f"{config.SITE_URL}/orders/{order['id']}?success=1"
    payment = payments_service.create_payment(order["id"], order["total"], payment_method, return_url)
    resp = RedirectResponse(payment["payment_url"], status_code=302)
    security.set_flashes(resp, ["Заказ создан. Перейдите к оплате."])
    return resp


# ------------------------- Оплата (демо-страница) -------------------------

@router.get("/payment/mock/{order_id}")
def payment_mock_page(order_id: str, request: Request, method: str = "card"):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/orders", status_code=302)
    order = orders_service.get_order(user["id"], order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order["status"] != "pending":
        return RedirectResponse(f"/orders/{order_id}", status_code=302)
    return render(
        request, "payment_mock.html", Response(), active="orders",
        order=order, method=method,
    )


@router.post("/payment/mock/{order_id}")
def payment_mock_post(order_id: str, request: Request, decision: str = Form("pay")):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/orders", status_code=302)
    order = orders_service.get_order(user["id"], order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    from ..services import payments as payments_service

    if decision == "cancel":
        payments_service.mark_cancelled(order_id)
        resp = RedirectResponse(f"/orders/{order_id}", status_code=302)
        security.set_flashes(resp, ["Оплата отменена."])
        return resp

    payments_service.mark_paid(order_id)
    resp = RedirectResponse(f"/orders/{order_id}?success=1", status_code=302)
    security.set_flashes(resp, ["Оплата успешно выполнена."])
    return resp


# ------------------------- Orders -------------------------

@router.get("/orders")
def orders(request: Request):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/orders", status_code=302)
    return render(request, "orders.html", Response(), active="orders",
                  orders=orders_service.get_orders(user["id"]))


@router.get("/orders/{order_id}")
def order_detail(order_id: str, request: Request, success: int = 0):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/orders", status_code=302)
    order = orders_service.get_order(user["id"], order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return render(request, "order_detail.html", Response(), active="orders",
                  order=order, success=bool(success))


# ------------------------- Account -------------------------

@router.get("/account")
def account(request: Request):
    user = security.get_user_from_request(request)
    if not user:
        return RedirectResponse("/login?next=/account", status_code=302)
    recs = get_recs(request)
    recommendation = recs.get_for_user(user["id"], top_k=8)
    return render(
        request, "account.html", Response(), active="account",
        history=orders_service.purchase_history(user["id"]),
        orders=orders_service.get_orders(user["id"]),
        recommendations=recommendation,
    )


# ------------------------- Contacts -------------------------

@router.get("/contacts")
def contacts(request: Request):
    return render(request, "contacts.html", Response(), active="contacts")


@router.post("/contacts")
def contacts_post(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    message: str = Form(...),
):
    from ..mail import send_email

    subject = f"Сообщение с сайта от {name}"
    text = f"Имя: {name}\nEmail: {email}\n\n{message}"
    send_email(config.CONTACT_EMAIL, subject, text)

    resp = RedirectResponse("/contacts?sent=1", status_code=302)
    security.set_flashes(resp, ["Сообщение отправлено. Мы ответим в течение рабочего дня."])
    return resp


# ------------------------- Auth pages -------------------------

@router.get("/login")
def login_page(request: Request, next: str = "/"):
    return render(request, "login.html", Response(), active="", next=next)


@router.post("/login")
def login_post(request: Request, email: str = Form(...), password: str = Form(...), next: str = Form("/")):
    user = db.query("SELECT * FROM users WHERE email = ?", (email.lower().strip(),), one=True)
    if not user or not security.verify_password(password, user["password_hash"]):
        resp = RedirectResponse("/login?error=1", status_code=302)
        security.set_flashes(resp, ["Неверный email или пароль."])
        return resp
    if not user["is_confirmed"]:
        resp = RedirectResponse(f"/auth/confirm/send?email={email}", status_code=302)
        security.set_flashes(resp, ["Сначала подтвердите адрес электронной почты."])
        return resp

    resp = RedirectResponse(next or "/", status_code=302)
    security.set_session_cookie(resp, user["id"])
    guest_items = security.get_guest_cart(request)
    if guest_items:
        cart_service.merge_guest_cart(user["id"], guest_items)
        security.set_guest_cart_cookie(resp, [])
    return resp


@router.post("/logout")
def logout_post(response: Response):
    resp = RedirectResponse("/", status_code=302)
    security.clear_session_cookie(resp)
    return resp


@router.get("/register")
def register_page(request: Request):
    return render(request, "register.html", Response(), active="")


@router.post("/register")
def register_post(request: Request, name: str = Form(...), email: str = Form(...), password: str = Form(...)):
    email = email.lower().strip()
    if len(password) < 6:
        resp = RedirectResponse("/register?error=1", status_code=302)
        security.set_flashes(resp, ["Пароль должен содержать минимум 6 символов."])
        return resp
    existing = db.query("SELECT * FROM users WHERE email = ?", (email,), one=True)
    if existing:
        resp = RedirectResponse("/register?error=1", status_code=302)
        security.set_flashes(resp, ["Пользователь с таким email уже существует."])
        return resp

    password_hash = security.hash_password(password)
    cur = db.execute(
        "INSERT INTO users (email, password_hash, name, is_confirmed, provider) VALUES (?, ?, ?, 0, 'email')",
        (email, password_hash, name.strip()),
    )
    user_id = cur.lastrowid
    token = security.create_confirmation_token(user_id, "confirm")

    from ..mail import send_confirmation_email
    link = send_confirmation_email(email, name, token)

    resp = RedirectResponse("/auth/confirm/send?email=" + email, status_code=302)
    if config.DEV_SHOW_CONFIRMATION_LINK:
        resp.headers["X-Dev-Confirmation-Link"] = link
        security.set_flashes(resp, [
            f"Мы отправили письмо на {email}. В демо-режиме ссылка: {link}"
        ])
    else:
        security.set_flashes(resp, [f"Мы отправили письмо-подтверждение на {email}."])
    return resp


@router.get("/auth/confirm")
def confirm_email(request: Request, token: str):
    payload = security.decode_token(token, "confirm")
    if not payload:
        return render(request, "confirm_error.html", Response(), message="Ссылка недействительна или истекла.")
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        return render(request, "confirm_error.html", Response(), message="Ссылка недействительна.")
    user = db.query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if not user:
        return render(request, "confirm_error.html", Response(), message="Пользователь не найден.")
    db.execute("UPDATE users SET is_confirmed = 1 WHERE id = ?", (user_id,))
    return render(request, "confirm_success.html", Response(), active="", email=user["email"])


@router.get("/auth/confirm/send")
def confirm_send_page(request: Request, email: str = ""):
    return render(request, "confirm_send.html", Response(), active="", email=email)
