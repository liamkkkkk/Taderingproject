"""
Streaming Agent: SSE-based real-time output with interactive control.
"""

import asyncio
import json
from typing import AsyncIterator, Dict, Optional, Callable
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class StreamingAgent:
    """
    Streaming agent that provides real-time updates via SSE (Server-Sent Events).
    Supports interactive control (pause, resume, interrupt).
    """
    
    def __init__(self, config: Dict):
        """
        Initialize streaming agent.
        
        Args:
            config: Streaming configuration
        """
        self.config = config
        self.enabled = config.get("enabled", True)
        self.heartbeat_interval = config.get("heartbeat_interval", 15)
        self.buffer_size = config.get("buffer_size", 1024)
        
        # Control flags
        self.paused = False
        self.interrupted = False
        self._stop_event = asyncio.Event()
        
        logger.info("StreamingAgent initialized")
    
    async def generate_document(
        self,
        orchestrator,
        tasks: list,
        rag_handler,
        mcp_connector,
        progress_callback: Optional[Callable] = None
    ) -> AsyncIterator[Dict]:
        """
        Generate document with streaming updates.
        
        Args:
            orchestrator: MultiAgentOrchestrator instance
            tasks: List of tasks to execute
            rag_handler: RAGHandler instance
            mcp_connector: MCPConnector instance
            progress_callback: Optional callback for progress updates
            
        Yields:
            Streaming update events
        """
        self._stop_event.clear()
        self.paused = False
        self.interrupted = False
        
        # Send start event
        yield await self._create_event("generation_started", {
            "timestamp": datetime.now().isoformat(),
            "task_count": len(tasks),
            "message": "开始生成招标文件..."
        })
        
        try:
            total_tasks = len(tasks)
            completed_tasks = 0
            
            for i, task in enumerate(tasks):
                # Check if interrupted
                if self.interrupted:
                    yield await self._create_event("generation_interrupted", {
                        "message": "生成过程已中断",
                        "completed": completed_tasks,
                        "total": total_tasks
                    })
                    break
                
                # Wait if paused
                while self.paused:
                    await asyncio.sleep(0.1)
                    if self.interrupted:
                        break
                
                if self.interrupted:
                    continue
                
                chapter_name = task["agent"]
                chapter_description = self._get_chapter_description(chapter_name)
                
                # Send chapter start event
                yield await self._create_event("chapter_started", {
                    "chapter": chapter_name,
                    "description": chapter_description,
                    "index": i + 1,
                    "total": total_tasks,
                    "message": f"开始生成 {chapter_description}..."
                })
                
                # Retrieve relevant context
                if rag_handler:
                    yield await self._create_event("rag_retrieving", {
                        "chapter": chapter_name,
                        "message": "正在检索相关历史文档..."
                    })
                    
                    query = self._build_retrieval_query(task["inputs"])
                    retrieved_docs = await rag_handler.retrieve(query, top_k=5)
                    
                    task["inputs"]["context"] = rag_handler.format_context(retrieved_docs)
                    
                    yield await self._create_event("rag_retrieved", {
                        "chapter": chapter_name,
                        "count": len(retrieved_docs),
                        "message": f"检索到 {len(retrieved_docs)} 条相关文档"
                    })
                
                # Define progress callback
                async def on_progress(update: Dict):
                    if progress_callback:
                        await progress_callback(update)
                    
                    yield await self._create_event("agent_progress", {
                        **update,
                        "chapter": chapter_name,
                        "timestamp": datetime.now().isoformat()
                    })
                
                # Execute agent
                result = await orchestrator.agents[task["agent"]].execute(
                    task["inputs"],
                    on_progress
                )
                
                # Check compliance if enabled
                if mcp_connector and result.get("success"):
                    yield await self._create_event("mcp_checking", {
                        "chapter": chapter_name,
                        "message": "正在进行合规性校验..."
                    })
                    
                    compliance_result = await mcp_connector.check_compliance(
                        result["content"],
                        content_type=chapter_name
                    )
                    
                    result["compliance"] = compliance_result
                    
                    yield await self._create_event("mcp_checked", {
                        "chapter": chapter_name,
                        "compliant": compliance_result.get("compliant", True),
                        "summary": compliance_result.get("summary", ""),
                        "message": "合规性校验完成"
                    })
                
                # Send chapter completed event
                if result.get("success"):
                    completed_tasks += 1
                    yield await self._create_event("chapter_completed", {
                        "chapter": chapter_name,
                        "execution_time": result.get("execution_time", 0),
                        "index": i + 1,
                        "total": total_tasks,
                        "completed": completed_tasks,
                        "message": f"{chapter_description} 生成完成！"
                    })
                else:
                    yield await self._create_event("chapter_failed", {
                        "chapter": chapter_name,
                        "error": result.get("error", "Unknown error"),
                        "message": f"{chapter_description} 生成失败"
                    })
            
            # Send completion event
            yield await self._create_event("generation_completed", {
                "total": total_tasks,
                "completed": completed_tasks,
                "success": completed_tasks == total_tasks,
                "message": "所有章节生成完成！"
            })
            
        except Exception as e:
            logger.error(f"Error during streaming generation: {e}")
            yield await self._create_event("generation_error", {
                "error": str(e),
                "message": f"生成过程出错: {str(e)}"
            })
    
    async def stream_with_heartbeat(
        self,
        generator: AsyncIterator[Dict]
    ) -> AsyncIterator[str]:
        """
        Wrap generator with heartbeat messages.
        
        Args:
            generator: Event generator
            
        Yields:
            SSE-formatted messages
        """
        heartbeat_task = asyncio.create_task(self._heartbeat_generator())
        
        try:
            async for event in generator:
                # Send event
                yield self._format_sse(event)
                
                # Cancel heartbeat temporarily
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass
                
                # Restart heartbeat
                heartbeat_task = asyncio.create_task(self._heartbeat_generator())
                
        finally:
            heartbeat_task.cancel()
    
    async def _heartbeat_generator(self) -> AsyncIterator[Dict]:
        """Generate heartbeat events."""
        while not self._stop_event.is_set():
            await asyncio.sleep(self.heartbeat_interval)
            yield await self._create_event("heartbeat", {
                "timestamp": datetime.now().isoformat()
            })
    
    async def _create_event(self, event_type: str, data: Dict) -> Dict:
        """
        Create a streaming event.
        
        Args:
            event_type: Type of event
            data: Event data
            
        Returns:
            Event dictionary
        """
        return {
            "event": event_type,
            "data": data,
            "timestamp": datetime.now().isoformat()
        }
    
    def _format_sse(self, event: Dict) -> str:
        """
        Format event as SSE message.
        
        Args:
            event: Event dictionary
            
        Returns:
            SSE-formatted string
        """
        event_line = f"event: {event['event']}"
        data_line = f"data: {json.dumps(event, ensure_ascii=False)}"
        return f"{event_line}\n{data_line}\n\n"
    
    def _get_chapter_description(self, chapter_name: str) -> str:
        """Get human-readable chapter description."""
        descriptions = {
            "project_background": "项目背景与需求分析",
            "technical_requirements": "技术规格要求",
            "business_terms": "商务条款",
            "evaluation_criteria": "评标标准",
            "contract_terms": "合同条款"
        }
        return descriptions.get(chapter_name, chapter_name)
    
    def _build_retrieval_query(self, inputs: Dict) -> str:
        """Build retrieval query from inputs."""
        query_parts = []
        
        # Extract key fields
        for key in ["project_name", "tech_domain", "contract_type"]:
            if key in inputs:
                query_parts.append(inputs[key])
        
        # Extract from requirements
        if "requirements" in inputs:
            query_parts.append(str(inputs["requirements"])[:200])
        
        return " ".join(query_parts)
    
    def pause(self):
        """Pause the streaming process."""
        self.paused = True
        logger.info("Streaming paused")
    
    def resume(self):
        """Resume the streaming process."""
        self.paused = False
        logger.info("Streaming resumed")
    
    def interrupt(self):
        """Interrupt the streaming process."""
        self.interrupted = True
        self._stop_event.set()
        logger.info("Streaming interrupted")
    
    def get_status(self) -> Dict:
        """Get current streaming status."""
        return {
            "paused": self.paused,
            "interrupted": self.interrupted,
            "enabled": self.enabled
        }


class StreamingController:
    """
    Controller for managing multiple streaming sessions.
    """
    
    def __init__(self):
        """Initialize streaming controller."""
        self.sessions: Dict[str, StreamingAgent] = {}
        logger.info("StreamingController initialized")
    
    def create_session(self, session_id: str, config: Dict) -> StreamingAgent:
        """
        Create a new streaming session.
        
        Args:
            session_id: Unique session identifier
            config: Streaming configuration
            
        Returns:
            StreamingAgent instance
        """
        agent = StreamingAgent(config)
        self.sessions[session_id] = agent
        logger.info(f"Created streaming session: {session_id}")
        return agent
    
    def get_session(self, session_id: str) -> Optional[StreamingAgent]:
        """
        Get existing streaming session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            StreamingAgent instance or None
        """
        return self.sessions.get(session_id)
    
    def control_session(
        self,
        session_id: str,
        action: str
    ) -> bool:
        """
        Control a streaming session.
        
        Args:
            session_id: Session identifier
            action: Action to perform (pause, resume, interrupt)
            
        Returns:
            True if successful, False otherwise
        """
        agent = self.get_session(session_id)
        if not agent:
            return False
        
        if action == "pause":
            agent.pause()
        elif action == "resume":
            agent.resume()
        elif action == "interrupt":
            agent.interrupt()
        else:
            return False
        
        return True
    
    def remove_session(self, session_id: str) -> bool:
        """
        Remove a streaming session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if successful, False otherwise
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Removed streaming session: {session_id}")
            return True
        return False
