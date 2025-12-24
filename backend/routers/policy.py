from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from models import PolicyORM

router = APIRouter()


class RulesConfig(BaseModel):
    min_safety_score: int = Field(ge=0, le=100)
    min_quality_score: int = Field(ge=0, le=100)
    auto_reject_flags: List[str] = Field(default_factory=list)
    review_required_flags: List[str] = Field(default_factory=list)
    blocked_keywords: List[str] = Field(default_factory=list)


class PolicyCreateRequest(BaseModel):
    name: str
    rules: RulesConfig
    description: Optional[str] = None


class Policy(BaseModel):
    id: str
    name: str
    rules: RulesConfig
    description: Optional[str] = None
    is_active: bool = False


@router.post("", response_model=Policy, status_code=201)
@router.post("/", response_model=Policy, status_code=201)
async def create_policy(payload: PolicyCreateRequest, db: AsyncSession = Depends(get_db)):
    obj = PolicyORM(
        name=payload.name,
        description=payload.description,
        rules=payload.rules.model_dump(),
        is_active=False,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return Policy(
        id=obj.id,
        name=obj.name,
        rules=RulesConfig(**obj.rules),
        description=obj.description,
        is_active=obj.is_active,
    )


@router.get("", response_model=List[Policy])
@router.get("/", response_model=List[Policy])
async def list_policies(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PolicyORM))
    items = res.scalars().all()
    return [
        Policy(
            id=o.id,
            name=o.name,
            rules=RulesConfig(**o.rules),
            description=o.description,
            is_active=o.is_active,
        )
        for o in items
    ]


@router.get("/{policy_id}", response_model=Policy)
async def get_policy(policy_id: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PolicyORM).where(PolicyORM.id == policy_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Policy not found")
    return Policy(
        id=obj.id,
        name=obj.name,
        rules=RulesConfig(**obj.rules),
        description=obj.description,
        is_active=obj.is_active,
    )


@router.post("/{policy_id}/activate", response_model=Policy)
async def activate_policy(policy_id: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PolicyORM).where(PolicyORM.id == policy_id))
    obj = res.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Policy not found")
    # Deactivate all, then activate the chosen policy in a transaction
    await db.execute(update(PolicyORM).values(is_active=False))
    await db.execute(
        update(PolicyORM)
        .where(PolicyORM.id == policy_id)
        .values(is_active=True)
    )
    await db.commit()
    # Reload
    res2 = await db.execute(select(PolicyORM).where(PolicyORM.id == policy_id))
    obj2 = res2.scalar_one()
    return Policy(
        id=obj2.id,
        name=obj2.name,
        rules=RulesConfig(**obj2.rules),
        description=obj2.description,
        is_active=obj2.is_active,
    )
 
 
@router.get("/ping")
async def ping():
    return {"router": "policy", "status": "ok"}