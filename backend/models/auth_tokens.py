from backend.database import Base
from sqlalchemy import Column, Integer, String, DateTime, CheckConstraint, ForeignKey, Index, text
from sqlalchemy.sql import func
class AuthActionToken(Base):
    __tablename__ = "auth_action_tokens"

    token_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False )
    purpose = Column(String, nullable=False)
    token_hash = Column(String(64), nullable=False )
    email = Column(String, nullable=False)
    expires_at =  Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    failed_attempts = Column(Integer, nullable=False, server_default=text("0") )
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
            CheckConstraint(
                "purpose IN('email_verification', 'password_reset')",
                  name="valid_auth_token_purpose",),
            Index(
                "ix_auth_action_tokens_user_id_purpose",
                "user_id",
                "purpose",
            ),
    )