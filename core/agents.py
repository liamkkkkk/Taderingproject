"""
Multi-Agent System: ReactAgent-based parallel generation framework.
"""

import asyncio
from typing import List, Dict, Optional, Callable
from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import Tool
from langchain_openai import ChatOpenAI
from langchain.prompts import PromptTemplate
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class ReactAgent:
    """
    ReactAgent for executing specific chapter generation tasks.
    Each agent is specialized for a particular section of the tendering document.
    """
    
    def __init__(
        self,
        name: str,
        description: str,
        llm: ChatOpenAI,
        prompt_template,
        tools: Optional[List[Tool]] = None
    ):
        """
        Initialize ReactAgent.
        
        Args:
            name: Agent name
            description: Agent description
            llm: Language model instance
            prompt_template: Prompt template for the agent
            tools: List of tools available to the agent
        """
        self.name = name
        self.description = description
        self.llm = llm
        self.prompt_template = prompt_template
        self.tools = tools or []
        
        # Create agent executor
        if self.tools:
            self.agent = create_react_agent(llm, tools, prompt_template)
            self.executor = AgentExecutor(
                agent=self.agent,
                tools=self.tools,
                verbose=True,
                handle_parsing_errors=True
            )
        else:
            self.executor = None
        
        self.status = "idle"
        self.progress = 0
        self.result = None
        self.error = None
        
        logger.info(f"ReactAgent initialized: {name}")
    
    async def execute(
        self,
        inputs: Dict,
        progress_callback: Optional[Callable] = None
    ) -> Dict:
        """
        Execute the agent's task.
        
        Args:
            inputs: Input parameters for the task
            progress_callback: Optional callback for progress updates
            
        Returns:
            Execution result
        """
        self.status = "running"
        self.progress = 0
        self.error = None
        
        start_time = datetime.now()
        logger.info(f"Agent {self.name} started execution")
        
        if progress_callback:
            await progress_callback({
                "agent": self.name,
                "status": "started",
                "progress": 0
            })
        
        try:
            # Update progress
            self.progress = 20
            if progress_callback:
                await progress_callback({
                    "agent": self.name,
                    "status": "processing",
                    "progress": 20
                })
            
            # Execute the task
            if self.executor:
                result = await asyncio.to_thread(
                    self.executor.invoke,
                    inputs
                )
                output = result["output"]
            else:
                # Direct LLM invocation
                prompt = self.prompt_template.format(**inputs)
                response = await self.llm.ainvoke(prompt)
                output = response.content
            
            # Update progress
            self.progress = 80
            if progress_callback:
                await progress_callback({
                    "agent": self.name,
                    "status": "processing",
                    "progress": 80
                })
            
            # Store result
            self.result = {
                "agent": self.name,
                "content": output,
                "execution_time": (datetime.now() - start_time).total_seconds(),
                "success": True
            }
            
            self.progress = 100
            self.status = "completed"
            
            if progress_callback:
                await progress_callback({
                    "agent": self.name,
                    "status": "completed",
                    "progress": 100
                })
            
            logger.info(f"Agent {self.name} completed in {self.result['execution_time']:.2f}s")
            return self.result
            
        except Exception as e:
            self.status = "failed"
            self.error = str(e)
            logger.error(f"Agent {self.name} failed: {e}")
            
            if progress_callback:
                await progress_callback({
                    "agent": self.name,
                    "status": "failed",
                    "error": str(e),
                    "progress": 0
                })
            
            return {
                "agent": self.name,
                "error": str(e),
                "success": False
            }
    
    def get_status(self) -> Dict:
        """Get current agent status."""
        return {
            "name": self.name,
            "status": self.status,
            "progress": self.progress,
            "has_result": self.result is not None,
            "has_error": self.error is not None
        }


class MultiAgentOrchestrator:
    """
    Orchestrator for managing multiple ReactAgents with parallel execution.
    """
    
    def __init__(
        self,
        agents: List[ReactAgent],
        max_concurrent: int = 3,
        timeout: int = 300
    ):
        """
        Initialize multi-agent orchestrator.
        
        Args:
            agents: List of agents to orchestrate
            max_concurrent: Maximum number of concurrent agents
            timeout: Timeout for agent execution in seconds
        """
        self.agents = {agent.name: agent for agent in agents}
        self.max_concurrent = max_concurrent
        self.timeout = timeout
        
        logger.info(f"MultiAgentOrchestrator initialized with {len(agents)} agents")
    
    async def execute_parallel(
        self,
        tasks: List[Dict],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Dict]:
        """
        Execute multiple tasks in parallel.
        
        Args:
            tasks: List of task dictionaries with 'agent' and 'inputs' keys
            progress_callback: Optional callback for progress updates
            
        Returns:
            Dictionary mapping agent names to results
        """
        logger.info(f"Starting parallel execution of {len(tasks)} tasks")
        
        results = {}
        semaphore = asyncio.Semaphore(self.max_concurrent)
        
        async def execute_with_semaphore(task: Dict) -> tuple:
            async with semaphore:
                agent_name = task["agent"]
                inputs = task["inputs"]
                
                if agent_name not in self.agents:
                    logger.error(f"Agent {agent_name} not found")
                    return (agent_name, {"success": False, "error": "Agent not found"})
                
                agent = self.agents[agent_name]
                
                try:
                    result = await asyncio.wait_for(
                        agent.execute(inputs, progress_callback),
                        timeout=self.timeout
                    )
                    return (agent_name, result)
                except asyncio.TimeoutError:
                    logger.error(f"Agent {agent_name} timed out")
                    return (agent_name, {"success": False, "error": "Timeout"})
        
        # Execute all tasks concurrently
        task_coroutines = [execute_with_semaphore(task) for task in tasks]
        completed_results = await asyncio.gather(*task_coroutines)
        
        # Collect results
        for agent_name, result in completed_results:
            results[agent_name] = result
        
        successful = sum(1 for r in results.values() if r.get("success", False))
        logger.info(f"Parallel execution completed: {successful}/{len(tasks)} successful")
        
        return results
    
    async def execute_sequential(
        self,
        tasks: List[Dict],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Dict]:
        """
        Execute tasks sequentially.
        
        Args:
            tasks: List of task dictionaries with 'agent' and 'inputs' keys
            progress_callback: Optional callback for progress updates
            
        Returns:
            Dictionary mapping agent names to results
        """
        logger.info(f"Starting sequential execution of {len(tasks)} tasks")
        
        results = {}
        
        for i, task in enumerate(tasks):
            agent_name = task["agent"]
            inputs = task["inputs"]
            
            if agent_name not in self.agents:
                logger.error(f"Agent {agent_name} not found")
                results[agent_name] = {"success": False, "error": "Agent not found"}
                continue
            
            agent = self.agents[agent_name]
            
            try:
                result = await asyncio.wait_for(
                    agent.execute(inputs, progress_callback),
                    timeout=self.timeout
                )
                results[agent_name] = result
                
                # Stop if critical task failed
                if not result.get("success", False):
                    logger.warning(f"Agent {agent_name} failed, stopping sequential execution")
                    break
                    
            except asyncio.TimeoutError:
                logger.error(f"Agent {agent_name} timed out")
                results[agent_name] = {"success": False, "error": "Timeout"}
                break
        
        successful = sum(1 for r in results.values() if r.get("success", False))
        logger.info(f"Sequential execution completed: {successful}/{len(tasks)} successful")
        
        return results
    
    def get_all_status(self) -> List[Dict]:
        """Get status of all agents."""
        return [agent.get_status() for agent in self.agents.values()]
    
    def get_agent(self, name: str) -> Optional[ReactAgent]:
        """Get agent by name."""
        return self.agents.get(name)


def create_tendering_agents(llm: ChatOpenAI, prompts: Dict) -> List[ReactAgent]:
    """
    Create agents for tendering document generation.
    
    Args:
        llm: Language model instance
        prompts: Dictionary of prompt templates
        
    Returns:
        List of ReactAgent instances
    """
    agents = []
    
    for chapter_name, prompt in prompts.items():
        agent = ReactAgent(
            name=chapter_name,
            description=f"Agent for generating {chapter_name}",
            llm=llm,
            prompt_template=prompt,
            tools=[]  # Tools can be added as needed
        )
        agents.append(agent)
    
    return agents
