"""
SSE streaming endpoint for real-time generation updates.
"""

from fastapi.responses import StreamingResponse
from typing import Dict
import logging

logger = logging.getLogger(__name__)


async def sse_stream(
    streaming_agent,
    orchestrator,
    tasks,
    rag_handler,
    mcp_connector
) -> StreamingResponse:
    """
    Create SSE streaming response for document generation.
    
    Args:
        streaming_agent: StreamingAgent instance
        orchestrator: MultiAgentOrchestrator instance
        tasks: List of tasks to execute
        rag_handler: RAGHandler instance
        mcp_connector: MCPConnector instance
        
    Returns:
        StreamingResponse with SSE events
    """
    
    async def event_generator():
        """Generator function for SSE events."""
        try:
            # Generate document with streaming updates
            async for event in streaming_agent.generate_document(
                orchestrator=orchestrator,
                tasks=tasks,
                rag_handler=rag_handler,
                mcp_connector=mcp_connector
            ):
                # Format as SSE and yield
                yield streaming_agent._format_sse(event)
                
        except Exception as e:
            logger.error(f"Error in SSE stream: {e}")
            error_event = {
                "event": "error",
                "data": {
                    "error": str(e),
                    "message": "流式传输出错"
                }
            }
            yield f"event: error\ndata: {error_event['data']}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
