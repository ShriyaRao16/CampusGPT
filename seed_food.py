
import json
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import FoodVendor, MenuItem, VendorMenuItem

DATA = Path(__file__).resolve().parent / "seed_data"

NEW_COLUMNS = [("location", "VARCHAR(160)"), ("source_rating", "FLOAT"), ("source_review_count", "INTEGER")]


def ensure_columns():
    """SQLite cannot add columns by itself, so add the new food_vendors columns here."""
    with db.engine.begin() as conn:
        existing = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(food_vendors)")}
        for name, ddl in NEW_COLUMNS:
            if name not in existing:
                conn.exec_driver_sql(f"ALTER TABLE food_vendors ADD COLUMN {name} {ddl}")
                print(f"  added column food_vendors.{name}")


def seed_mess():
    rows = json.loads((DATA / "mess_menu.json").read_text(encoding="utf-8"))["rows"]
    for r in rows:
        entry = MenuItem.query.filter_by(day_of_week=r["day"], meal_type=r["meal"]).first()
        if entry is None:
            entry = MenuItem(day_of_week=r["day"], meal_type=r["meal"])
            db.session.add(entry)
        entry.description = ", ".join(r["items"])
        entry.is_sample = False
    return len(rows)


def seed_vendors():
    vendors = json.loads((DATA / "java_food_court.json").read_text(encoding="utf-8"))["vendors"]
    dish_count = 0
    for v in vendors:
        vendor = FoodVendor.query.filter_by(name=v["name"]).first()
        if vendor is None:
            vendor = FoodVendor(name=v["name"])
            db.session.add(vendor)

        section_names = [s["name"] for s in v["sections"]]
        vendor.vendor_type = v["vendor_type"]
        vendor.food_available = v["cuisine"] or ", ".join(section_names[:4])
        vendor.location = v["location"]
        vendor.contact_number = v["phone"]
        vendor.opening_hours = v["opening_hours"]
        vendor.source_rating = v["source_rating"]
        vendor.source_review_count = v["source_review_count"]
        vendor.is_sample = False

        vendor.menu_items.clear()   # replace the old dishes with the fresh list
        for section in v["sections"]:
            for dish in section["items"]:
                vendor.menu_items.append(VendorMenuItem(
                    section=section["name"], name=dish["name"], price=dish["price"], note=dish["note"]))
                dish_count += 1
    return len(vendors), dish_count


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        ensure_columns()
        meals = seed_mess()
        stalls, dishes = seed_vendors()
        db.session.commit()
        print(f"Done: {meals} mess meals, {stalls} stalls, {dishes} dishes.")