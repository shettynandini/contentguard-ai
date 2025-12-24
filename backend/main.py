from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
from dotenv import load_dotenv
import os

# Import routers (we'll create these next)
from routers import content, policy, review, analytics

# Import database (we'll create this)
from database import init_db, close_db
from fastapi.routing import APIRoute

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize database connection
    print("🚀 Starting ContentGuard AI Moderation System...")
    # Load .env so API keys like OPENAI_API_KEY / ANTHROPIC_API_KEY are available
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️ OPENAI_API_KEY is not set. OpenAI moderation will not run.")
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("⚠️ ANTHROPIC_API_KEY is not set. Claude analysis will not run.")
    await init_db()
    print("✅ Database connected")
    # Debug: list all routes
    try:
        route_list = []
        for route in app.routes:
            if isinstance(route, APIRoute):
                methods = ",".join(sorted(route.methods))
                route_list.append(f"{methods} {route.path}")
        print("🧭 Registered routes:")
        for r in sorted(route_list):
            print(f"   - {r}")
    except Exception as e:
        print(f"⚠️ Failed to list routes: {e}")
    yield
    # Shutdown: Close database connection
    print("🛑 Shutting down...")
    await close_db()

# Initialize FastAPI app
app = FastAPI(
    title="ContentGuard AI - Moderation System",
    description="AI-powered content moderation with policy engine and review workflow",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware (for React frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # Vite/React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/")
async def root():
    return {
        "service": "ContentGuard AI Moderation System",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Include routers
app.include_router(content.router, prefix="/api/content", tags=["Content"])
app.include_router(policy.router, prefix="/api/policy", tags=["Policy"])
app.include_router(review.router, prefix="/api/review", tags=["Review"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False  # Set to True for local dev hot-reload; may fail in restricted envs
    )