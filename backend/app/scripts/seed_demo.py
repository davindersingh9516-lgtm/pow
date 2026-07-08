"""Seed demo data: a funded poster + open (escrowed) tasks around a location.

Usage:
    python -m app.scripts.seed_demo [--lat 19.0760] [--lng 72.8777] [--count 3]

Prints the poster id and task ids. Safe to run repeatedly — each run creates a
fresh poster with its own tasks.
"""

import argparse
import random

from app.core import models_registry  # noqa: F401
from app.core.db import SessionLocal
from app.modules.tasks import service as tasks_service
from app.modules.tasks.schemas import TaskCreate
from app.modules.users.models import User, UserRole
from app.modules.wallet import service as wallet_service

DEMO_TASKS = [
    ("Photograph the cereal shelf — full aisle", "retail_audit", 300),
    ("Verify the address plate at the main gate", "address_verify", 250),
    ("Storefront photo — main entrance signage", "retail_audit", 350),
    ("Confirm the ATM kiosk is operational", "asset_verify", 400),
    ("Map the new food-court entrances", "mapping", 500),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lat", type=float, default=19.0760)
    parser.add_argument("--lng", type=float, default=72.8777)
    parser.add_argument("--count", type=int, default=3)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        poster = User(role=UserRole.POSTER, display_name="demo-poster")
        db.add(poster)
        db.flush()

        chosen = DEMO_TASKS[: max(1, min(args.count, len(DEMO_TASKS)))]
        wallet_service.deposit(db, poster.id, sum(price for _, _, price in chosen) + 1000)

        print(f"poster: {poster.id}")
        for title, category, price in chosen:
            task = tasks_service.create_task(
                db,
                poster.id,
                TaskCreate(
                    title=title,
                    category=category,
                    lat=args.lat + random.uniform(-0.002, 0.002),
                    lng=args.lng + random.uniform(-0.002, 0.002),
                    price_cents=price,
                ),
            )
            tasks_service.publish_task(db, task.id, poster.id)
            print(f"task:   {task.id}  ${price / 100:.2f}  {title}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
