from flask_sqlalchemy import SQLAlchemy
from datetime import date

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="provider_manager")
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    provider = db.relationship("Provider", back_populates="user", uselist=False)

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)


class Provider(db.Model):
    __tablename__ = "providers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(50))
    address = db.Column(db.String(250))
    subscription_expiry = db.Column(db.Date)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), unique=True)
    user = db.relationship("User", back_populates="provider", foreign_keys=[user_id], uselist=False)

    clients = db.relationship("Client", back_populates="provider", cascade="all, delete-orphan")
    bills = db.relationship("Bill", back_populates="provider", cascade="all, delete-orphan")
    issues = db.relationship("Issue", back_populates="provider", cascade="all, delete-orphan")


class Client(db.Model):
    __tablename__ = "clients"

    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(50))
    address = db.Column(db.String(300))
    service_type = db.Column(db.String(100))
    speed_mbps = db.Column(db.Float, nullable=False, default=0)
    monthly_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    provider = db.relationship("Provider", back_populates="clients")
    bills = db.relationship("Bill", back_populates="client", cascade="all, delete-orphan")
    issues = db.relationship("Issue", back_populates="client", cascade="all, delete-orphan")


class Bill(db.Model):
    __tablename__ = "bills"

    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    payment_status = db.Column(db.String(20), nullable=False, default="unpaid")

    provider = db.relationship("Provider", back_populates="bills")
    client = db.relationship("Client", back_populates="bills")


class Issue(db.Model):
    __tablename__ = "issues"

    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="open")

    provider = db.relationship("Provider", back_populates="issues")
    client = db.relationship("Client", back_populates="issues")
