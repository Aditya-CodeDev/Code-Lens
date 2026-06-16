from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.database import Base, engine
from app.api import auth, repositories, chat, dashboard, settings

# Initialize database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="CodeLens API",
    description="Backend API for CodeLens - Repository Analyzer and AI Assistant",
    version="1.0.0"
)

# CORS middleware configuration
# React app defaults to localhost:5173 (Vite default)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth.router, prefix="/api")
app.include_router(repositories.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(settings.router, prefix="/api")

@app.get("/")
def health_check():
    return {"status": "healthy", "service": "CodeLens API"}
