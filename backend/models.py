from uuid import uuid4
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Column, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON

from pydantic import BaseModel, ConfigDict

from database import Base


def json_type():
    try:
        return JSONB  # Use JSONB if Postgres is available
    except Exception:
        return JSON


# ORM MODELS
class PolicyORM(Base):
    __tablename__ = "policies"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    rules = Column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class ContentORM(Base):
    __tablename__ = "contents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    text_content = Column(Text, nullable=False)
    status = Column(String(64), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ModerationResultORM(Base):
    __tablename__ = "moderation_results"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    content_id = Column(String(36), nullable=False)
    safety_score = Column(String(8), nullable=True)
    quality_score = Column(String(8), nullable=True)
    overall_score = Column(String(8), nullable=True)
    flags = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    openai_result = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    claude_result = Column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    action = Column(String(32), nullable=True)
    action_reason = Column(Text, nullable=True)
    policy_id = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ReviewQueueORM(Base):
    __tablename__ = "review_queue"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    content_id = Column(String(36), nullable=False)
    moderation_result_id = Column(String(36), nullable=False)
    priority = Column(String(4), nullable=False, default="5")
    status = Column(String(32), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


# PYDANTIC SCHEMAS
class ContentSubmit(BaseModel):
    text_content: str


class ContentResponse(BaseModel):
    content_id: str
    status: str
    created_at: datetime


class ContentDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    text_content: str
    status: str
    created_at: datetime


class ModerationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    content_id: str
    safety_score: Optional[int] = None
    quality_score: Optional[int] = None
    overall_score: Optional[int] = None
    flags: List[str] = []
    openai_result: Optional[Dict[str, Any]] = None
    claude_result: Optional[Dict[str, Any]] = None
    action: Optional[str] = None
    action_reason: Optional[str] = None
    policy_id: Optional[str] = None
    created_at: datetime


class ContentWithModeration(BaseModel):
    content: ContentDetail
    moderation_result: Optional[ModerationResultResponse] = None
