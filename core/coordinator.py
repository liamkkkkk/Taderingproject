"""
Coordinator: Main orchestration component integrating all system components.
"""

import asyncio
import os
from typing import Dict, List, Optional
import yaml
import logging
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI

from storage.chroma_store import ChromaStore
from storage.es_store import ESStore
from core.rag_handler import RagHandler
from core.mcp_connector import MCPConnector, MockMCPServer
from core.agents import ReactAgent, MultiAgentOrchestrator, create_tendering_agents
from core.streaming_agent import StreamingController
from config.prompts import CHAPTER_GENERATION_PROMPTS

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class TenderingCoordinator:
    """
    Main coordinator for the tendering document generation system.
    Integrates RAG, MCP, multi-agent system, and streaming.
    """
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """
        Initialize the coordinator.
        
        Args:
            config_path: Path to configuration file
        """
        # Load configuration
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        
        # Initialize LLM
        self.llm = self._init_llm()
        
        # Initialize storage
        self.chroma_store = ChromaStore(self.config["chromadb"])
        self.es_store = ESStore(self.config["elasticsearch"])
        
        # Initialize RAG handler
        self.rag_handler = RagHandler(
            self.chroma_store,
            self.es_store,
            self.config["rag"]
        )
        
        # Initialize MCP connector
        self.mcp_connector = MCPConnector(self.config["mcp"])
        self.mock_mcp = MockMCPServer()  # For demo purposes
        
        # Initialize streaming controller
        self.streaming_controller = StreamingController()
        
        # Initialize agents (will be created on demand)
        self.orchestrator: Optional[MultiAgentOrchestrator] = None
        
        logger.info("TenderingCoordinator initialized successfully")
    
    def _init_llm(self) -> ChatOpenAI:
        """Initialize the language model."""
        llm_config = self.config["llm"]
        
        # Get API key from environment
        api_key = os.getenv("OPENAI_API_KEY", llm_config.get("api_key", ""))
        
        return ChatOpenAI(
            model=llm_config["model"],
            temperature=llm_config.get("temperature", 0.7),
            max_tokens=llm_config.get("max_tokens", 2000),
            api_key=api_key,
            streaming=False
        )
    
    def _init_agents(self):
        """Initialize the multi-agent system."""
        if self.orchestrator is None:
            agents = create_tendering_agents(self.llm, CHAPTER_GENERATION_PROMPTS)
            
            agents_config = self.config.get("agents", {})
            self.orchestrator = MultiAgentOrchestrator(
                agents=agents,
                max_concurrent=agents_config.get("max_concurrent", 3),
                timeout=agents_config.get("timeout", 300)
            )
            
            logger.info("Multi-agent system initialized")
    
    async def generate_tendering_document(
        self,
        project_info: Dict,
        session_id: Optional[str] = None
    ) -> Dict:
        """
        Generate a complete tendering document.
        
        Args:
            project_info: Project information and requirements
            session_id: Optional session ID for streaming
            
        Returns:
            Generation results
        """
        self._init_agents()
        
        # Prepare tasks for each chapter
        tasks = self._prepare_tasks(project_info)
        
        # Generate with or without streaming
        if session_id:
            return await self._generate_with_streaming(
                tasks,
                session_id
            )
        else:
            return await self._generate_without_streaming(tasks)
    
    def _prepare_tasks(self, project_info: Dict) -> List[Dict]:
        """
        Prepare tasks for each chapter.
        
        Args:
            project_info: Project information
            
        Returns:
            List of task dictionaries
        """
        tasks = []
        
        # Define input mappings for each chapter
        task_inputs = {
            "project_background": {
                "project_name": project_info.get("project_name", ""),
                "project_description": project_info.get("description", ""),
                "requirements": project_info.get("requirements", ""),
                "context": ""
            },
            "technical_requirements": {
                "project_name": project_info.get("project_name", ""),
                "tech_domain": project_info.get("tech_domain", ""),
                "technical_requirements": project_info.get("tech_requirements", ""),
                "context": ""
            },
            "business_terms": {
                "project_name": project_info.get("project_name", ""),
                "budget": project_info.get("budget", ""),
                "delivery_requirements": project_info.get("delivery", ""),
                "context": ""
            },
            "evaluation_criteria": {
                "project_name": project_info.get("project_name", ""),
                "evaluation_dimensions": project_info.get("evaluation_dimensions", ""),
                "scoring_requirements": project_info.get("scoring", ""),
                "context": ""
            },
            "contract_terms": {
                "project_name": project_info.get("project_name", ""),
                "contract_type": project_info.get("contract_type", ""),
                "special_requirements": project_info.get("special_requirements", ""),
                "context": "",
                "compliance_check": ""
            }
        }
        
        # Create tasks
        for chapter_name, inputs in task_inputs.items():
            tasks.append({
                "agent": chapter_name,
                "inputs": inputs
            })
        
        return tasks
    
    async def _generate_with_streaming(
        self,
        tasks: List[Dict],
        session_id: str
    ) -> Dict:
        """
        Generate document with streaming updates.
        
        Args:
            tasks: List of tasks to execute
            session_id: Session ID for streaming
            
        Returns:
            Generation status
        """
        streaming_config = self.config.get("streaming", {})
        streaming_agent = self.streaming_controller.create_session(
            session_id,
            streaming_config
        )
        
        return {
            "session_id": session_id,
            "streaming": True,
            "message": "文档生成已开始，请通过SSE接口接收实时更新"
        }
    
    async def _generate_without_streaming(self, tasks: List[Dict]) -> Dict:
        """
        Generate document without streaming.
        
        Args:
            tasks: List of tasks to execute
            
        Returns:
            Generation results
        """
        results = await self.orchestrator.execute_parallel(tasks)
        
        return {
            "streaming": False,
            "results": results,
            "success": all(r.get("success", False) for r in results.values())
        }
    
    async def search_documents(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict]:
        """
        Search for relevant documents using hybrid RAG.
        
        Args:
            query: Search query
            top_k: Number of results to return
            
        Returns:
            List of search results
        """
        results = await self.rag_handler.retrieve(query, top_k=top_k)
        return results
    
    async def check_compliance(
        self,
        content: str,
        content_type: str = "general"
    ) -> Dict:
        """
        Check content compliance using MCP.
        
        Args:
            content: Content to check
            content_type: Type of content
            
        Returns:
            Compliance check results
        """
        # Use mock MCP for demo
        result = await self.mock_mcp.check_compliance(content, content_type)
        return result
    
    def get_system_status(self) -> Dict:
        """
        Get overall system status.
        
        Returns:
            System status information
        """
        rag_stats = self.rag_handler.get_stats()
        agent_status = (
            self.orchestrator.get_all_status()
            if self.orchestrator
            else []
        )
        
        return {
            "status": "running",
            "components": {
                "llm": {
                    "model": self.llm.model_name,
                    "temperature": self.llm.temperature
                },
                "rag": rag_stats,
                "agents": {
                    "total": len(agent_status),
                    "status": agent_status
                },
                "mcp": {
                    "enabled": self.mcp_connector.enabled,
                    "servers": self.mcp_connector.get_server_status()
                },
                "streaming": {
                    "enabled": self.config.get("streaming", {}).get("enabled", True),
                    "active_sessions": len(self.streaming_controller.sessions)
                }
            }
        }
    
    async def seed_sample_data(self):
        """
        Seed the databases with sample data for demo purposes.
        """
        logger.info("Seeding sample data...")
        
        # Sample tendering documents
        sample_docs = [
            {
                "content": "某市政府采购项目的招标文件，包含技术规格要求、商务条款和评标标准。项目预算500万元，要求供应商具备相关资质。",
                "title": "市政府采购项目招标文件",
                "doc_type": "tendering",
                "year": 2023,
                "keywords": ["政府采购", "招标", "技术规格"]
            },
            {
                "content": "软件开发项目招标要求，包括系统架构设计、开发规范、测试标准和交付要求。合同类型为固定价格合同。",
                "title": "软件开发项目招标要求",
                "doc_type": "tendering",
                "year": 2023,
                "keywords": ["软件开发", "系统架构", "测试标准"]
            },
            {
                "content": "基础设施建设项目招标文件，包含工程量清单、技术标准、质量要求和进度安排。付款方式为3-3-3-1模式。",
                "title": "基础设施建设项目招标文件",
                "doc_type": "tendering",
                "year": 2024,
                "keywords": ["基础设施", "工程量清单", "质量要求"]
            },
            {
                "content": "IT设备采购项目商务条款，规定报价要求、付款方式、交货时间和售后服务标准。预付款比例30%。",
                "title": "IT设备采购项目商务条款",
                "doc_type": "business",
                "year": 2023,
                "keywords": ["IT设备", "商务条款", "付款方式"]
            },
            {
                "content": "项目评标标准，包括技术评分、商务评分和价格评分。技术权重40%，商务权重30%，价格权重30%。",
                "title": "项目评标标准模板",
                "doc_type": "evaluation",
                "year": 2024,
                "keywords": ["评标标准", "评分", "权重"]
            }
        ]
        
        # Add to ChromaDB
        documents = [doc["content"] for doc in sample_docs]
        metadatas = [
            {
                "title": doc["title"],
                "doc_type": doc["doc_type"],
                "year": doc["year"],
                "keywords": doc["keywords"]
            }
            for doc in sample_docs
        ]
        
        self.chroma_store.add_documents(documents, metadatas)
        
        # Add to Elasticsearch
        self.es_store.add_documents(sample_docs)
        
        logger.info("Sample data seeded successfully")
        
        return {
            "chromadb_docs": len(documents),
            "es_docs": len(sample_docs)
        }


# Global coordinator instance
_coordinator: Optional[TenderingCoordinator] = None


def get_coordinator() -> TenderingCoordinator:
    """
    Get the global coordinator instance.
    
    Returns:
        TenderingCoordinator instance
    """
    global _coordinator
    
    if _coordinator is None:
        _coordinator = TenderingCoordinator()
    
    return _coordinator
