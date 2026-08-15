import threading
from typing import Optional

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from .. import config, db, imagegen, security
from ..catalog import facets, get_item, parse_optional_int, refresh_item, search_items
from ..routers.pages import templates

router = APIRouter(prefix="/admin", tags=["Admin"])

ADMIN_COOKIE_NAME = config.ADMIN_COOKIE
GEN_STATUS: dict = {}


def _admin_base(request: Request, active: str = "") -> dict:
    return {
        "request": request,
        "admin": True,
        "active": active,
        "flash": security.pop_flashes(request),
        "gen_busy": imagegen.generation_busy(),
    }


def _require_admin(request: Request):
    if not security.is_admin_session(request):
        return RedirectResponse("/admin/login", status_code=302)
    return None


# ------------------------- Аутентификация -------------------------

@router.get("/login")
def login_page(request: Request):
    if security.is_admin_session(request):
        return RedirectResponse("/admin", status_code=302)
    return templates.TemplateResponse(
        request, "admin/login.html",
        _admin_base(request, "login") | {"token_configured": bool(config.ADMIN_TOKEN)},
    )


@router.post("/login")
def login_post(request: Request, token: str = Form(...)):
    if not security.verify_admin_token(token):
        resp = RedirectResponse("/admin/login?error=1", status_code=302)
        security.set_flashes(resp, ["Неверный токен администратора."])
        return resp
    resp = RedirectResponse("/admin", status_code=302)
    security.set_admin_cookie(resp, active=True)
    return resp


@router.post("/logout")
def logout_post():
    resp = RedirectResponse("/admin/login", status_code=302)
    security.set_admin_cookie(resp, active=False)
    return resp


# ------------------------- Дашборд -------------------------

@router.get("")
def dashboard(request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    stats = db.admin_stats()
    stats["products"] = _product_count()
    recent_users = db.all_users()[-5:]
    recent_orders = db.query(
        "SELECT * FROM orders ORDER BY created_at DESC LIMIT 5"
    )
    return templates.TemplateResponse(
        request, "admin/dashboard.html",
        _admin_base(request, "dashboard")
        | {"stats": stats, "recent_users": recent_users, "recent_orders": recent_orders,
           "gen_status": {k: v for k, v in list(GEN_STATUS.items())[-8:]}},
    )


def _product_count() -> int:
    from ..catalog import load_catalog
    return len(load_catalog())


# ------------------------- Пользователи -------------------------

@router.get("/users")
def users_page(request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    users = db.all_users()
    return templates.TemplateResponse(
        request, "admin/users.html",
        _admin_base(request, "users") | {"users": users},
    )


@router.post("/users/{user_id}/ban")
def ban_user(user_id: int, request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    db.set_user_banned(user_id, True)
    resp = RedirectResponse("/admin/users", status_code=302)
    security.set_flashes(resp, ["Пользователь заблокирован."])
    return resp


@router.post("/users/{user_id}/unban")
def unban_user(user_id: int, request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    db.set_user_banned(user_id, False)
    resp = RedirectResponse("/admin/users", status_code=302)
    security.set_flashes(resp, ["Пользователь разблокирован."])
    return resp


# ------------------------- Товары -------------------------

@router.get("/products")
def products_page(
    request: Request,
    q: Optional[str] = None,
    category: Optional[str] = None,
    page: int = 1,
):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    items, total, page, pages = search_items(
        q=q, category=[category] if category else None, page=page, per_page=20,
    )
    return templates.TemplateResponse(
        request, "admin/products.html",
        _admin_base(request, "products")
        | {"items": items, "total": total, "page": page, "pages": pages,
           "q": q or "", "category": category or "", "facets": facets()},
    )


@router.get("/products/{product_id}")
def product_edit_page(product_id: str, request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    item = get_item(product_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    override = db.query(
        "SELECT * FROM product_overrides WHERE product_id = ?", (product_id,), one=True
    )
    return templates.TemplateResponse(
        request, "admin/product_edit.html",
        _admin_base(request, "products")
        | {"item": item, "override": dict(override) if override else None,
           "gen_status": GEN_STATUS.get(product_id, "")},
    )


@router.post("/products/{product_id}")
def product_edit_post(
    product_id: str,
    request: Request,
    price: Optional[str] = Form(None),
    old_price: str = Form(""),
    in_stock: str = Form(""),
    stock_qty: str = Form(""),
    badge: str = Form(""),
    is_promo: str = Form(""),
    action: str = Form("save"),
):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    item = get_item(product_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")

    resp = RedirectResponse(f"/admin/products/{product_id}", status_code=302)
    if action == "clear":
        db.clear_product_override(product_id)
        refresh_item(product_id)
        security.set_flashes(resp, ["Настройки товара сброшены к значениям каталога."])
        return resp

    price_val = parse_optional_int(price)
    if price_val is None or price_val <= 0:
        security.set_flashes(resp, ["Цена должна быть целым числом больше 0."])
        return resp

    fields = {
        "price": price_val,
        "old_price": parse_optional_int(old_price),
        "in_stock": 1 if in_stock else 0,
        "stock_qty": parse_optional_int(stock_qty),
        "badge": badge or None,
        "is_promo": 1 if is_promo else 0,
    }
    db.set_product_override(product_id, fields)
    refresh_item(product_id)
    security.set_flashes(resp, ["Товар сохранён."])
    return resp


@router.post("/products/{product_id}/generate-image")
def generate_image(product_id: str, request: Request):
    redirect = _require_admin(request)
    if redirect:
        return redirect
    item = get_item(product_id)
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")
    resp = RedirectResponse(f"/admin/products/{product_id}", status_code=302)
    if imagegen.generation_busy():
        security.set_flashes(resp, ["Генерация уже идёт (запущена из другого места). Попробуйте позже."])
        return resp
    if not imagegen.acquire_lock():
        security.set_flashes(resp, ["Не удалось занять слот генерации."])
        return resp

    GEN_STATUS[product_id] = "Запуск генерации..."
    thread = threading.Thread(target=_run_generation, args=(product_id,), daemon=True)
    thread.start()
    security.set_flashes(resp, ["Генерация изображения запущена. Обновите страницу через ~1 минуту."])
    return resp


def _run_generation(product_id: str):
    item = get_item(product_id)
    if not item:
        GEN_STATUS[product_id] = "error: товар не найден"
        imagegen.release_lock()
        return
    try:
        imagegen.generate_items(
            [item],
            on_progress=lambda n, t, it: GEN_STATUS.update(
                {product_id: f"Генерация {n}/{t}..."}
            ),
        )
        refresh_item(product_id)
        GEN_STATUS[product_id] = "Готово"
    except Exception as e:
        GEN_STATUS[product_id] = f"error: {e}"
    finally:
        imagegen.release_lock()


@router.get("/products/{product_id}/generate-status")
def generate_status(product_id: str, request: Request):
    if not security.is_admin_session(request):
        return JSONResponse(status_code=403, content={"detail": "Нет доступа"})
    return JSONResponse({"status": GEN_STATUS.get(product_id, ""), "busy": imagegen.generation_busy()})
