import argparse
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "src"))

from src.config import logger, PLACEHOLDER_DIR
from src.shop.catalog import load_catalog

CATEGORY_EN = {
    "Диваны": "sofa",
    "Кресла": "armchair",
    "Компьютерные кресла": "office chair",
    "Кровати": "bed",
    "Шкафы": "wardrobe",
    "Шкафы-купе": "sliding door wardrobe",
    "Комоды": "dresser with drawers",
    "Стеллажи": "open shelving unit",
    "Журнальные столики": "coffee table",
    "Письменные столы": "writing desk",
    "Обеденные столы": "dining table",
    "Стулья": "dining chair",
    "Пуфы": "pouf ottoman",
    "Банкетки": "storage bench",
    "Зеркала": "wall mirror",
    "Тумбы под ТВ": "tv media console",
    "Прихожие": "hallway entryway cabinet",
    "Кухонные гарнитуры": "modern kitchen cabinet set",
    "Обувницы": "shoe storage cabinet",
    "Вешалки": "coat rack with hangers",
}

STYLE_EN = {
    "Сканди": "scandinavian",
    "Лофт": "industrial loft",
    "Модерн": "modern",
    "Классика": "classic",
    "Минимализм": "minimalist",
    "Хай-тек": "hi-tech",
    "Прованс": "provencal",
    "Неоклассика": "neoclassical",
    "Эко": "eco natural wood",
    "Кантри": "country rustic",
    "Ар-деко": "art deco",
    "Этника": "ethnic",
    "Винтаж": "vintage",
    "Фьюжн": "fusion eclectic",
}

COLOR_EN = {
    "Белый": "white", "Черный": "black", "Серый": "grey",
    "Бежевый": "beige", "Светло-бежевый": "light beige",
    "Коричневый": "brown", "Темно-коричневый": "dark brown",
    "Дуб": "oak wood", "Светлый дуб": "light oak", "Темный дуб": "dark oak",
    "Орех": "walnut wood", "Сосна": "pine wood", "Дерево": "natural wood",
    "Бордовый": "burgundy", "Синий": "blue", "Голубой": "light blue",
    "Зеленый": "green", "Бирюзовый": "turquoise", "Желтый": "yellow",
    "Оранжевый": "orange", "Розовый": "pink", "Фиолетовый": "purple",
    "Золотой": "golden", "Медный": "copper", "Латунь": "brass",
    "Металлик": "metallic", "Темно-серый": "dark grey",
    "Светло-серый": "light grey", "Комбинированный": "mixed natural wood",
    "Пыльная роза": "dusty rose", "Пыльн": "dusty rose",
    "Терракота": "terracotta", "Графит": "graphite", "Индиго": "indigo",
    "Персиковый": "peach", "Мятный": "mint", "Лаванда": "lavender",
    "Слоновая кость": "ivory", "Шоколад": "chocolate brown",
}

STYLE_HINT = (
    "professional e-commerce product photo, soft studio lighting, "
    "neutral background, photorealistic, highly detailed"
)

MATERIAL_EN = {
    "сосн": "solid pine wood", "берез": "solid birch wood", "ясен": "solid ash wood",
    "бук": "solid beech wood", "орех": "walnut wood", "дуб": "oak wood",
    "лдсп": "laminated wood", "мдф": "MDF wood finish",
    "бархат": "velvet upholstery", "рогожк": "natural linen upholstery",
    "велюр": "velour upholstery", "кожзам": "eco leather upholstery",
    "кожа": "leather upholstery", "ткань": "fabric upholstery",
    "сталь": "steel", "металл": "metal", "алюмин": "aluminum",
    "латунь": "brass", "нержавеющ": "stainless steel", "чугун": "cast iron",
    "стекл": "glass", "зеркал": "mirrored glass", "ковк": "wrought iron",
    "пенополиуретан": "high density foam", "наполнитель": "cushioned",
    "каретн": "tufted button", "резьб": "carved wood", "эмаль": "enamel painted",
    "металл_каркас": "metal frame",
}

MATERIAL_KEYS = (
    "Материал", "Материал каркаса", "Материал обивки", "Материал столешницы",
    "Материал ножек", "Материал фасадов", "Материал фасада", "Материал ручек",
    "Материал рамы", "Материал основания", "Материал корпуса", "Материал сиденья",
    "Материал полок", "Материал наполнителя", "Материал профиля",
    "Материал_каркаса", "Материал_столешницы", "Обивка", "Отделка",
    "Покрытие", "Тип ткани", "Тип обивки",
)

SHAPE_EN = {
    "кругл": "round", "овальн": "oval", "прямоугольн": "rectangular",
    "квадратн": "square", "фигурн": "sculpted", "ажурн": "ornate",
}


def _first_match(value: str, mapping) -> str:
    vl = value.lower()
    for ru, en in mapping.items():
        if ru in vl:
            return en
    return ""


def _item_extra(item: dict) -> dict:
    extra = item.get("extra_fields") or {}
    return {k: v for k, v in {**item, **extra}.items()}


def _material_hint(item: dict) -> str:
    source = _item_extra(item)
    parts = []
    for key in MATERIAL_KEYS:
        value = source.get(key, "")
        if not value:
            continue
        en = _first_match(value, MATERIAL_EN)
        if en and en not in parts:
            parts.append(en)
    return ", ".join(parts[:2])


def _shape_hint(item: dict) -> str:
    source = _item_extra(item)
    for key in ("Форма", "Форма столешницы", "Тип спинки", "Тип ножек", "Стиль ножек"):
        value = source.get(key, "")
        if value:
            en = _first_match(value, SHAPE_EN)
            if en:
                return en
    return ""


def build_prompt(item: dict) -> str:
    cat = CATEGORY_EN.get(item["category"], item["category"])
    style = STYLE_EN.get(item["style"], item["style"])
    color = COLOR_EN.get(item["color"], item["color"])
    material = _material_hint(item)
    shape = _shape_hint(item)

    details = " ".join(filter(None, [f"made of {material}" if material else "", shape]))
    parts = [f"a {color} {cat}", f"{style} style"]
    if details:
        parts.append(details)
    return f"{', '.join(parts)}. {STYLE_HINT}"


def enrich_with_ollama(prompt: str, step: int) -> str:
    try:
        import requests

        system_prompt = (
            "You are an expert at writing prompts for Stable Diffusion XL. "
            "Rewrite the given product description into a highly detailed, artistic "
            "photorealistic prompt. Output ONLY the prompt text in English, no quotes, "
            "no explanations."
        )
        resp = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3",
                "prompt": f"{system_prompt}\n\nBase topic: {prompt}. "
                          f"This is image variant number {step}, make it unique.",
                "stream": False,
            },
            timeout=60,
        )
        resp.raise_for_status()
        text = resp.json().get("response", "").strip()
        return text if text else prompt
    except Exception as e:
        logger.warning(f"Ollama недоступен ({e}), использую шаблонный промпт.")
        return prompt


def select_items(args) -> list:
    items = load_catalog()
    if args.category:
        wanted = set(args.category)
        items = [i for i in items if i["category"] in wanted]
    if args.shuffle:
        import random

        random.shuffle(items)
    if args.limit:
        items = items[: args.limit]
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description="Генерация реалистичных изображений товаров (SDXL)")
    parser.add_argument("--category", action="append", help="Ограничить категорию (можно несколько)")
    parser.add_argument("--limit", type=int, default=None, help="Сгенерировать только первые N товаров")
    parser.add_argument("--shuffle", action="store_true", help="Перемешать порядок товаров")
    parser.add_argument("--overwrite", action="store_true", help="Перегенерировать уже существующие изображения")
    parser.add_argument("--use-ollama", action="store_true", help="Обогащать промпты через локальную Llama 3 (Ollama)")
    parser.add_argument("--steps", type=int, default=25)
    parser.add_argument("--guidance", type=float, default=7.5)
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--model", default="stabilityai/stable-diffusion-xl-base-1.0")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    from diffusers import DiffusionPipeline

    if not torch.cuda.is_available():
        logger.error("CUDA не найден. Генерация на CPU слишком медленная — завершаю работу.")
        sys.exit(1)

    items = select_items(args)
    logger.info(f"Будет обработано товаров: {len(items)}")

    todo = []
    for it in items:
        path = PLACEHOLDER_DIR / f"{it['id']}.png"
        if not path.exists() or args.overwrite:
            todo.append((it, path))

    logger.info(f"Из них к генерации: {len(todo)} (существующие пропускаются)")
    if not todo:
        logger.info("Нечего генерировать.")
        return

    logger.info(f"Загрузка модели {args.model}...")
    pipe = DiffusionPipeline.from_pretrained(
        args.model, torch_dtype=torch.float16, use_safetensors=True
    )
    pipe.enable_model_cpu_offload()
    pipe.enable_vae_slicing()
    pipe.enable_vae_tiling()

    PLACEHOLDER_DIR.mkdir(parents=True, exist_ok=True)
    total = len(todo)
    failed = 0
    start = time.time()

    for n, (item, path) in enumerate(todo, start=1):
        try:
            prompt = build_prompt(item)
            if args.use_ollama:
                prompt = enrich_with_ollama(prompt, args.seed + n)

            logger.info(f"[{n}/{total}] {item['name']}")
            generator = torch.Generator("cuda").manual_seed(args.seed + n * 42)
            image = pipe(
                prompt=prompt,
                num_inference_steps=args.steps,
                guidance_scale=args.guidance,
                width=args.width,
                height=args.height,
                generator=generator,
            ).images[0]
            image.save(path)
            logger.info(f"[{n}/{total}] OK -> {path.name} ({time.time() - start:.0f}s)")
        except Exception as e:
            failed += 1
            logger.error(f"[{n}/{total}] Ошибка: {e}")

    logger.info(
        f"Готово: {total - failed}/{total}. "
        f"Время: {time.time() - start:.0f}s. Изображения: {PLACEHOLDER_DIR}"
    )


if __name__ == "__main__":
    main()
