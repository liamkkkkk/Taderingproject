"""
FastAPI service for the tendering document generation system.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, List
import logging
import uuid

from core.coordinator import get_coordinator, TenderingCoordinator
from api.stream import sse_stream

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Tendering Multi-Agent System",
    description="基于Langchain的多智能体并行生成框架",
    version="1.0.0"
)

# Add CORS middleware
coordinator = get_coordinator()
cors_origins = coordinator.config.get("api", {}).get("cors_origins", ["*"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for request/response
class ProjectInfo(BaseModel):
    project_name: str
    description: str
    requirements: str
    tech_domain: Optional[str] = ""
    tech_requirements: Optional[str] = ""
    budget: Optional[str] = ""
    delivery: Optional[str] = ""
    evaluation_dimensions: Optional[str] = ""
    scoring: Optional[str] = ""
    contract_type: Optional[str] = ""
    special_requirements: Optional[str] = ""
    streaming: Optional[bool] = True


class SearchRequest(BaseModel):
    query: str
    top_k: Optional[int] = 5


class ComplianceRequest(BaseModel):
    content: str
    content_type: Optional[str] = "general"


class ControlRequest(BaseModel):
    action: str  # pause, resume, interrupt


# Store active generation sessions
active_sessions: Dict[str, Dict] = {}


@app.on_event("startup")
async def startup_event():
    """Initialize system on startup."""
    logger.info("Starting Tendering Multi-Agent System...")
    
    # Seed sample data
    await get_coordinator().seed_sample_data()
    
    logger.info("System started successfully")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Tendering Multi-Agent System",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    status = get_coordinator().get_system_status()
    return status


@app.get("/status")
async def get_status():
    """Get detailed system status."""
    coordinator = get_coordinator()
    return coordinator.get_system_status()


@app.post("/api/generate")
async def generate_document(
    project_info: ProjectInfo,
    background_tasks: BackgroundTasks
):
    """
    Generate a tendering document.
    
    If streaming is enabled, returns a session ID for SSE streaming.
    Otherwise, generates synchronously and returns results.
    """
    coordinator = get_coordinator()
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    
    # Store session info
    active_sessions[session_id] = {
        "project_info": project_info.dict(),
        "status": "pending",
        "created_at": str(get_coordinator().llm)
    }
    
    try:
        if project_info.streaming:
            # Start streaming generation
            result = await coordinator.generate_tendering_document(
                project_info.dict(),
                session_id=session_id
            )
            active_sessions[session_id]["status"] = "running"
            return result
        else:
            # Synchronous generation
            result = await coordinator.generate_tendering_document(
                project_info.dict()
            )
            active_sessions[session_id]["status"] = "completed"
            active_sessions[session_id]["result"] = result
            return result
            
    except Exception as e:
        logger.error(f"Error generating document: {e}")
        active_sessions[session_id]["status"] = "failed"
        active_sessions[session_id]["error"] = str(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stream/{session_id}")
async def stream_generation(session_id: str):
    """
    SSE endpoint for streaming generation progress.
    
    Client should connect to this endpoint after calling /api/generate
    with streaming=True.
    """
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = active_sessions[session_id]
    
    # Get coordinator and streaming agent
    coordinator = get_coordinator()
    streaming_agent = coordinator.streaming_controller.get_session(session_id)
    
    if not streaming_agent:
        raise HTTPException(status_code=404, detail="Streaming session not found")
    
    # Prepare tasks
    tasks = coordinator._prepare_tasks(session["project_info"])
    
    # Return SSE stream
    return sse_stream(
        streaming_agent=streaming_agent,
        orchestrator=coordinator.orchestrator,
        tasks=tasks,
        rag_handler=coordinator.rag_handler,
        mcp_connector=coordinator.mcp_connector
    )


@app.post("/api/control/{session_id}")
async def control_generation(
    session_id: str,
    control: ControlRequest
):
    """
    Control an active streaming generation session.
    
    Actions:
    - pause: Pause the generation process
    - resume: Resume the generation process
    - interrupt: Interrupt and stop the generation process
    """
    coordinator = get_coordinator()
    success = coordinator.streaming_controller.control_session(
        session_id,
        control.action
    )
    
    if not success:
        raise HTTPException(status_code=404, detail="Session not found or invalid action")
    
    return {
        "session_id": session_id,
        "action": control.action,
        "status": "success"
    }


@app.post("/api/search")
async def search_documents(request: SearchRequest):
    """
    Search for relevant documents using hybrid RAG.
    """
    coordinator = get_coordinator()
    
    try:
        results = await coordinator.search_documents(
            request.query,
            request.top_k
        )
        return {
            "query": request.query,
            "count": len(results),
            "results": results
        }
    except Exception as e:
        logger.error(f"Error searching documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/compliance")
async def check_compliance(request: ComplianceRequest):
    """
    Check content compliance using MCP.
    """
    coordinator = get_coordinator()
    
    try:
        result = await coordinator.check_compliance(
            request.content,
            request.content_type
        )
        return result
    except Exception as e:
        logger.error(f"Error checking compliance: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/sessions")
async def list_sessions():
    """List all active generation sessions."""
    sessions = []
    
    for session_id, session_data in active_sessions.items():
        session_info = {
            "session_id": session_id,
            "status": session_data.get("status"),
            "created_at": session_data.get("created_at")
        }
        sessions.append(session_info)
    
    return {"sessions": sessions}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """Get details of a specific session."""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return active_sessions[session_id]


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session."""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Remove from streaming controller
    coordinator = get_coordinator()
    coordinator.streaming_controller.remove_session(session_id)
    
    # Remove from active sessions
    del active_sessions[session_id]
    
    return {"message": "Session deleted successfully"}


@app.post("/api/data/seed")
async def seed_data():
    """
    Seed the databases with sample data.
    """
    coordinator = get_coordinator()
    
    try:
        result = await coordinator.seed_sample_data()
        return {
            "message": "Data seeded successfully",
            "details": result
        }
    except Exception as e:
        logger.error(f"Error seeding data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    
    config = get_coordinator().config.get("api", {})
    host = config.get("host", "0.0.0.0")
    port = config.get("port", 8000)
    
    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=True
    )
