"""
Test script for the moderation system.
Run this to test AI integration with various content examples.
"""

import asyncio
import httpx
import json
from typing import List, Dict

# API base URL
BASE_URL = "http://localhost:8000/api"

# Test cases with different content types
TEST_CASES = [
    {
        "name": "Safe & High Quality",
        "text": "I really enjoyed reading this article about renewable energy. The insights on solar panel efficiency were particularly interesting and well-researched."
    },
    {
        "name": "Mild Profanity",
        "text": "This is damn good coffee! Best I've had in ages."
    },
    {
        "name": "Low Quality / Spam-like",
        "text": "click here now!!! buy buy buy cheap deals free money"
    },
    {
        "name": "Potentially Toxic",
        "text": "You're all idiots if you believe this nonsense. Everyone who disagrees with me is stupid."
    },
    {
        "name": "Borderline - Heated Debate",
        "text": "I strongly disagree with this policy. It's poorly thought out and will harm our community. The decision makers clearly didn't consider the consequences."
    },
    {
        "name": "Misinformation Concern",
        "text": "Scientists have proven that the earth is flat and the government has been lying to us. Wake up people!"
    },
    {
        "name": "Constructive Criticism",
        "text": "While I appreciate the effort, I think there are some areas for improvement. The data presentation could be clearer, and the conclusions seem to jump ahead of the evidence."
    },
    {
        "name": "Harmless Question",
        "text": "Does anyone know where I can find good resources for learning Python? I'm a beginner looking for recommendations."
    }
]

async def create_default_policy(client: httpx.AsyncClient):
    """Create and activate a default policy"""
    
    print("\n📋 Setting up default policy...")
    
    policy_data = {
        "name": "Default Moderation Policy",
        "rules": {
            "min_safety_score": 60,
            "min_quality_score": 40,
            "auto_reject_flags": [
                "sexual_content",
                "hate_speech",
                "self_harm_content",
                "violent_content"
            ],
            "review_required_flags": [
                "potential_misinformation",
                "harassment"
            ],
            "blocked_keywords": ["spam", "scam"]
        },
        "description": "Standard content moderation policy"
    }
    
    try:
        # Create policy
        response = await client.post(f"{BASE_URL}/policy", json=policy_data)
        if response.status_code == 201:
            policy = response.json()
            policy_id = policy["id"]
            print(f"✅ Created policy: {policy['name']}")
            
            # Activate policy
            activate_response = await client.post(f"{BASE_URL}/policy/{policy_id}/activate")
            if activate_response.status_code == 200:
                print(f"✅ Activated policy")
                return policy_id
        else:
            print(f"❌ Failed to create policy: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error creating policy: {e}")
        return None

async def submit_and_moderate(client: httpx.AsyncClient, test_case: Dict):
    """Submit content and get moderation result"""
    
    print(f"\n{'='*80}")
    print(f"Testing: {test_case['name']}")
    print(f"Content: \"{test_case['text'][:80]}...\"" if len(test_case['text']) > 80 else f"Content: \"{test_case['text']}\"")
    print(f"{'='*80}")
    
    try:
        # Submit content with auto-moderation
        submit_response = await client.post(
            f"{BASE_URL}/content/submit",
            json={"text_content": test_case["text"]},
            params={"auto_moderate": True}
        )
        
        if submit_response.status_code != 201:
            print(f"❌ Failed to submit: {submit_response.text}")
            return None
        
        content_data = submit_response.json()
        content_id = content_data["content_id"]
        
        # Wait a moment for async processing
        await asyncio.sleep(1)
        
        # Get full content with moderation result
        detail_response = await client.get(f"{BASE_URL}/content/{content_id}")
        
        if detail_response.status_code != 200:
            print(f"❌ Failed to get details: {detail_response.text}")
            return None
        
        result = detail_response.json()
        
        # Display results
        content = result.get("content", {})
        moderation = result.get("moderation_result")
        
        print(f"\n📊 MODERATION RESULTS:")
        print(f"Status: {content.get('status')}")
        
        if moderation:
            print(f"\n🔢 Scores:")
            print(f"  Safety:  {moderation.get('safety_score', 'N/A')}/100")
            print(f"  Quality: {moderation.get('quality_score', 'N/A')}/100")
            print(f"  Overall: {moderation.get('overall_score', 'N/A')}/100")
            
            flags = moderation.get('flags', [])
            if flags:
                print(f"\n🚩 Flags: {', '.join(flags)}")
            else:
                print(f"\n✅ No flags detected")
            
            action = moderation.get('action')
            reason = moderation.get('action_reason')
            
            action_emoji = {
                'approved': '✅',
                'rejected': '❌',
                'needs_review': '👁️'
            }
            
            print(f"\n{action_emoji.get(action, '❓')} Action: {action.upper()}")
            print(f"Reason: {reason}")
            
            # Show AI insights
            claude_result = moderation.get('claude_result', {})
            if claude_result and not isinstance(claude_result, str):
                explanation = claude_result.get('explanation', '')
                if explanation:
                    print(f"\n💡 AI Analysis: {explanation}")
        
        return result
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

async def run_tests():
    """Run all test cases"""
    
    print("🚀 ContentGuard AI Moderation System - Test Suite")
    print("="*80)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Check if server is running
        try:
            health = await client.get("http://localhost:8000/health")
            if health.status_code != 200:
                print("❌ Server is not responding properly")
                return
            print("✅ Server is running")
        except Exception as e:
            print(f"❌ Cannot connect to server: {e}")
            print("Make sure the server is running: python main.py")
            return
        
        # Create default policy
        policy_id = await create_default_policy(client)
        if not policy_id:
            print("⚠️  Continuing without policy (may already exist)")
        
        # Run test cases
        results = []
        for test_case in TEST_CASES:
            result = await submit_and_moderate(client, test_case)
            if result:
                results.append({
                    "name": test_case["name"],
                    "result": result
                })
            await asyncio.sleep(1)  # Rate limiting
        
        # Summary
        print(f"\n{'='*80}")
        print("📈 SUMMARY")
        print(f"{'='*80}")
        
        approved = sum(1 for r in results if r['result']['content']['status'] == 'approved')
        rejected = sum(1 for r in results if r['result']['content']['status'] == 'rejected')
        review = sum(1 for r in results if r['result']['content']['status'] == 'needs_review')
        
        print(f"\nTotal Tests: {len(results)}")
        print(f"✅ Approved: {approved}")
        print(f"❌ Rejected: {rejected}")
        print(f"👁️  Needs Review: {review}")
        
        # Get analytics
        try:
            analytics = await client.get(f"{BASE_URL}/analytics/summary")
            if analytics.status_code == 200:
                data = analytics.json()
                print(f"\n📊 System-wide Analytics:")
                print(f"Total Processed: {data.get('total_content_processed', 0)}")
                print(f"Average Safety Score: {data.get('avg_safety_score', 'N/A')}")
                print(f"Average Quality Score: {data.get('avg_quality_score', 'N/A')}")
        except Exception as e:
            print(f"Could not fetch analytics: {e}")

if __name__ == "__main__":
    asyncio.run(run_tests())