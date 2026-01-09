"""
MCP Connector: Real-time integration with external knowledge bases for compliance checking.
"""

import asyncio
import aiohttp
from typing import List, Dict, Optional
import logging
import json

logger = logging.getLogger(__name__)


class MCPConnector:
    """
    Connector for MCP (Model Context Protocol) servers to integrate
    external knowledge bases for real-time compliance checking.
    """
    
    def __init__(self, config: Dict):
        """
        Initialize MCP connector.
        
        Args:
            config: MCP configuration containing server endpoints
        """
        self.config = config
        self.enabled = config.get("enabled", True)
        self.servers = config.get("servers", [])
        
        # Session for HTTP requests
        self.session = None
        
        logger.info(f"MCP Connector initialized with {len(self.servers)} servers")
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def check_compliance(
        self,
        content: str,
        content_type: str = "general",
        servers: Optional[List[str]] = None
    ) -> Dict:
        """
        Check content compliance against external knowledge bases.
        
        Args:
            content: Content to check for compliance
            content_type: Type of content (e.g., "contract", "technical", "business")
            servers: Specific servers to query (None = all)
            
        Returns:
            Compliance check results
        """
        if not self.enabled:
            return {
                "status": "skipped",
                "message": "MCP compliance checking is disabled"
            }
        
        logger.info(f"Starting compliance check for {content_type} content")
        
        # Determine which servers to query
        target_servers = self._get_target_servers(servers)
        
        # Query all target servers concurrently
        results = await self._query_servers(
            content,
            content_type,
            target_servers
        )
        
        # Aggregate results
        aggregated = self._aggregate_results(results)
        
        logger.info(f"Compliance check completed: {aggregated['compliant']}")
        return aggregated
    
    def _get_target_servers(self, servers: Optional[List[str]]) -> List[Dict]:
        """
        Get list of target servers to query.
        
        Args:
            servers: List of server names or None for all
            
        Returns:
            List of server configurations
        """
        if servers:
            return [s for s in self.servers if s["name"] in servers]
        return self.servers
    
    async def _query_servers(
        self,
        content: str,
        content_type: str,
        servers: List[Dict]
    ) -> List[Dict]:
        """
        Query multiple MCP servers concurrently.
        
        Args:
            content: Content to check
            content_type: Type of content
            servers: List of server configurations
            
        Returns:
            List of results from each server
        """
        tasks = []
        for server in servers:
            task = self._query_single_server(content, content_type, server)
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and format results
        formatted_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error querying server {servers[i]['name']}: {result}")
                formatted_results.append({
                    "server": servers[i]["name"],
                    "status": "error",
                    "message": str(result)
                })
            else:
                formatted_results.append(result)
        
        return formatted_results
    
    async def _query_single_server(
        self,
        content: str,
        content_type: str,
        server: Dict
    ) -> Dict:
        """
        Query a single MCP server.
        
        Args:
            content: Content to check
            content_type: Type of content
            server: Server configuration
            
        Returns:
            Server response
        """
        try:
            url = server["url"]
            timeout = server.get("timeout", 30)
            
            # Prepare payload
            payload = {
                "content": content,
                "content_type": content_type,
                "check_type": "compliance"
            }
            
            # Make request
            async with self.session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "server": server["name"],
                        "status": "success",
                        "data": data
                    }
                else:
                    return {
                        "server": server["name"],
                        "status": "error",
                        "message": f"HTTP {response.status}"
                    }
                    
        except asyncio.TimeoutError:
            logger.warning(f"Timeout querying server {server['name']}")
            return {
                "server": server["name"],
                "status": "timeout",
                "message": "Request timed out"
            }
        except Exception as e:
            logger.error(f"Error querying server {server['name']}: {e}")
            return {
                "server": server["name"],
                "status": "error",
                "message": str(e)
            }
    
    def _aggregate_results(self, results: List[Dict]) -> Dict:
        """
        Aggregate compliance check results from multiple servers.
        
        Args:
            results: List of results from servers
            
        Returns:
            Aggregated compliance result
        """
        issues = []
        warnings = []
        suggestions = []
        
        for result in results:
            if result["status"] == "success":
                data = result.get("data", {})
                
                # Extract issues
                if "issues" in data:
                    issues.extend(data["issues"])
                
                # Extract warnings
                if "warnings" in data:
                    warnings.extend(data["warnings"])
                
                # Extract suggestions
                if "suggestions" in data:
                    suggestions.extend(data["suggestions"])
        
        # Determine overall compliance
        compliant = len(issues) == 0
        
        return {
            "compliant": compliant,
            "issues": issues,
            "warnings": warnings,
            "suggestions": suggestions,
            "issue_count": len(issues),
            "warning_count": len(warnings),
            "servers_queried": len(results),
            "servers_successful": sum(1 for r in results if r["status"] == "success"),
            "summary": self._generate_summary(compliant, len(issues), len(warnings))
        }
    
    def _generate_summary(
        self,
        compliant: bool,
        issue_count: int,
        warning_count: int
    ) -> str:
        """
        Generate a summary of compliance check results.
        
        Args:
            compliant: Whether content is compliant
            issue_count: Number of issues found
            warning_count: Number of warnings found
            
        Returns:
            Summary string
        """
        if compliant:
            if warning_count > 0:
                return f"合规性检查通过，但发现{warning_count}个警告"
            return "合规性检查通过，未发现问题"
        else:
            return f"发现{issue_count}个合规性问题需要处理"
    
    async def query_knowledge(
        self,
        query: str,
        knowledge_type: Optional[str] = None,
        servers: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        Query external knowledge bases for information.
        
        Args:
            query: Query to search
            knowledge_type: Type of knowledge (e.g., "legal", "technical")
            servers: Specific servers to query
            
        Returns:
            List of knowledge items
        """
        if not self.enabled:
            return []
        
        target_servers = self._get_target_servers(servers)
        
        tasks = []
        for server in target_servers:
            task = self._query_single_server(
                query,
                knowledge_type or "general",
                server
            )
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Aggregate knowledge
        knowledge_items = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                continue
            if result["status"] == "success":
                data = result.get("data", {})
                if "knowledge" in data:
                    knowledge_items.extend(data["knowledge"])
        
        return knowledge_items
    
    def get_server_status(self) -> List[Dict]:
        """
        Get status of all configured MCP servers.
        
        Returns:
            List of server status information
        """
        return [
            {
                "name": server["name"],
                "url": server["url"],
                "timeout": server.get("timeout", 30)
            }
            for server in self.servers
        ]


# Mock MCP Server (for demo purposes)
class MockMCPServer:
    """
    Mock MCP server for testing without real external services.
    """
    
    @staticmethod
    async def check_compliance(content: str, content_type: str) -> Dict:
        """
        Mock compliance check.
        
        Args:
            content: Content to check
            content_type: Type of content
            
        Returns:
            Mock compliance result
        """
        await asyncio.sleep(0.5)  # Simulate network delay
        
        issues = []
        warnings = []
        suggestions = []
        
        # Simple rule-based checks
        if "付款方式" in content and "预付款" not in content:
            warnings.append("建议明确预付款比例")
        
        if "违约责任" in content and len(content) < 100:
            issues.append("违约责任条款过于简单")
        
        if "保密协议" not in content and "技术规格" in content:
            suggestions.append("建议添加保密协议条款")
        
        return {
            "compliant": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "suggestions": suggestions
        }
