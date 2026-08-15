import uuid
from typing import Any, Dict, Optional

import requests

from .. import config, db

PROVIDER_MOCK = "mock"
PROVIDER_YOOKASSA = "yookassa"

METHOD_CARD = "card"
METHOD_SBP = "sbp"
METHOD_CASH = "cash"

ONLINE_METHODS = {METHOD_CARD, METHOD_SBP}


def get_provider() -> str:
    provider = (config.PAYMENT_PROVIDER or PROVIDER_MOCK).lower()
    return provider if provider in (PROVIDER_MOCK, PROVIDER_YOOKASSA) else PROVIDER_MOCK


def provider_label() -> str:
    if get_provider() == PROVIDER_YOOKASSA:
        return "ЮKassa (Мир / Visa / MasterCard / СБП)"
    return "Демо-оплата (мгновенно, без списания средств)"


def _payment_url(order_id: str, method: str) -> str:
    return f"{config.SITE_URL}/payment/mock/{order_id}?method={method}"


def _yookassa_create_payment(order_id: str, amount: float, method: str, return_url: str) -> Dict[str, str]:
    if not config.YOOKASSA_SHOP_ID or not config.YOOKASSA_SECRET_KEY:
        raise ValueError("YOOKASSA_SHOP_ID / YOOKASSA_SECRET_KEY не заданы")

    method_type = "sbp" if method == METHOD_SBP else "bank_card"
    payload = {
        "amount": {"value": f"{amount:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": f"Заказ {order_id[:8]} в МебельСтиль",
        "payment_method_data": {"type": method_type},
        "metadata": {"order_id": order_id},
    }
    resp = requests.post(
        f"{config.YOOKASSA_API_URL}/payments",
        json=payload,
        auth=(config.YOOKASSA_SHOP_ID, config.YOOKASSA_SECRET_KEY),
        headers={"Idempotence-Key": str(uuid.uuid4())},
        timeout=30,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"ЮKassa: {resp.status_code} {resp.text[:200]}")
    data = resp.json()
    return {
        "payment_id": data.get("id", ""),
        "payment_url": (data.get("confirmation") or {}).get("confirmation_url", ""),
    }


def create_payment(order_id: str, amount: float, method: str, return_url: str) -> Dict[str, Any]:
    payment_id = ""
    payment_url = ""
    provider = get_provider()

    if provider == PROVIDER_YOOKASSA:
        result = _yookassa_create_payment(order_id, amount, method, return_url)
        payment_id = result["payment_id"]
        payment_url = result["payment_url"]
    else:
        payment_url = _payment_url(order_id, method)

    db.execute(
        """INSERT INTO payments (id, order_id, provider, payment_id, status, amount, method)
           VALUES (?, ?, ?, ?, 'pending', ?, ?)""",
        (str(uuid.uuid4()), order_id, provider, payment_id, amount, method),
    )
    return {
        "id": order_id,
        "provider": provider,
        "payment_id": payment_id,
        "payment_url": payment_url,
        "amount": amount,
        "method": method,
    }


def get_payment(order_id: str) -> Optional[Dict[str, Any]]:
    row = db.query("SELECT * FROM payments WHERE order_id = ? ORDER BY created_at DESC", (order_id,), one=True)
    return dict(row) if row else None


def set_payment_status(order_id: str, status: str) -> bool:
    if status not in ("succeeded", "cancelled"):
        return False
    cur = db.execute(
        """UPDATE payments SET status = ?, updated_at = datetime('now')
           WHERE order_id = ? AND status = 'pending'""",
        (status, order_id),
    )
    return cur.rowcount > 0


def mark_paid(order_id: str) -> bool:
    set_payment_status(order_id, "succeeded")
    cur = db.execute("UPDATE orders SET status = 'paid' WHERE id = ? AND status = 'pending'", (order_id,))
    return cur.rowcount > 0


def mark_cancelled(order_id: str) -> bool:
    set_payment_status(order_id, "cancelled")
    cur = db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (order_id,))
    return cur.rowcount > 0


def refund_payment(order_id: str) -> bool:
    payment = get_payment(order_id)
    if not payment or not payment["payment_id"] or payment["provider"] != PROVIDER_YOOKASSA:
        return False
    try:
        resp = requests.post(
            f"{config.YOOKASSA_API_URL}/refunds",
            json={
                "amount": {"value": f"{payment['amount']:.2f}", "currency": "RUB"},
                "payment_id": payment["payment_id"],
            },
            auth=(config.YOOKASSA_SHOP_ID, config.YOOKASSA_SECRET_KEY),
            headers={"Idempotence-Key": str(uuid.uuid4())},
            timeout=30,
        )
        return resp.status_code < 400
    except Exception as e:
        config.logger.error(f"Не удалось вернуть платёж {order_id}: {e}")
        return False
