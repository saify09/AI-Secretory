from sqlalchemy import Column, String, DateTime, JSON, Integer, Text
from sqlalchemy.sql import func
from app.db.base import Base


class AuditLogDB(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    log_id = Column(String(36), unique=True, nullable=False)
    conversation_id = Column(String(36), nullable=False, index=True)
    event_type = Column(String(100), nullable=False)
    actor = Column(String(200), nullable=False)
    previous_state = Column(String(50))
    new_state = Column(String(50))
    payload = Column(JSON, default={})
    timestamp = Column(DateTime(timezone=True), server_default=func.now())


class ConversationArchiveDB(Base):
    __tablename__ = "conversation_archive"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String(36), unique=True, nullable=False, index=True)
    status = Column(String(50), nullable=False)
    channel = Column(String(20))
    guest_email = Column(String(255), index=True)
    guest_name = Column(String(255))
    guest_company = Column(String(255))
    priority = Column(String(20))
    agreed_slot_start = Column(DateTime(timezone=True))
    agreed_slot_end = Column(DateTime(timezone=True))
    raw_transcript = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
