import argparse
import random
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "src"))

from src.config import logger
from src.shop import imagegen
from src.shop.catalog import load_catalog


def select_items(args) -> list:
    items = load_catalog()
    if args.category:
        wanted = set(args.category)
        items = [i for i in items if i["category"] in wanted]
    if args.shuffle:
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
    parser.add_argument("--model", default=imagegen.DEFAULT_MODEL)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch

    if not torch.cuda.is_available():
        logger.error("CUDA не найден. Генерация на CPU слишком медленная — завершаю работу.")
        sys.exit(1)

    items = select_items(args)
    logger.info(f"Будет обработано товаров: {len(items)}")

    todo = [it for it in items if args.overwrite or not imagegen.has_image(it["id"])]
    logger.info(f"Из них к генерации: {len(todo)} (существующие пропускаются)")
    if not todo:
        logger.info("Нечего генерировать.")
        return

    if not imagegen.acquire_lock():
        logger.error("Другой процесс уже генерирует изображения (лок занят). Завершаю работу.")
        sys.exit(1)
    try:
        results = imagegen.generate_items(
            items,
            steps=args.steps,
            guidance=args.guidance,
            width=args.width,
            height=args.height,
            seed=args.seed,
            use_ollama=args.use_ollama,
            overwrite=args.overwrite,
        )
    finally:
        imagegen.release_lock()
    ok = sum(1 for v in results.values() if v == "ok")
    logger.info(f"Готово: {ok}/{len(todo)}. Изображения: {imagegen.config.PLACEHOLDER_DIR}")


if __name__ == "__main__":
    main()
