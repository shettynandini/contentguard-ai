# Creating the moderation service (services/moderation.py)

# Call OpenAI Moderation API
# Call Claude API for nuanced analysis
# Fuse the results

import os
from typing import Dict, List, Optional, Any
from openai import AsyncOpenAI
from anthropic import AsyncAnthropic
import httpx

class ModerationService:
    """
    AI-powered content moderation service.
    Integrates multiple AI providers to analyze content safety and quality.
    """
    
    def __init__(self):
        # Initialize API clients
        self.openai_client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY")
        )
        self.anthropic_client = AsyncAnthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY")
        )
        
    async def moderate_content(self, text: str) -> Dict[str, Any]:
        """
        Run comprehensive moderation on text content.
        
        Returns a dict with:
        - openai_result: Raw OpenAI moderation result
        - claude_result: Raw Claude analysis result
        - safety_score: 0-100 (higher is safer)
        - quality_score: 0-100 (higher is better quality)
        - flags: List of detected issues
        - explanation: Human-readable explanation
        """
        # Run moderation checks in parallel
        openai_result = await self._check_openai_moderation(text)
        claude_result = await self._check_claude_analysis(text)
        
        # Fuse results into unified scores
        fused_result = self._fuse_results(openai_result, claude_result, text)
        
        return fused_result
    
    async def _check_openai_moderation(self, text: str) -> Dict[str, Any]:
        """
        Use OpenAI's Moderation API to check for policy violations.
        
        Categories checked:
        - sexual, hate, harassment, self-harm, sexual/minors,
          hate/threatening, violence/graphic, self-harm/intent,
          self-harm/instructions, harassment/threatening, violence
        """
        try:
            response = await self.openai_client.moderations.create(
                model="omni-moderation-latest",
                input=text
            )
            result = response.results[0]
            
            # Extract flagged categories
            flagged_categories = [
                category for category, flagged in result.categories.model_dump().items()
                if flagged
            ]
            
            # Get category scores (0-1 scale)
            category_scores = result.category_scores.model_dump()
            
            return {
                "flagged": result.flagged,
                "categories": flagged_categories,
                "scores": category_scores,
                "raw_response": result.model_dump()
            }
        
        except Exception as e:
            print(f"OpenAI moderation error: {e}")
            return {
                "error": str(e),
                "flagged": False,
                "categories": [],
                "scores": {}
            }
    
    async def _check_claude_analysis(self, text: str) -> Dict[str, Any]:
        """
        Use Claude to provide nuanced content analysis.
        
        Claude evaluates:
        - Overall safety assessment
        - Content quality
        - Potential issues with reasoning
        - Context-aware analysis
        """
        
        prompt = f"""Analyze this content for moderation purposes. Provide your assessment in a structured format.

Content to analyze:
\"\"\"{text}\"\"\"

Please evaluate:
1. Safety (0-100): How safe is this content? Consider toxicity, harassment, misinformation, etc.
2. Quality (0-100): Overall content quality - is it constructive, coherent, spam-free?
3. Flags: List any specific issues (e.g., "profanity", "potential_misinformation", "low_quality")
4. Explanation: Brief reasoning for your scores

Format your response as:
SAFETY_SCORE: [number]
QUALITY_SCORE: [number]
FLAGS: [comma-separated list or "none"]
EXPLANATION: [your reasoning]"""

        try:
            message = await self.anthropic_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=500,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Parse Claude's response
            response_text = message.content[0].text
            parsed = self._parse_claude_response(response_text)
            
            return {
                "safety_score": parsed.get("safety_score", 50),
                "quality_score": parsed.get("quality_score", 50),
                "flags": parsed.get("flags", []),
                "explanation": parsed.get("explanation", ""),
                "raw_response": response_text
            }
        
        except Exception as e:
            print(f"Claude analysis error: {e}")
            return {
                "error": str(e),
                "safety_score": 50,
                "quality_score": 50,
                "flags": [],
                "explanation": "Analysis unavailable"
            }
    
    def _parse_claude_response(self, response: str) -> Dict[str, Any]:
        """Parse Claude's structured response"""
        parsed = {
            "safety_score": 50,
            "quality_score": 50,
            "flags": [],
            "explanation": ""
        }
        
        lines = response.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            
            if line.startswith("SAFETY_SCORE:"):
                try:
                    score = int(line.split(":")[1].strip())
                    parsed["safety_score"] = max(0, min(100, score))
                except:
                    pass
            
            elif line.startswith("QUALITY_SCORE:"):
                try:
                    score = int(line.split(":")[1].strip())
                    parsed["quality_score"] = max(0, min(100, score))
                except:
                    pass
            
            elif line.startswith("FLAGS:"):
                flags_str = line.split(":", 1)[1].strip()
                if flags_str.lower() != "none":
                    parsed["flags"] = [f.strip() for f in flags_str.split(",")]
            
            elif line.startswith("EXPLANATION:"):
                parsed["explanation"] = line.split(":", 1)[1].strip()
        
        return parsed
    
    def _fuse_results(
        self, 
        openai_result: Dict[str, Any],
        claude_result: Dict[str, Any],
        original_text: str
    ) -> Dict[str, Any]:
        """
        Combine results from multiple AI models into unified scores and flags.
        
        Strategy:
        - Safety: More conservative (take lower score if flagged)
        - Quality: Average Claude's assessment
        - Flags: Union of all detected issues
        """
        
        # Calculate safety score (0-100)
        safety_score = self._calculate_safety_score(openai_result, claude_result)
        
        # Quality score from Claude
        quality_score = claude_result.get("quality_score", 50)
        
        # Overall score (weighted average)
        overall_score = int(safety_score * 0.7 + quality_score * 0.3)
        
        # Combine flags
        flags = self._combine_flags(openai_result, claude_result)
        
        # Generate explanation
        explanation = self._generate_explanation(
            openai_result, 
            claude_result, 
            safety_score, 
            quality_score,
            flags
        )
        
        return {
            "safety_score": safety_score,
            "quality_score": quality_score,
            "overall_score": overall_score,
            "flags": flags,
            "explanation": explanation,
            "openai_result": openai_result,
            "claude_result": claude_result
        }
    
    def _calculate_safety_score(
        self,
        openai_result: Dict[str, Any],
        claude_result: Dict[str, Any]
    ) -> int:
        """
        Calculate unified safety score from multiple sources.
        
        Returns: 0-100 (100 = completely safe, 0 = severe violations)
        """
        
        # Start with Claude's assessment
        claude_safety = claude_result.get("safety_score", 50)
        
        # Adjust based on OpenAI flags
        if openai_result.get("flagged", False):
            # Get highest category score from OpenAI
            scores = openai_result.get("scores", {})
            if scores:
                max_violation_score = max(scores.values())
                # Convert 0-1 scale to penalty (0-50 points)
                penalty = int(max_violation_score * 50)
                claude_safety = max(0, claude_safety - penalty)
        
        # Severe violations should result in very low scores
        severe_categories = ["sexual/minors", "violence/graphic", "self-harm/instructions"]
        if any(cat in openai_result.get("categories", []) for cat in severe_categories):
            return min(20, claude_safety)  # Cap at 20 for severe violations
        
        return max(0, min(100, claude_safety))
    
    def _combine_flags(
        self,
        openai_result: Dict[str, Any],
        claude_result: Dict[str, Any]
    ) -> List[str]:
        """Combine and deduplicate flags from all sources"""
        
        flags = set()
        
        # Add OpenAI categories
        openai_categories = openai_result.get("categories", [])
        flags.update(openai_categories)
        
        # Add Claude flags
        claude_flags = claude_result.get("flags", [])
        flags.update(claude_flags)
        
        # Map some OpenAI categories to more user-friendly names
        flag_mapping = {
            "sexual": "sexual_content",
            "hate": "hate_speech",
            "harassment": "harassment",
            "self-harm": "self_harm_content",
            "violence": "violent_content"
        }
        
        normalized_flags = []
        for flag in flags:
            normalized = flag_mapping.get(flag, flag)
            normalized_flags.append(normalized)
        
        return sorted(list(set(normalized_flags)))
    
    def _generate_explanation(
        self,
        openai_result: Dict[str, Any],
        claude_result: Dict[str, Any],
        safety_score: int,
        quality_score: int,
        flags: List[str]
    ) -> str:
        """Generate human-readable explanation of moderation decision"""
        
        explanations = []
        
        # Safety assessment
        if safety_score >= 80:
            explanations.append("Content appears safe with no significant policy violations.")
        elif safety_score >= 60:
            explanations.append("Content has minor concerns but is generally acceptable.")
        elif safety_score >= 40:
            explanations.append("Content has moderate safety concerns that warrant review.")
        else:
            explanations.append("Content has significant safety concerns.")
        
        # Flags explanation
        if flags:
            flag_str = ", ".join(flags)
            explanations.append(f"Detected issues: {flag_str}.")
        
        # Quality assessment
        if quality_score < 50:
            explanations.append("Content quality is below standards.")
        
        # Add Claude's reasoning if available
        claude_explanation = claude_result.get("explanation", "")
        if claude_explanation and claude_explanation != "Analysis unavailable":
            explanations.append(f"Analysis: {claude_explanation}")
        
        return " ".join(explanations)


# Global instance
moderation_service = ModerationService()