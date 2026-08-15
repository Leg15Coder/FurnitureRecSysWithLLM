import sqlite3
import threading

from . import config

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    is_confirmed INTEGER NOT NULL DEFAULT 0,
    provider TEXT NOT NULL DEFAULT 'email',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cart_items (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    added_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, item_id)
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'paid',
    total REAL NOT NULL DEFAULT 0,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT 'card',
    delivery_method TEXT NOT NULL DEFAULT 'courier',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL,
    name TEXT NOT NULL,
    price REAL NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_id, item_id)
);

CREATE TABLE IF NOT EXISTS promos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    subtitle TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    discount_percent INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS product_overrides (
    product_id TEXT PRIMARY KEY,
    price INTEGER,
    old_price INTEGER,
    in_stock INTEGER,
    stock_qty INTEGER,
    badge TEXT,
    is_promo INTEGER,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    provider TEXT NOT NULL DEFAULT 'mock',
    payment_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    amount REAL NOT NULL DEFAULT 0,
    method TEXT NOT NULL DEFAULT 'card',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

MIGRATIONS = [
    ("ALTER TABLE users ADD COLUMN is_banned INTEGER NOT NULL DEFAULT 0", "is_banned"),
]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with _lock:
        conn = connect()
        try:
            conn.executescript(SCHEMA)
            for sql, _col in MIGRATIONS:
                try:
                    conn.execute(sql)
                except sqlite3.OperationalError:
                    pass
            conn.commit()
        finally:
            conn.close()


def query(sql: str, params=(), one: bool = False):
    with _lock:
        conn = connect()
        try:
            cur = conn.execute(sql, params)
            rows = cur.fetchall()
            if one:
                return rows[0] if rows else None
            return rows
        finally:
            conn.close()


def execute(sql: str, params=()):
    with _lock:
        conn = connect()
        try:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur
        finally:
            conn.close()


def execute_many(sql: str, seq):
    with _lock:
        conn = connect()
        try:
            cur = conn.executemany(sql, seq)
            conn.commit()
            return cur
        finally:
            conn.close()


# ------------------------- Admin: товары -------------------------

def get_product_overrides() -> dict:
    rows = query("SELECT * FROM product_overrides")
    result = {}
    for r in rows:
        result[r["product_id"]] = {
            "price": r["price"],
            "old_price": r["old_price"],
            "in_stock": r["in_stock"],
            "stock_qty": r["stock_qty"],
            "badge": r["badge"],
            "is_promo": r["is_promo"],
        }
    return result


def set_product_override(product_id: str, fields: dict):
    current = query("SELECT * FROM product_overrides WHERE product_id = ?", (product_id,), one=True)
    merged = dict(current) if current else {}
    for key, value in fields.items():
        merged[key] = value
    if not any(merged.get(k) is not None for k in
               ("price", "old_price", "in_stock", "stock_qty", "badge", "is_promo")):
        execute("DELETE FROM product_overrides WHERE product_id = ?", (product_id,))
        return
    execute(
        """INSERT INTO product_overrides
           (product_id, price, old_price, in_stock, stock_qty, badge, is_promo)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(product_id) DO UPDATE SET
             price=excluded.price, old_price=excluded.old_price,
             in_stock=excluded.in_stock, stock_qty=excluded.stock_qty,
             badge=excluded.badge, is_promo=excluded.is_promo,
             updated_at=datetime('now')""",
        (product_id, merged.get("price"), merged.get("old_price"),
         merged.get("in_stock"), merged.get("stock_qty"),
         merged.get("badge"), merged.get("is_promo")),
    )


def clear_product_override(product_id: str):
    execute("DELETE FROM product_overrides WHERE product_id = ?", (product_id,))


# ------------------------- Admin: пользователи -------------------------

def set_user_banned(user_id: int, banned: bool):
    execute("UPDATE users SET is_banned = ? WHERE id = ?", (1 if banned else 0, user_id))


def all_users() -> list:
    return query("""
        SELECT u.*, COUNT(DISTINCT o.id) AS orders_count,
               COALESCE(SUM(o.total), 0) AS total_spent
        FROM users u
        LEFT JOIN orders o ON o.user_id = u.id
        GROUP BY u.id
        ORDER BY u.id
    """)


def admin_stats() -> dict:
    users = query("SELECT COUNT(*) AS c FROM users")[0]["c"]
    orders = query("SELECT COUNT(*) AS c FROM orders")[0]["c"]
    revenue = query("SELECT COALESCE(SUM(total), 0) AS s FROM orders WHERE status != 'cancelled'")[0]["s"]
    return {
        "users": users,
        "orders": orders,
        "revenue": revenue,
        "products": 0,  # заполняется из каталога
    }
