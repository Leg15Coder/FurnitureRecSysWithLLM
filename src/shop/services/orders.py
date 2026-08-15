import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..catalog import get_item
from . import cart as cart_service

ORDER_STATUSES = {"pending", "paid", "delivered", "cancelled"}


def _enrich_item_lines(order_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    lines = []
    for row in order_items:
        item = get_item(row["item_id"]) or {}
        lines.append({
            "item_id": row["item_id"],
            "name": row["name"],
            "price": row["price"],
            "quantity": row["quantity"],
            "line_total": row["price"] * row["quantity"],
            "image": item.get("image", ""),
        })
    return lines


def create_order(user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    cart = cart_service.detail(user_id)
    if not cart["lines"]:
        raise ValueError("Корзина пуста")

    order_id = str(uuid.uuid4())
    total = cart["total"]

    db.execute(
        """INSERT INTO orders (id, user_id, status, total, full_name, email, phone,
                              address, comment, payment_method, delivery_method, created_at)
           VALUES (?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
        (
            order_id, user_id, total,
            payload.get("full_name", ""), payload.get("email", ""),
            payload.get("phone", ""), payload.get("address", ""),
            payload.get("comment", ""), payload.get("payment_method", "card"),
            payload.get("delivery_method", "courier"),
        ),
    )

    db.execute_many(
        """INSERT INTO order_items (order_id, item_id, name, price, quantity)
           VALUES (?, ?, ?, ?, ?)""",
        [(order_id, l["item"]["id"], l["item"]["name"], l["item"]["price"], l["quantity"])
         for l in cart["lines"]],
    )

    cart_service.clear(user_id)
    return get_order(user_id, order_id)


def get_orders(user_id: int) -> List[Dict[str, Any]]:
    rows = db.query(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC, id DESC", (user_id,)
    )
    orders = []
    for r in rows:
        o = dict(r)
        items = db.query("SELECT * FROM order_items WHERE order_id = ?", (o["id"],))
        o["items"] = _enrich_item_lines([dict(i) for i in items])
        o["items_count"] = sum(i["quantity"] for i in o["items"])
        o["payment"] = _attach_payment(o["id"])
        orders.append(o)
    return orders


def get_order(user_id: int, order_id: str) -> Optional[Dict[str, Any]]:
    row = db.query(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user_id), one=True
    )
    if not row:
        return None
    o = dict(row)
    items = db.query("SELECT * FROM order_items WHERE order_id = ?", (o["id"],))
    o["items"] = _enrich_item_lines([dict(i) for i in items])
    o["items_count"] = sum(i["quantity"] for i in o["items"])
    o["payment"] = _attach_payment(o["id"])
    return o


def _attach_payment(order_id: str) -> Optional[Dict[str, Any]]:
    from .payments import get_payment

    return get_payment(order_id)


def purchase_history(user_id: int) -> List[Dict[str, str]]:
    rows = db.query(
        """SELECT DISTINCT oi.item_id
           FROM order_items oi JOIN orders o ON o.id = oi.order_id
           WHERE o.user_id = ? AND o.status != 'cancelled'""",
        (user_id,),
    )
    history = []
    for r in rows:
        item = get_item(r["item_id"])
        if not item:
            continue
        history.append({
            "id": item["id"],
            "category": item["category"],
            "style": item["style"],
            "color": item["color"],
        })
    return history
