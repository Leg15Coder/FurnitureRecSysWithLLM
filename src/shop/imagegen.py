from __future__ import annotations

import ctypes
import os
import time
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

from . import config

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

DEFAULT_MODEL = "stabilityai/stable-diffusion-xl-base-1.0"

_pipe = None
_pipe_model = None


def _lock_path() -> Path:
    return config.DATA_DIR / ".imagegen.lock"


def process_alive(pid: int) -> bool:
    try:
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    except Exception:
        return False


def acquire_lock() -> bool:
    lock = _lock_path()
    try:
        if lock.exists():
            pid = lock.read_text().strip()
            if pid and process_alive(int(pid)):
                return False
            lock.unlink()
        lock.write_text(str(os.getpid()), encoding="utf-8")
        return True
    except Exception:
        return False


def release_lock():
    try:
        _lock_path().unlink(missing_ok=True)
    except Exception:
        pass


def generation_busy() -> bool:
    candidates = [_lock_path()]
    pid_file = config.BASE_DIR / "generate_images.pid"
    if pid_file.exists():
        candidates.append(pid_file)
    for f in candidates:
        if not f.exists():
            continue
        try:
            pid = f.read_text().strip()
            if pid and process_alive(int(pid)):
                return True
        except Exception:
            pass
    return False


def _item_extra(item: dict) -> dict:
    extra = item.get("extra_fields") or {}
    return {k: v for k, v in {**item, **extra}.items()}


def _first_match(value: str, mapping: dict) -> str:
    vl = value.lower()
    for ru, en in mapping.items():
        if ru in vl:
            return en
    return ""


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
        config.logger.warning(f"Ollama недоступен ({e}), использую шаблонный промпт.")
        return prompt


def load_pipe(model_id: str = DEFAULT_MODEL):
    global _pipe, _pipe_model
    if _pipe is not None and _pipe_model == model_id:
        return _pipe
    import torch
    from diffusers import DiffusionPipeline

    config.logger.info(f"Загрузка модели {model_id}...")
    _pipe = DiffusionPipeline.from_pretrained(
        model_id, torch_dtype=torch.float16, use_safetensors=True
    )
    _pipe.enable_model_cpu_offload()
    _pipe.enable_vae_slicing()
    _pipe.enable_vae_tiling()
    _pipe_model = model_id
    return _pipe


def image_path(item_id: str) -> Path:
    return config.PLACEHOLDER_DIR / f"{item_id}.png"


def has_image(item_id: str) -> bool:
    return image_path(item_id).exists()


def generate_one(
    item: dict,
    *,
    steps: int = 25,
    guidance: float = 7.5,
    width: int = 1024,
    height: int = 1024,
    seed: int = 42,
    use_ollama: bool = False,
    pipe=None,
) -> Path:
    import torch

    prompt = build_prompt(item)
    if use_ollama:
        prompt = enrich_with_ollama(prompt, seed)
    if pipe is None:
        pipe = load_pipe()

    config.logger.info(f"Генерация: {item['name']} ({prompt[:80]}...)")
    generator = torch.Generator("cuda").manual_seed(seed)
    image = pipe(
        prompt=prompt,
        num_inference_steps=steps,
        guidance_scale=guidance,
        width=width,
        height=height,
        generator=generator,
    ).images[0]

    path = image_path(item["id"])
    config.PLACEHOLDER_DIR.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def generate_items(
    items: Iterable[dict],
    *,
    steps: int = 25,
    guidance: float = 7.5,
    width: int = 1024,
    height: int = 1024,
    seed: int = 42,
    use_ollama: bool = False,
    overwrite: bool = False,
    on_progress: Optional[Callable[[int, int, dict], None]] = None,
) -> Dict[str, str]:
    import torch
    from diffusers import DiffusionPipeline

    todo = [
        it for it in items
        if overwrite or not image_path(it["id"]).exists()
    ]
    results: Dict[str, str] = {}
    if not todo:
        return results

    pipe = load_pipe()
    total = len(todo)
    start = time.time()
    for n, item in enumerate(todo, start=1):
        try:
            prompt = build_prompt(item)
            if use_ollama:
                prompt = enrich_with_ollama(prompt, seed + n)

            generator = torch.Generator("cuda").manual_seed(seed + n * 42)
            image = pipe(
                prompt=prompt,
                num_inference_steps=steps,
                guidance_scale=guidance,
                width=width,
                height=height,
                generator=generator,
            ).images[0]
            path = image_path(item["id"])
            config.PLACEHOLDER_DIR.mkdir(parents=True, exist_ok=True)
            image.save(path)
            results[item["id"]] = "ok"
            config.logger.info(f"[{n}/{total}] OK -> {path.name} ({time.time() - start:.0f}s)")
        except Exception as e:
            results[item["id"]] = f"error: {e}"
            config.logger.error(f"[{n}/{total}] Ошибка: {e}")
        if on_progress:
            on_progress(n, total, item)
    return results
