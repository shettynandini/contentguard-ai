from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Dict, Any
from collections import Counter

from database import get_db, Content, ModerationResult, Policy
from models import AnalyticsSummary, PolicyPerformance

router = APIRouter()

@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(db: AsyncSession = Depends(get_db)):
    """
    Get overall analytics summary.
    
    Returns:
    - Total content processed
    - Count by status (approved, rejected, needs_review)
    - Average scores
    - Flag distribution
    """
    
    # Total content processed
    total_result = await db.execute(
        select(func.count(Content.id)).where(Content.status != "pending")
    )
    total_processed = total_result.scalar() or 0
    
    # Count by status
    approved_result = await db.execute(
        select(func.count(Content.id)).where(Content.status == "approved")
    )
    auto_approved = approved_result.scalar() or 0
    
    rejected_result = await db.execute(
        select(func.count(Content.id)).where(Content.status == "rejected")
    )
    auto_rejected = rejected_result.scalar() or 0
    
    review_result = await db.execute(
        select(func.count(Content.id)).where(Content.status == "needs_review")
    )
    needs_review = review_result.scalar() or 0
    
    # Average scores
    scores_result = await db.execute(
        select(
            func.avg(ModerationResult.safety_score),
            func.avg(ModerationResult.quality_score)
        )
    )
    scores = scores_result.first()
    avg_safety = float(scores[0]) if scores[0] else None
    avg_quality = float(scores[1]) if scores[1] else None
    
    # Flag distribution
    flags_result = await db.execute(
        select(ModerationResult.flags).where(ModerationResult.flags.isnot(None))
    )
    all_flags = flags_result.scalars().all()
    
    # Flatten and count flags
    flag_counter = Counter()
    for flag_list in all_flags:
        if flag_list:
            flag_counter.update(flag_list)
    
    flag_distribution = dict(flag_counter)
    top_flags = [
        {"flag": flag, "count": count}
        for flag, count in flag_counter.most_common(10)
    ]
    
    return AnalyticsSummary(
        total_content_processed=total_processed,
        auto_approved=auto_approved,
        auto_rejected=auto_rejected,
        needs_review=needs_review,
        avg_safety_score=avg_safety,
        avg_quality_score=avg_quality,
        flag_distribution=flag_distribution,
        top_flags=top_flags
    )

@router.get("/policy-performance", response_model=List[PolicyPerformance])
async def get_policy_performance(db: AsyncSession = Depends(get_db)):
    """
    Get performance metrics for each policy.
    
    Shows how different policies perform in terms of:
    - Total content processed
    - Approval/rejection/review rates
    - Average scores
    """
    
    # Get all policies
    policies_result = await db.execute(select(Policy))
    policies = policies_result.scalars().all()
    
    performance_data = []
    
    for policy in policies:
        # Get moderation results for this policy
        results = await db.execute(
            select(ModerationResult).where(ModerationResult.policy_id == policy.id)
        )
        moderation_results = results.scalars().all()
        
        if not moderation_results:
            continue
        
        total = len(moderation_results)
        approved = sum(1 for r in moderation_results if r.action == "approved")
        rejected = sum(1 for r in moderation_results if r.action == "rejected")
        review = sum(1 for r in moderation_results if r.action == "needs_review")
        
        # Calculate average safety score
        safety_scores = [r.safety_score for r in moderation_results if r.safety_score is not None]
        avg_safety = sum(safety_scores) / len(safety_scores) if safety_scores else None
        
        performance_data.append(
            PolicyPerformance(
                policy_id=policy.id,
                policy_name=policy.name,
                total_processed=total,
                approval_rate=round(approved / total * 100, 2) if total > 0 else 0,
                rejection_rate=round(rejected / total * 100, 2) if total > 0 else 0,
                review_rate=round(review / total * 100, 2) if total > 0 else 0,
                avg_safety_score=round(avg_safety, 2) if avg_safety else None
            )
        )
    
    return performance_data

@router.get("/trends")
async def get_trends(
    period_days: int = 7,
    db: AsyncSession = Depends(get_db)
):
    """
    Get trend data for the specified period.
    
    - period_days: Number of days to look back (default: 7)
    
    Returns daily aggregated metrics.
    """
    # This is a simplified version - in production you'd use proper date aggregation
    
    # Get all moderation results
    results = await db.execute(
        select(ModerationResult).order_by(ModerationResult.created_at.desc())
    )
    moderation_results = results.scalars().all()
    
    # Group by date and calculate metrics
    daily_metrics: Dict[str, Dict[str, Any]] = {}
    
    for result in moderation_results:
        date_key = result.created_at.date().isoformat()
        
        if date_key not in daily_metrics:
            daily_metrics[date_key] = {
                "date": date_key,
                "total": 0,
                "approved": 0,
                "rejected": 0,
                "needs_review": 0,
                "safety_scores": []
            }
        
        daily_metrics[date_key]["total"] += 1
        
        if result.action == "approved":
            daily_metrics[date_key]["approved"] += 1
        elif result.action == "rejected":
            daily_metrics[date_key]["rejected"] += 1
        elif result.action == "needs_review":
            daily_metrics[date_key]["needs_review"] += 1
        
        if result.safety_score:
            daily_metrics[date_key]["safety_scores"].append(result.safety_score)
    
    # Calculate averages and format response
    trend_data = []
    for date_key, metrics in sorted(daily_metrics.items(), reverse=True)[:period_days]:
        avg_safety = (
            sum(metrics["safety_scores"]) / len(metrics["safety_scores"])
            if metrics["safety_scores"] else None
        )
        
        trend_data.append({
            "date": date_key,
            "total_processed": metrics["total"],
            "approved": metrics["approved"],
            "rejected": metrics["rejected"],
            "needs_review": metrics["needs_review"],
            "avg_safety_score": round(avg_safety, 2) if avg_safety else None
        })
    
    return {
        "period_days": period_days,
        "data": list(reversed(trend_data))
    }

@router.get("/content-distribution")
async def get_content_distribution(db: AsyncSession = Depends(get_db)):
    """
    Get distribution of content by status and other dimensions.
    """
    # Status distribution
    status_counts = {}
    for status in ["pending", "processing", "approved", "rejected", "needs_review"]:
        result = await db.execute(
            select(func.count(Content.id)).where(Content.status == status)
        )
        status_counts[status] = result.scalar() or 0
    
    # Action distribution from moderation results
    action_counts = {}
    for action in ["approved", "rejected", "needs_review"]:
        result = await db.execute(
            select(func.count(ModerationResult.id)).where(ModerationResult.action == action)
        )
        action_counts[action] = result.scalar() or 0
    
    return {
        "status_distribution": status_counts,
        "action_distribution": action_counts
    }