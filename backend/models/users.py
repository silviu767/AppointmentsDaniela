from sqlalchemy import Column, Integer, String, Boolean, DateTime, CheckConstraint
from backend.database import Base
from sqlalchemy.sql import func

class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String, unique=True, nullable=True)
    phone = Column(String, nullable=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    password_hash = Column(String, nullable=True)
    role = Column(String, server_default="client", nullable=False)
    email_verified = Column(Boolean, server_default="false", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    auth_version = Column(Integer, server_default="0", nullable=False)

    __table_args__ = (
        CheckConstraint("role IN('client', 'admin')", name="valid_role"),
        CheckConstraint("password_hash is NULL or email IS NOT NULL", name="account_requires_email")
    )