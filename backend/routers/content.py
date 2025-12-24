from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from database import get_db
from models import ContentORM as Content, ModerationResultORM as ModerationResult
from models import (
    ContentSubmit, 
    ContentResponse, 
    ContentDetail,
    ContentWithModeration,
    ModerationResultResponse
)

router = APIRouter()

@router.post("/submit", response_model=ContentResponse, status_code=status.HTTP_201_CREATED)
async def submit_content(
    content_data: ContentSubmit,
    auto_moderate: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """
    Submit content for moderation.
    
    - Creates a new content entry in the database
    - Returns content_id and initial status
    - If auto_moderate=True (default), immediately triggers AI moderation
    """
    try:
        # Create new content entry
        new_content = Content(
            text_content=content_data.text_content,
            status="pending"
        )
        
        db.add(new_content)
        await db.commit()
        await db.refresh(new_content)
        
        # Auto-moderate if requested
        if auto_moderate:
            try:
                # Import inside try to catch missing deps cleanly
                from services.moderation import moderation_service
                from services.policy import policy_engine
                from models import ReviewQueueORM as ReviewQueue
                # Update to processing
                new_content.status = "processing"
                await db.commit()
                
                # Run moderation
                moderation_result = await moderation_service.moderate_content(
                    new_content.text_content
                )
                
                # Apply policy
                policy_decision = await policy_engine.apply_policy(
                    moderation_result=moderation_result,
                    text_content=new_content.text_content,
                    db=db
                )
                
                # Save moderation result
                new_moderation = ModerationResult(
                    content_id=new_content.id,
                    safety_score=moderation_result.get("safety_score"),
                    quality_score=moderation_result.get("quality_score"),
                    overall_score=moderation_result.get("overall_score"),
                    flags=moderation_result.get("flags", []),
                    openai_result=moderation_result.get("openai_result"),
                    claude_result=moderation_result.get("claude_result"),
                    action=policy_decision["action"],
                    action_reason=policy_decision["reason"],
                    policy_id=policy_decision.get("policy_id")
                )
                
                db.add(new_moderation)
                await db.flush()
                
                # Update content status
                new_content.status = policy_decision["action"]
                
                # Add to review queue if needed
                if policy_decision["action"] == "needs_review":
                    review_item = ReviewQueue(
                        content_id=new_content.id,
                        moderation_result_id=new_moderation.id,
                        priority=policy_decision.get("priority", 5),
                        status="pending"
                    )
                    db.add(review_item)
                
                await db.commit()
                await db.refresh(new_content)
                
            except Exception as e:
                print(f"Auto-moderation failed: {e}")
                # Continue even if moderation fails
                new_content.status = "pending"
                await db.commit()
        
        return ContentResponse(
            content_id=new_content.id,
            status=new_content.status,
            created_at=new_content.created_at
        )
    
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit content: {str(e)}"
        )

@router.get("/{content_id}", response_model=ContentWithModeration)
async def get_content(
    content_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get content details and its moderation result if available.
    """
    # Get content
    content_result = await db.execute(select(Content).where(Content.id == content_id))
    content = content_result.scalar_one_or_none()
    
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content with id {content_id} not found"
        )
    
    # Get moderation result if exists
    moderation_result = await db.execute(select(ModerationResult).where(ModerationResult.content_id == content_id))
    moderation = moderation_result.scalar_one_or_none()
    
    return ContentWithModeration(
        content=ContentDetail.model_validate(content),
        moderation_result=ModerationResultResponse.model_validate(moderation) if moderation else None
    )

@router.get("/", response_model=List[ContentDetail])
async def list_content(
    status_filter: str = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """
    List all content with optional status filter.
    
    - status_filter: Filter by status (pending, approved, rejected, needs_review)
    - limit: Number of results to return (default: 20)
    - offset: Pagination offset (default: 0)
    """
    query = select(Content)
    
    if status_filter:
        query = query.where(Content.status == status_filter)
    
    query = query.order_by(Content.created_at.desc()).limit(limit).offset(offset)
    
    result = await db.execute(query)
    contents = result.scalars().all()
    
    return [ContentDetail.from_orm(c) for c in contents]

@router.post("/{content_id}/moderate", response_model=ModerationResultResponse)
async def moderate_content(
    content_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Trigger AI-powered moderation for specific content.
    
    This will:
    1. Run content through AI moderation (OpenAI + Claude)
    2. Apply active policy rules
    3. Store moderation result
    4. Update content status (approved/rejected/needs_review)
    5. Add to review queue if needed
    """
    from services.moderation import moderation_service
    from services.policy import policy_engine
    from database import ReviewQueue
    
    # Get content
    content_result = await db.execute(select(Content).where(Content.id == content_id))
    content = content_result.scalar_one_or_none()
    
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content with id {content_id} not found"
        )
    
    try:
        # Update status to processing
        content.status = "processing"
        await db.commit()
        
        # Run AI moderation
        moderation_result = await moderation_service.moderate_content(content.text_content)
        
        # Apply policy
        policy_decision = await policy_engine.apply_policy(
            moderation_result=moderation_result,
            text_content=content.text_content,
            db=db
        )
        
        # Create moderation result record
        new_moderation = ModerationResult(
            content_id=content.id,
            safety_score=moderation_result.get("safety_score"),
            quality_score=moderation_result.get("quality_score"),
            overall_score=moderation_result.get("overall_score"),
            flags=moderation_result.get("flags", []),
            openai_result=moderation_result.get("openai_result"),
            claude_result=moderation_result.get("claude_result"),
            action=policy_decision["action"],
            action_reason=policy_decision["reason"],
            policy_id=policy_decision.get("policy_id")
        )
        
        db.add(new_moderation)
        await db.flush()  # Get the ID without committing
        
        # Update content status based on policy decision
        content.status = policy_decision["action"]
        
        # If needs review, add to review queue
        if policy_decision["action"] == "needs_review":
            review_item = ReviewQueue(
                content_id=content.id,
                moderation_result_id=new_moderation.id,
                priority=policy_decision.get("priority", 5),
                status="pending"
            )
            db.add(review_item)
        
        await db.commit()
        await db.refresh(new_moderation)
        
        return ModerationResultResponse.from_orm(new_moderation)
    
    except Exception as e:
        await db.rollback()
        content.status = "pending"  # Reset status on error
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Moderation failed: {str(e)}"
        )

@router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content(
    content_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete content and associated moderation results.
    """
    content_result = await db.execute(
        select(Content).where(Content.id == content_id)
    )
    content = content_result.scalar_one_or_none()
    
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content with id {content_id} not found"
        )
    
    await db.delete(content)
    await db.commit()
    
    return None