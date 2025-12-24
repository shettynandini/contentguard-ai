# ContentGuard AI - Content Moderation System

An AI-powered content moderation platform that combines multiple AI models with a flexible policy engine to automatically moderate, analyze, and manage user-generated content.

## 🎯 Overview

ContentGuard AI demonstrates production-ready content moderation capabilities by:
- **Multi-model AI analysis** using OpenAI and Claude for comprehensive content evaluation
- **Flexible policy engine** with configurable rules and thresholds
- **Human review workflow** for borderline cases
- **Analytics & metrics** for policy performance tracking
- **RESTful API** with auto-generated documentation

Built to showcase the technical and product skills needed for a Principal PM role at Microsoft's Copilot Discover team.

## 🏗️ Architecture

```
┌─────────────┐
│   Content   │
│  Submission │
└──────┬──────┘
       │
       ▼
┌─────────────────────────┐
│  Moderation Service     │
│                         │
│  ┌──────────────────┐  │
│  │ OpenAI           │  │──┐
│  │ (Safety Check)   │  │  │
│  └──────────────────┘  │  │
│                         │  │ Parallel
│  ┌──────────────────┐  │  │ Processing
│  │ Claude           │  │  │
│  │ (Nuanced Analysis)│ │──┘
│  └──────────────────┘  │
│                         │
│  Score Fusion Engine    │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│   Policy Engine         │
│                         │
│  • Apply Rules          │
│  • Determine Action     │
│  • Calculate Priority   │
└────────┬────────────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌────────┐ ┌──────────┐
│Approve │ │  Review  │
│/Reject │ │  Queue   │
└────────┘ └──────────┘
```

## ✨ Key Features

### 1. AI-Powered Moderation
- **OpenAI Moderation API**: Fast, specialized safety checking (11 categories)
- **Claude Analysis**: Context-aware content quality and nuance detection
- **Score Fusion**: Intelligent combination of multiple AI signals

### 2. Policy Management
- Configurable safety/quality thresholds
- Auto-reject and review-required flags
- Keyword blocklists
- A/B testing support
- Policy versioning

### 3. Review Workflow
- Priority-based queue for human reviewers
- Bulk moderation capabilities
- Appeal process (planned)
- Audit trail

### 4. Analytics Dashboard
- Real-time metrics
- Policy performance comparison
- Flag distribution
- Trend analysis
- False positive/negative tracking

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL 14+
- OpenAI API key (Moderation API is free!)
- Anthropic API key (Claude - free tier available)

### Installation

```bash
# 1. Clone and setup
git clone <your-repo>
cd contentguard-ai

# 2. Start database
docker-compose up -d

# 3. Install dependencies
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your API keys

# 5. Run server
cd backend
python main.py
```

**That's it!** Visit http://localhost:8000/docs

### Quick Test

```bash
# Verify API keys work
python quick_test.py

# Run full test suite
python test_moderation.py
```

## 📖 Documentation

- **[QUICKSTART.md](QUICKSTART.md)** - Get running in 5 minutes
- **[SETUP.md](SETUP.md)** - Detailed installation guide
- **[AI_INTEGRATION.md](AI_INTEGRATION.md)** - AI setup and customization
- **API Docs** - http://localhost:8000/docs (auto-generated)

## 🎓 Learning Outcomes

This project demonstrates:

### Product Management Skills
- **Policy Design**: Configurable rules that balance safety with user experience
- **Metrics Definition**: Actionable KPIs for content moderation effectiveness
- **Stakeholder Management**: Multi-persona interfaces (content ops, reviewers, admins)
- **Trade-off Analysis**: Safety vs. false positives, automation vs. human review

### Technical Skills
- **AI Integration**: Multi-model orchestration and result fusion
- **System Design**: Scalable, maintainable architecture
- **API Design**: RESTful, self-documenting, developer-friendly
- **Data Modeling**: Efficient PostgreSQL schema for content workflows

### Domain Knowledge
- **Trust & Safety**: Content moderation best practices
- **Policy Development**: Rule-based + AI-driven decision making
- **Quality Metrics**: Accuracy, precision, recall in moderation context

## 📊 Example Usage

### Create a Policy

```python
POST /api/policy
{
  "name": "Strict Safety Policy",
  "rules": {
    "min_safety_score": 70,
    "min_quality_score": 50,
    "auto_reject_flags": ["hate_speech", "violent_content"],
    "review_required_flags": ["potential_misinformation"],
    "blocked_keywords": ["spam"]
  }
}
```

### Submit Content

```python
POST /api/content/submit?auto_moderate=true
{
  "text_content": "Your content here..."
}
```

### Get Analytics

```python
GET /api/analytics/summary
{
  "total_content_processed": 1250,
  "auto_approved": 980,
  "auto_rejected": 120,
  "needs_review": 150,
  "avg_safety_score": 78.5,
  "flag_distribution": {
    "profanity": 45,
    "low_quality": 32
  }
}
```

## 🔧 Tech Stack

**Backend**
- FastAPI (Python async web framework)
- SQLAlchemy (ORM with async support)
- PostgreSQL (Primary database)
- Pydantic (Data validation)

**AI/ML**
- OpenAI API (Moderation endpoint)
- Anthropic Claude API (Content analysis)

**DevOps**
- Docker & Docker Compose
- uvicorn (ASGI server)

## 📈 Roadmap

### Phase 1: Core Moderation ✅
- [x] Multi-AI moderation service
- [x] Policy engine
- [x] Review queue
- [x] Analytics

### Phase 2: Personalization Engine (Next)
- [ ] Content ranking algorithms
- [ ] User preference learning
- [ ] A/B testing framework
- [ ] Recommendation system

### Phase 3: Advanced Features
- [ ] Image/video moderation
- [ ] Multi-language support
- [ ] Real-time monitoring dashboard
- [ ] Advanced ML models

## 🤝 Contributing

This is a portfolio project, but feedback is welcome! Feel free to:
- Open issues for bugs or suggestions
- Fork and experiment
- Share ideas for improvements

## 📝 License

MIT License - feel free to use this for learning or as a starting point for your own projects.

## 🎯 Project Goals

Built to demonstrate:
1. **End-to-end product thinking** - From requirements to implementation
2. **AI/ML integration** - Practical use of modern AI APIs
3. **System design** - Scalable, maintainable architecture
4. **Data-driven decisions** - Metrics and analytics for optimization
5. **Cross-functional collaboration** - Clear interfaces for different stakeholders

## 📧 Contact

Built by [Your Name] as a portfolio project for Principal PM positions.

[GitHub](your-github) | [LinkedIn](your-linkedin) | [Portfolio](your-site)

---

**⭐ If you find this helpful, please star the repo!**