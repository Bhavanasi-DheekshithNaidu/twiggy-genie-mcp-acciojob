"""Idempotent dataset seeder for Twiggy Genie.

Loads `twiggy_genie_v1/restaurants.json` (R001..R120) and
`twiggy_genie_v1/dishes.json` (D0001..D3000) preserving exact IDs.
Also creates a demo user account for easy manual testing.
"""

import json
import logging
from sqlalchemy.orm import Session

from backend.auth import hash_password
from backend.config import CITY_COORDS, get_settings
from backend.db import SessionLocal, init_db
from backend.models import Dish, Restaurant, User

logger = logging.getLogger(__name__)


def seed_database(db: Session | None = None) -> dict:
    """Seed restaurants, dishes, and demo user if not already present."""
    settings = get_settings()
    owns_session = db is None
    if owns_session:
        init_db()
        db = SessionLocal()

    assert db is not None
    try:
        restaurants_path = settings.dataset_dir / "restaurants.json"
        dishes_path = settings.dataset_dir / "dishes.json"

        existing_r = db.query(Restaurant).count()
        existing_d = db.query(Dish).count()

        r_added = 0
        if existing_r == 0:
            restaurants_data = json.loads(restaurants_path.read_text(encoding="utf-8"))
            for row in restaurants_data:
                db.add(
                    Restaurant(
                        id=row["id"],
                        name=row["name"],
                        city=row["city"],
                        cuisine=row["cuisine"],
                        description=row.get("description", ""),
                        lat=float(row["lat"]),
                        lng=float(row["lng"]),
                        rating=float(row.get("rating", 4.0)),
                        open_hours=row.get("open_hours", "10:00-23:00"),
                        is_open=bool(row.get("is_open", True)),
                        price_band=int(row.get("price_band", 2)),
                    )
                )
            db.commit()
            r_added = len(restaurants_data)

        d_added = 0
        if existing_d == 0:
            dishes_data = json.loads(dishes_path.read_text(encoding="utf-8"))
            batch = [
                Dish(
                    id=row["id"],
                    restaurant_id=row["restaurant_id"],
                    name=row["name"],
                    veg_type=row["veg_type"],
                    jain_friendly=bool(row.get("jain_friendly", False)),
                    spice_level=int(row.get("spice_level", 2)),
                    allergens=list(row.get("allergens", [])),
                    price=int(row["price"]),
                    prep_minutes=int(row.get("prep_minutes", 15)),
                    rating=float(row.get("rating", 4.0)),
                )
                for row in dishes_data
            ]
            db.bulk_save_objects(batch)
            db.commit()
            d_added = len(batch)

        # Ensure a convenient demo user exists
        demo_email = "demo@twiggy.ai"
        if not db.query(User).filter(User.email == demo_email).first():
            lat, lng = CITY_COORDS["bengaluru"]
            db.add(
                User(
                    id="user-demo-001",
                    email=demo_email,
                    name="Demo User",
                    password_hash=hash_password("demo1234"),
                    address="Indiranagar 100 Feet Road, Bengaluru",
                    city="Bengaluru",
                    lat=lat,
                    lng=lng,
                    diet="veg",
                    allergens=["peanut"],
                    default_budget=500,
                )
            )
            db.commit()

        summary = {
            "restaurants_total": db.query(Restaurant).count(),
            "dishes_total": db.query(Dish).count(),
            "restaurants_added": r_added,
            "dishes_added": d_added,
        }
        logger.info("Database seed complete: %s", summary)
        return summary
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(seed_database())
