import hashlib
import html
import json
from typing import Any, Dict, List, Optional

from . import config

_catalog: List[Dict[str, Any]] = []
_by_id: Dict[str, Dict[str, Any]] = {}
_facets: Dict[str, Any] = {}

STANDARD_KEYS = {"ID", "Категория", "Стиль", "Цвет", "Название", "Габариты", "Описание", "Вес"}

BASE_PRICES = {
    "Диваны": 89900,
    "Кресла": 45900,
    "Кровати": 59900,
    "Шкафы": 74900,
    "Шкафы-купе": 119000,
    "Комоды": 38900,
    "Стеллажи": 21900,
    "Журнальные столики": 15900,
    "Письменные столы": 24900,
    "Обеденные столы": 39900,
    "Стулья": 8900,
    "Пуфы": 6900,
    "Банкетки": 12900,
    "Зеркала": 5900,
    "Тумбы под ТВ": 27900,
    "Прихожие": 45900,
    "Кухонные гарнитуры": 149000,
    "Обувницы": 14900,
    "Вешалки": 7900,
}
DEFAULT_PRICE = 19900

EMOJI = {
    "Диваны": "🛋", "Кресла": "🪑", "Кровати": "🛏", "Шкафы": "🚪",
    "Шкафы-купе": "🚪", "Комоды": "🗄", "Стеллажи": "🗄",
    "Журнальные столики": "☕", "Письменные столы": "📚",
    "Обеденные столы": "🍽", "Стулья": "🪑", "Пуфы": "🧺",
    "Банкетки": "🛋", "Зеркала": "🪞", "Тумбы под ТВ": "📺",
    "Прихожие": "🧥", "Кухонные гарнитуры": "🍳", "Обувницы": "👟",
    "Вешалки": "🧥",
}

PALETTE = [
    ("#2a1c10", "#0e0c08"), ("#1b2433", "#0c1016"), ("#1a2a20", "#0b120e"),
    ("#2a2036", "#110d18"), ("#2b1a15", "#120b09"), ("#1e1e26", "#0d0d12"),
    ("#16263a", "#0a1320"), ("#2b2410", "#120f07"),
]
ACCENT = "#e0a458"


def _hash01(seed) -> float:
    h = int(hashlib.md5(str(seed).encode("utf-8")).hexdigest()[:8], 16)
    return h / 0xFFFFFFFF


def _enrich(item: Dict[str, Any], idx: int, total: int) -> Dict[str, Any]:
    iid = item["ID"]

    def rnd(lo: float, hi: float) -> float:
        return lo + _hash01(f"{iid}:{lo}:{hi}") * (hi - lo)

    base = BASE_PRICES.get(item.get("Категория", ""), DEFAULT_PRICE)
    price = int(round(base * (0.82 + rnd(0, 0.5)) / 100) * 100)
    has_discount = rnd(0, 1) < 0.42
    old_price = None
    if has_discount:
        old_price = int(round(price * (1.15 + rnd(0, 0.45)) / 100) * 100)

    rating = round(3.4 + rnd(0, 1.6), 1)
    reviews = int(rnd(0, 480))
    sales = int(rnd(0, 1500))
    in_stock = rnd(0, 1) < 0.88
    stock_qty = int(rnd(1, 60)) if in_stock else 0

    badge = None
    if old_price:
        badge = "Скидка"
    elif sales > 1000:
        badge = "Хит продаж"
    elif idx >= total - 15:
        badge = "Новинка"

    extra_fields = {k: v for k, v in item.items() if k not in STANDARD_KEYS}

    search_text = " ".join([
        item.get("Название", ""), item.get("Категория", ""),
        item.get("Стиль", ""), item.get("Цвет", ""),
        item.get("Описание", ""), item.get("Габариты", "")
    ]).lower()

    return {
        "id": iid,
        "name": item.get("Название", "Без названия"),
        "category": item.get("Категория", ""),
        "style": item.get("Стиль", ""),
        "color": item.get("Цвет", ""),
        "dimensions": item.get("Габариты", ""),
        "description": item.get("Описание", ""),
        "weight": item.get("Вес", ""),
        "extra_fields": extra_fields,
        "price": price,
        "old_price": old_price,
        "rating": rating,
        "reviews": int(reviews),
        "sales": int(sales),
        "in_stock": bool(in_stock),
        "stock_qty": int(stock_qty),
        "badge": badge,
        "is_promo": bool(old_price),
        "image": f"/static/img/items/{iid}.svg",
        "search_text": search_text,
        "index": idx,
    }


def load_catalog() -> List[Dict[str, Any]]:
    global _catalog, _by_id, _facets
    if _catalog:
        return _catalog

    with open(config.CATALOG_JSON, "r", encoding="utf-8") as f:
        raw = json.load(f)

    total = len(raw)
    _catalog = [_enrich(item, idx, total) for idx, item in enumerate(raw)]
    _by_id = {it["id"]: it for it in _catalog}

    categories = sorted({it["category"] for it in _catalog}, key=lambda c: _catalog[0]["category"])
    styles = sorted({it["style"] for it in _catalog})
    colors = sorted({it["color"] for it in _catalog})
    prices = [it["price"] for it in _catalog]
    _facets = {
        "categories": [{"name": c, "count": sum(1 for i in _catalog if i["category"] == c)} for c in categories],
        "styles": [{"name": s, "count": sum(1 for i in _catalog if i["style"] == s)} for s in styles],
        "colors": [{"name": c, "count": sum(1 for i in _catalog if i["color"] == c)} for c in colors],
        "price_min": min(prices),
        "price_max": max(prices),
    }
    config.logger.info(f"Каталог загружен: {total} товаров, {len(categories)} категорий.")
    return _catalog


def get_item(item_id: str) -> Optional[Dict[str, Any]]:
    if not _by_id:
        load_catalog()
    return _by_id.get(item_id)


def facets() -> Dict[str, Any]:
    if not _facets:
        load_catalog()
    return _facets


def search_items(category=None, style=None, color=None, q=None,
                 price_min=None, price_max=None, in_stock=None,
                 promo=None, sort="popular", page=1, per_page=12):
    items = load_catalog()

    if category:
        items = [i for i in items if i["category"] in category]
    if style:
        items = [i for i in items if i["style"] in style]
    if color:
        items = [i for i in items if i["color"] in color]
    if q:
        ql = q.lower().strip()
        items = [i for i in items if ql in i["search_text"]]
    if price_min is not None:
        items = [i for i in items if i["price"] >= price_min]
    if price_max is not None:
        items = [i for i in items if i["price"] <= price_max]
    if in_stock:
        items = [i for i in items if i["in_stock"]]
    if promo:
        items = [i for i in items if i["is_promo"]]

    sorters = {
        "popular": lambda i: i["sales"],
        "price_asc": lambda i: i["price"],
        "price_desc": lambda i: -i["price"],
        "rating": lambda i: i["rating"],
        "new": lambda i: -i["index"],
        "discount": lambda i: (i["old_price"] or i["price"]) - i["price"],
    }
    if sort in sorters:
        items = sorted(items, key=sorters[sort], reverse=(sort not in ("price_asc",)))

    total = len(items)
    pages = max(1, -(-total // per_page))
    page = min(max(1, page), pages)
    start = (page - 1) * per_page
    return items[start:start + per_page], total, page, pages


def svg_placeholder(item: Dict[str, Any]) -> str:
    iid = item["id"]
    idx = int(_hash01(f"{iid}:pal") * len(PALETTE))
    c1, c2 = PALETTE[idx % len(PALETTE)]
    emoji = EMOJI.get(item["category"], "🛋")
    cat = html.escape(item["category"]).upper()
    name = html.escape(item["name"][:42])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="600" fill="url(#g)"/>
  <circle cx="680" cy="70" r="230" fill="rgba(224,164,88,0.08)"/>
  <circle cx="120" cy="560" r="180" fill="rgba(255,255,255,0.04)"/>
  <rect x="56" y="56" width="688" height="488" rx="26" fill="none" stroke="rgba(224,164,88,0.35)" stroke-width="2"/>
  <text x="400" y="308" font-family="Arial, Helvetica, sans-serif" font-size="150" text-anchor="middle" opacity="0.92">{emoji}</text>
  <text x="400" y="432" font-family="Arial, Helvetica, sans-serif" font-size="25" font-weight="600" letter-spacing="4" fill="rgba(236,236,239,0.62)" text-anchor="middle">{cat}</text>
  <rect x="352" y="452" width="96" height="3" rx="1.5" fill="#e0a458"/>
  <text x="400" y="492" font-family="Arial, Helvetica, sans-serif" font-size="28" font-weight="bold" fill="#ececef" text-anchor="middle">{name}</text>
</svg>'''


def generate_placeholder_images(items: List[Dict[str, Any]]):
    config.PLACEHOLDER_DIR.mkdir(parents=True, exist_ok=True)
    written = 0
    for it in items:
        path = config.PLACEHOLDER_DIR / f"{it['id']}.svg"
        if not path.exists():
            path.write_text(svg_placeholder(it), encoding="utf-8")
            written += 1
    if written:
        config.logger.info(f"Сгенерировано {written} изображений-заглушек.")
