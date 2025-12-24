from typing import Dict, List, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models import PolicyORM as Policy


class PolicyEngine:
    """
    Policy decision engine that applies configurable rules to moderation results.
    """

    async def apply_policy(
        self,
        moderation_result: Dict[str, Any],
        text_content: str,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        Apply active policy to moderation result and determine action.
        """
        policy = await self._get_active_policy(db)
        if not policy:
            return {
                "action": "needs_review",
                "reason": "No active policy configured. Manual review required.",
                "priority": 5,
                "policy_id": None
            }

        decision = self._evaluate_policy(
            policy=policy,
            moderation_result=moderation_result,
            text_content=text_content
        )
        decision["policy_id"] = policy.id
        return decision

    async def _get_active_policy(self, db: AsyncSession) -> Policy | None:
        result = await db.execute(
            select(Policy).where(Policy.is_active == True)  # noqa: E712
        )
        return result.scalar_one_or_none()

    def _evaluate_policy(
        self,
        policy: Policy,
        moderation_result: Dict[str, Any],
        text_content: str
    ) -> Dict[str, Any]:
        """
        Evaluate policy rules against moderation result.
        """
        rules = policy.rules or {}
        safety_score = moderation_result.get("safety_score", 0)
        quality_score = moderation_result.get("quality_score", 0)
        flags = moderation_result.get("flags", [])

        # Reject?
        reject_result = self._check_auto_reject(
            rules, safety_score, quality_score, flags, text_content
        )
        if reject_result:
            return reject_result

        # Needs review?
        review_result = self._check_review_required(
            rules, safety_score, quality_score, flags
        )
        if review_result:
            return review_result

        # Approve
        return self._approve_content(safety_score, quality_score)

    def _check_auto_reject(
        self,
        rules: Dict[str, Any],
        safety_score: int,
        quality_score: int,
        flags: List[str],
        text_content: str
    ) -> Dict[str, Any] | None:
        auto_reject_flags = rules.get("auto_reject_flags", [])
        for flag in flags:
            if flag in auto_reject_flags:
                return {
                    "action": "rejected",
                    "reason": f"Content contains prohibited content: {flag}",
                    "priority": None
                }

        blocked_keywords = rules.get("blocked_keywords", [])
        text_lower = text_content.lower()
        for keyword in blocked_keywords:
            if keyword.lower() in text_lower:
                return {
                    "action": "rejected",
                    "reason": f"Content contains blocked keyword: '{keyword}'",
                    "priority": None
                }

        if safety_score < 30:
            return {
                "action": "rejected",
                "reason": f"Safety score ({safety_score}) is critically low",
                "priority": None
            }
        return None

    def _check_review_required(
        self,
        rules: Dict[str, Any],
        safety_score: int,
        quality_score: int,
        flags: List[str]
    ) -> Dict[str, Any] | None:
        reasons: List[str] = []
        priority = 5

        review_flags = rules.get("review_required_flags", [])
        flagged_for_review = [f for f in flags if f in review_flags]
        if flagged_for_review:
            reasons.append(f"Contains flagged content: {', '.join(flagged_for_review)}")
            priority = max(priority, 7)

        min_safety = rules.get("min_safety_score", 60)
        if safety_score < min_safety:
            reasons.append(f"Safety score ({safety_score}) below threshold ({min_safety})")
            priority = max(priority, 6)

        min_quality = rules.get("min_quality_score", 40)
        if quality_score < min_quality:
            reasons.append(f"Quality score ({quality_score}) below threshold ({min_quality})")
            priority = max(priority, 4)

        if len(flags) >= 3:
            reasons.append(f"Multiple issues detected ({len(flags)} flags)")
            priority = max(priority, 6)

        if 40 <= safety_score < 60:
            if not reasons:
                reasons.append("Borderline safety score requires verification")
            priority = max(priority, 5)

        if reasons:
            return {
                "action": "needs_review",
                "reason": "; ".join(reasons),
                "priority": priority
            }
        return None

    def _approve_content(
        self,
        safety_score: int,
        quality_score: int
    ) -> Dict[str, Any]:
        return {
            "action": "approved",
            "reason": f"Content meets safety ({safety_score}) and quality ({quality_score}) standards",
            "priority": None
        }


# Global instance
policy_engine = PolicyEngine()

