from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.api.routes import chat, chat_stream, documents, webhooks

app = FastAPI(
    title="AI Support Agent API",
    description="Backend API for the AI Support Agent dashboard and chat widget",
    version="1.0.0"
)

# ── Register API routers ──
app.include_router(chat.router)
app.include_router(chat_stream.router)
app.include_router(documents.router)
app.include_router(webhooks.router)

# CORS setup for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok", "service": "ai-support-agent-api"}

@app.get("/")
def read_root():
    return {"message": "Welcome to the AI Support Agent API. Go to /docs for the Swagger UI."}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
