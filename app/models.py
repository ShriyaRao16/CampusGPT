from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)  # never the plain password
    role = db.Column(db.String(10), nullable=False, default="student")  # student | admin
    created_at = db.Column(db.DateTime, default=utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class LostFoundItem(db.Model):
    __tablename__ = "lost_found_items"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    report_type = db.Column(db.String(5), nullable=False)  # lost | found
    item_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    event_date = db.Column(db.Date, nullable=False)
    image_filename = db.Column(db.String(255))
    contact_info = db.Column(db.String(120))  # optional, typed by the reporter
    status = db.Column(db.String(12), nullable=False, default="open")  # open | recovered
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    reporter = db.relationship("User", backref="reports")


class FoodVendor(db.Model):
    """A food stall or eating spot. vendor_type: java_court | vendor_square."""
    __tablename__ = "food_vendors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    vendor_type = db.Column(db.String(30), nullable=False)
    contact_number = db.Column(db.String(20))
    food_available = db.Column(db.String(255))      # cuisine / what they serve
    price_range = db.Column(db.String(50))
    opening_hours = db.Column(db.String(80))
    delivery_available = db.Column(db.Boolean, default=False)
    hostel_coverage = db.Column(db.String(120))
    is_sample = db.Column(db.Boolean, default=True)  # False for data supplied by students
    location = db.Column(db.String(160))
    source_rating = db.Column(db.Float)              # rating copied from the source listing
    source_review_count = db.Column(db.Integer)

    menu_items = db.relationship("VendorMenuItem", backref="vendor",
                                 cascade="all, delete-orphan", order_by="VendorMenuItem.id")


class VendorMenuItem(db.Model):
    """One dish with a price on a stall's menu."""
    __tablename__ = "vendor_menu_items"

    id = db.Column(db.Integer, primary_key=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey("food_vendors.id"), nullable=False, index=True)
    section = db.Column(db.String(80), nullable=False)   # e.g. Biryani, Rolls
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Integer, nullable=False)        # rupees
    note = db.Column(db.String(120))


class MenuItem(db.Model):
    """The hostel mess menu: one row per day and meal."""
    __tablename__ = "menu_items"
    __table_args__ = (db.UniqueConstraint("day_of_week", "meal_type"),)

    id = db.Column(db.Integer, primary_key=True)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0 = Monday ... 6 = Sunday
    meal_type = db.Column(db.String(10), nullable=False)  # breakfast|lunch|snacks|dinner
    description = db.Column(db.Text, nullable=False)      # dishes separated by ", "
    timing = db.Column(db.String(40))
    is_sample = db.Column(db.Boolean, default=True)


class StallTip(db.Model):
    """A short student tip about a Java Food Court stall, e.g. 'Chicken biryani is the best here'."""
    __tablename__ = "stall_tips"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey("food_vendors.id"), nullable=False, index=True)
    dish = db.Column(db.String(80))                    # optional: which dish the tip is about
    comment = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    user = db.relationship("User", backref="stall_tips")
    vendor = db.relationship("FoodVendor", backref=db.backref("tips", cascade="all, delete-orphan"))

class Conversation(db.Model):
    """One chat thread in the AI assistant."""
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    mode = db.Column(db.String(15), nullable=False)  # study|coding|career|productivity
    title = db.Column(db.String(80), nullable=False, default="New chat")
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    messages = db.relationship("ChatMessage", backref="conversation",
                               cascade="all, delete-orphan", order_by="ChatMessage.id")


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("conversations.id"), nullable=False, index=True)
    role = db.Column(db.String(5), nullable=False)  # user | model
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)