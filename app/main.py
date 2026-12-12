from contextlib import asynccontextmanager
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, AIMessage
from app.graph import build_graph
from app.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.graph, app.state.tool_names = await build_graph()
        app.state.startup_error = None
    except Exception as exc:
        app.state.graph = None
        app.state.tool_names = []
        app.state.startup_error = str(exc)
    yield

app = FastAPI(title="RWA Agent Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to dashboard origin outside local development.
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    conversation_id: str | None = None
    user_id: str | None = None
    portfolio_id: str | None = None

class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    tools_available: list[str]
    status: str = "completed"

def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(x.get("text", x)) if isinstance(x, dict) else str(x) for x in content)
    return str(content)

@app.get("/health")
async def health():
    ready = app.state.graph is not None
    return {"status": "UP" if ready else "DEGRADED",
            "graph_ready": ready,
            "mcp_tools": app.state.tool_names,
            "startup_error": app.state.startup_error}

@app.get("/tools")
async def tools():
    return {"tools": app.state.tool_names}

@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if app.state.graph is None:
        raise HTTPException(status_code=503, detail=f"Agent not ready: {app.state.startup_error}")
    conversation_id = request.conversation_id or str(uuid4())
    prompt = request.message
    if request.portfolio_id and request.portfolio_id not in prompt:
        prompt += f"\nContext portfolio_id: {request.portfolio_id}"
    try:
        result = await app.state.graph.ainvoke(
            {"messages": [HumanMessage(content=prompt)]},
            config={"recursion_limit": 2 * settings.max_tool_iterations + 4},
        )
        final = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage)), None)
        if final is None:
            raise RuntimeError("The orchestrator did not return a final assistant message.")
        return ChatResponse(
            conversation_id=conversation_id,
            answer=message_text(final.content),
            tools_available=app.state.tool_names,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Orchestration failed: {type(exc).__name__}: {exc}")
