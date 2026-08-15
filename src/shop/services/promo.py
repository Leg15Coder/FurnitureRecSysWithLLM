from typing import Any, Dict, List, Optional

from .. import db


def seed_promos():
    existing = db.query("SELECT COUNT(*) AS c FROM promos", one=True)
    if existing and existing["c"]:
        return

    promos = [
        {
            "title": "Распродажа гостиной",
            "subtitle": "Диваны и кресла",
            "text": "Скидки до 30% на диваны, кресла и журнальные столики. Идеальный момент обновить гостиную.",
            "category": "Диваны",
            "discount_percent": 30,
            "sort_order": 1,
            "tone": "warm",
        },
        {
            "title": "Спальня мечты",
            "subtitle": "Кровати и комоды",
            "text": "Уютная спальня начинается с правильной кровати. Скидка 25% на кровати, тумбы и комоды.",
            "category": "Кровати",
            "discount_percent": 25,
            "sort_order": 2,
            "tone": "cool",
        },
        {
            "title": "Новинки скандинавского стиля",
            "subtitle": "Стиль, который вдохновляет",
            "text": "Светлые материалы, лаконичные формы и комфорт. Посмотрите свежую коллекцию в скандинавском стиле.",
            "category": "Скандинавский",
            "discount_percent": 0,
            "sort_order": 3,
            "tone": "green",
        },
        {
            "title": "Красота в деталях",
            "subtitle": "Зеркала и стеллажи",
            "text": "Добавьте воздух в интерьер: скидки до 20% на зеркала, стеллажи и тумбы под ТВ.",
            "category": "Зеркала",
            "discount_percent": 20,
            "sort_order": 4,
            "tone": "purple",
        },
    ]

    for p in promos:
        db.execute(
            """INSERT INTO promos (title, subtitle, text, image, category, discount_percent, active, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
            (p["title"], p["subtitle"], p["text"], "", p["category"], p["discount_percent"], p["sort_order"]),
        )
        _attach_tone(p["title"], p["tone"])


def _attach_tone(title: str, tone: str):
    db.execute("UPDATE promos SET image = ? WHERE title = ?", (f"tone:{tone}", title))


def get_active_promos() -> List[Dict[str, Any]]:
    rows = db.query(
        "SELECT * FROM promos WHERE active = 1 ORDER BY sort_order, id"
    )
    return [dict(r) for r in rows]


def get_all_promos() -> List[Dict[str, Any]]:
    rows = db.query("SELECT * FROM promos ORDER BY sort_order, id")
    return [dict(r) for r in rows]


def create_promo(payload: Dict[str, Any]) -> Dict[str, Any]:
    cur = db.execute(
        """INSERT INTO promos (title, subtitle, text, image, category, discount_percent, active, sort_order)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            payload.get("title", ""), payload.get("subtitle", ""),
            payload.get("text", ""), payload.get("image", ""),
            payload.get("category", ""), int(payload.get("discount_percent", 0)),
            1 if payload.get("active", True) else 0,
            int(payload.get("sort_order", 0)),
        ),
    )
    row = db.query("SELECT * FROM promos WHERE id = ?", (cur.lastrowid,), one=True)
    return dict(row)


def update_promo(promo_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    promo = db.query("SELECT * FROM promos WHERE id = ?", (promo_id,), one=True)
    if not promo:
        return None
    db.execute(
        """UPDATE promos SET title = ?, subtitle = ?, text = ?, image = ?, category = ?,
                            discount_percent = ?, active = ?, sort_order = ? WHERE id = ?""",
        (
            payload.get("title", promo["title"]),
            payload.get("subtitle", promo["subtitle"]),
            payload.get("text", promo["text"]),
            payload.get("image", promo["image"]),
            payload.get("category", promo["category"]),
            int(payload.get("discount_percent", promo["discount_percent"])),
            1 if payload.get("active", promo["active"]) else 0,
            int(payload.get("sort_order", promo["sort_order"])),
            promo_id,
        ),
    )
    row = db.query("SELECT * FROM promos WHERE id = ?", (promo_id,), one=True)
    return dict(row)


def delete_promo(promo_id: int) -> bool:
    cur = db.execute("DELETE FROM promos WHERE id = ?", (promo_id,))
    return cur.rowcount > 0
