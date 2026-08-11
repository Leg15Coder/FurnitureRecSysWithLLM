from typing import Any, Dict, List, Optional

from .. import config, db
from ..catalog import get_item


def merge_guest_cart(user_id: int, guest_items: List[Dict[str, Any]]):
    for gi in guest_items:
        item_id = gi.get("id")
        qty = max(1, int(gi.get("qty", 1)))
        if not get_item(item_id):
            continue
        db.execute(
            """INSERT INTO cart_items (user_id, item_id, quantity, added_at)
               VALUES (?, ?, ?, datetime('now'))
               ON CONFLICT(user_id, item_id) DO UPDATE SET quantity = quantity + excluded.quantity""",
            (user_id, item_id, qty),
        )


def add_item(user_id: int, item_id: str, qty: int = 1):
    if not get_item(item_id):
        return None
    qty = max(1, qty)
    db.execute(
        """INSERT INTO cart_items (user_id, item_id, quantity, added_at)
           VALUES (?, ?, ?, datetime('now'))
           ON CONFLICT(user_id, item_id) DO UPDATE SET quantity = quantity + excluded.quantity""",
        (user_id, item_id, qty),
    )
    return item_id


def set_quantity(user_id: int, item_id: str, qty: int):
    if qty <= 0:
        remove_item(user_id, item_id)
        return
    db.execute(
        """UPDATE cart_items SET quantity = ? WHERE user_id = ? AND item_id = ?""",
        (qty, user_id, item_id),
    )


def remove_item(user_id: int, item_id: str):
    db.execute("DELETE FROM cart_items WHERE user_id = ? AND item_id = ?", (user_id, item_id))


def clear(user_id: int):
    db.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))


def rows(user_id: int) -> List[Dict[str, Any]]:
    return [dict(r) for r in db.query(
        "SELECT * FROM cart_items WHERE user_id = ? ORDER BY added_at", (user_id,)
    )]


def detail(user_id: int, guest_items: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    lines = []
    total = 0
    total_old = 0

    if user_id:
        entries = rows(user_id)
    else:
        entries = [{"item_id": gi.get("id"), "quantity": max(1, int(gi.get("qty", 1)))} for gi in (guest_items or [])]

    for e in entries:
        item = get_item(e["item_id"])
        if not item:
            continue
        qty = int(e["quantity"])
        line_total = item["price"] * qty
        line_old = (item["old_price"] or item["price"]) * qty
        total += line_total
        total_old += line_old
        lines.append({
            "item": item,
            "quantity": qty,
            "line_total": line_total,
            "line_old_total": line_old,
        })

    return {
        "lines": lines,
        "count": sum(1 for _ in lines),
        "total_quantity": sum(l["quantity"] for l in lines),
        "total": total,
        "total_old": total_old,
        "discount": max(0, total_old - total),
    }


def to_context_ids(user_id: int) -> List[str]:
    if not user_id:
        return []
    return [r["item_id"] for r in db.query("SELECT item_id FROM cart_items WHERE user_id = ?", (user_id,))]
