from datetime import datetime, timedelta, timezone
import hmac
from typing import Any, Dict, List, Optional

import bcrypt
import jwt
from fastapi import HTTPException, Request, Response, status
from itsdangerous import URLSafeSerializer, URLSafeTimedSerializer

from . import config, db

_cart_serializer = URLSafeSerializer(config.SECRET_KEY, salt="shop-cart")
_flash_serializer = URLSafeTimedSerializer(config.SECRET_KEY, salt="shop-flash")
_admin_serializer = URLSafeSerializer(config.SECRET_KEY, salt="shop-admin")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_session_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "typ": "session",
        "iat": _now(),
        "exp": _now() + timedelta(hours=config.SESSION_TTL_HOURS),
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def create_confirmation_token(user_id: int, purpose: str = "confirm") -> str:
    payload = {
        "sub": str(user_id),
        "typ": purpose,
        "iat": _now(),
        "exp": _now() + timedelta(hours=config.CONFIRM_TTL_HOURS),
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def decode_token(token: str, typ: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.JWT_ALGORITHM])
        if payload.get("typ") != typ:
            return None
        return payload
    except jwt.PyJWTError:
        return None


def set_session_cookie(response: Response, user_id: int):
    token = create_session_token(user_id)
    response.set_cookie(
        config.SESSION_COOKIE,
        token,
        max_age=config.SESSION_TTL_HOURS * 3600,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response):
    response.delete_cookie(config.SESSION_COOKIE)


def get_user_from_request(request: Request):
    token = request.cookies.get(config.SESSION_COOKIE)
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    if not token:
        return None
    payload = decode_token(token, "session")
    if not payload:
        return None
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        return None
    row = db.query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if not row:
        return None
    user = dict(row)
    if user.get("is_banned"):
        return None
    return user


def current_user_optional(request: Request) -> Optional[Dict[str, Any]]:
    return get_user_from_request(request)


def current_user(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется авторизация")
    return user


def current_confirmed_user(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется авторизация")
    if not user["is_confirmed"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Подтвердите адрес электронной почты")
    return user


# --- Guest cart cookie ---

def sign_cart(items: List[Dict[str, Any]]) -> str:
    return _cart_serializer.dumps(items)


def unsign_cart(raw: str) -> List[Dict[str, Any]]:
    if not raw:
        return []
    try:
        data = _cart_serializer.loads(raw)
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


def get_guest_cart(request: Request) -> List[Dict[str, Any]]:
    return unsign_cart(request.cookies.get(config.GUEST_CART_COOKIE))


def set_guest_cart_cookie(response: Response, items: List[Dict[str, Any]]):
    response.set_cookie(
        config.GUEST_CART_COOKIE,
        sign_cart(items),
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="lax",
    )


# --- Flash messages ---

def set_flashes(response: Response, messages: List[str]):
    value = _flash_serializer.dumps(messages)
    response.set_cookie(config.FLASH_COOKIE, value, max_age=300, httponly=True, samesite="lax")


def pop_flashes(request: Request) -> List[str]:
    raw = request.cookies.get(config.FLASH_COOKIE)
    if not raw:
        return []
    try:
        data = _flash_serializer.loads(raw, max_age=300)
        return data if isinstance(data, list) else []
    except Exception:
        return []


# ------------------------- Admin sessions -------------------------

def verify_admin_token(token: str) -> bool:
    expected = config.ADMIN_TOKEN
    if not expected:
        return False
    return hmac.compare_digest(token.strip(), expected)


def create_admin_session() -> str:
    return _admin_serializer.dumps({"admin": True})


def is_admin_session(request: Request) -> bool:
    raw = request.cookies.get(config.ADMIN_COOKIE)
    if not raw:
        return False
    try:
        data = _admin_serializer.loads(raw)
        return data.get("admin") is True
    except Exception:
        return False


def set_admin_cookie(response: Response, active: bool = True):
    if active:
        response.set_cookie(
            config.ADMIN_COOKIE, create_admin_session(),
            max_age=60 * 60 * 24, httponly=True, samesite="lax",
        )
    else:
        response.delete_cookie(config.ADMIN_COOKIE)
