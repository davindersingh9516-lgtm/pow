"""Seed demo data: a funded poster + open (escrowed) tasks spread across named
neighborhoods — enough spread and volume that the dashboard looks like a real
marketplace, not a toy (blueprint §10 Phase 1: "seed supply only against demand,
dense in ONE metro" — this seeds the demand side of that one metro).

Usage:
    python -m app.scripts.seed_demo [--count 20]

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

# One dense metro (blueprint §6 marketplace-liquidity plan), spread across named
# neighborhoods so the live map shows realistic geographic clustering, not one dot.
AREAS = {
    "Andheri": (19.1197, 72.8468),
    "Bandra": (19.0596, 72.8295),
    "Powai": (19.1176, 72.9060),
    "Lower Parel": (19.0000, 72.8300),
}

# (title, category, price_cents, area, tier) — mixed tiers so some tasks auto-pay
# instantly (ai_only) and most go through human review (single_validator), matching
# the tier distribution in docs/unit-economics.md.
SV = "single_validator"
AI = "ai_only"
DEMO_TASKS = [
    ("Photograph the cereal shelf — full aisle", "retail_audit", 300, "Andheri", SV),
    ("Storefront photo — main entrance signage", "retail_audit", 350, "Bandra", SV),
    ("Snack aisle shelf check — end-cap display", "retail_audit", 280, "Powai", AI),
    ("Dairy cooler photo — stock check", "retail_audit", 320, "Lower Parel", SV),
    ("Verify the address plate at the main gate", "address_verify", 250, "Andheri", AI),
    ("Confirm building number matches the listing", "address_verify", 220, "Bandra", SV),
    ("Photograph the society nameboard", "address_verify", 200, "Powai", AI),
    ("Confirm the ATM kiosk is operational", "asset_verify", 400, "Andheri", SV),
    ("Check the streetlight is functioning", "asset_verify", 260, "Bandra", AI),
    ("Verify the delivery locker is accessible", "asset_verify", 300, "Lower Parel", SV),
    ("Photograph the fire extinguisher tag date", "asset_verify", 240, "Powai", SV),
    ("Install and test the partner app — signup flow", "app_testing", 500, "Andheri", SV),
    ("Test checkout flow on the partner app", "app_testing", 550, "Bandra", SV),
    ("Report app crash reproduction steps", "app_testing", 450, "Lower Parel", AI),
    ("Map the new food-court entrances", "mapping", 500, "Powai", SV),
    ("Pin the new mall parking entrance", "mapping", 480, "Andheri", SV),
    ("Map the closed lane near the metro station", "mapping", 400, "Bandra", AI),
    ("Confirm the new bus stop location", "mapping", 350, "Lower Parel", SV),
    ("Photograph the recycled-plastic bin placement", "asset_verify", 280, "Andheri", AI),
    ("Verify the EV charging point is powered on", "asset_verify", 380, "Bandra", SV),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=len(DEMO_TASKS))
    args = parser.parse_args()

    db = SessionLocal()
    try:
        poster = User(role=UserRole.POSTER, display_name="demo-poster")
        db.add(poster)
        db.flush()

        chosen = DEMO_TASKS[: max(1, min(args.count, len(DEMO_TASKS)))]
        wallet_service.deposit(db, poster.id, sum(price for _, _, price, _, _ in chosen) + 1000)

        print(f"poster: {poster.id}")
        total_cents = 0
        for title, category, price, area, tier in chosen:
            lat0, lng0 = AREAS[area]
            task = tasks_service.create_task(
                db,
                poster.id,
                TaskCreate(
                    title=title,
                    category=category,
                    lat=lat0 + random.uniform(-0.003, 0.003),
                    lng=lng0 + random.uniform(-0.003, 0.003),
                    price_cents=price,
                    tier=tier,
                ),
            )
            tasks_service.publish_task(db, task.id, poster.id)
            total_cents += price
            print(f"task:   {task.id}  ${price / 100:.2f}  [{area}/{tier}]  {title}")
        db.commit()
        print(f"\n{len(chosen)} tasks published — ${total_cents / 100:.2f} total escrow held")
    finally:
        db.close()


if __name__ == "__main__":
    main()
