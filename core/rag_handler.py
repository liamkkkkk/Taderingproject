"""
RAG Handler: Hybrid retrieval engine combining ChromaDB and Elasticsearch.
"""

import asyncio
from typing import List, Dict, Optional, Tuple
import logging
from storage.chroma_store import ChromaStore
from storage.es_store import ESStore

logger = logging.getLogger(__name__)


class RagHandler:
    """
    Hybrid RAG handler combining vector search and full-text search
    for high-precision document retrieval.
    """
    
    def __init__(self, chroma_store: ChromaStore, es_store: ESStore, config: Dict):
        """
        Initialize RAG handler.
        
        Args:
            chroma_store: ChromaDB vector store instance
            es_store: Elasticsearch full-text search instance
            config: RAG configuration
        """
        self.chroma_store = chroma_store
        self.es_store = es_store
        self.config = config
        
        # Retrieval weights
        self.vector_weight = config.get("vector_weight", 0.5)
        self.fulltext_weight = config.get("fulltext_weight", 0.5)
        self.top_k = config.get("top_k", 5)
        self.rerank = config.get("rerank", True)
        
        logger.info(f"RAG Handler initialized: vector_weight={self.vector_weight}, "
                   f"fulltext_weight={self.fulltext_weight}")
    
    async def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Retrieve relevant documents using hybrid search.
        
        Args:
            query: Search query
            top_k: Number of results to return (overrides config)
            filters: Optional filter conditions
            
        Returns:
            List of retrieved documents with combined scores
        """
        top_k = top_k or self.top_k
        
        logger.info(f"Starting hybrid retrieval for query: {query[:100]}...")
        
        # Execute both searches concurrently
        vector_results, fulltext_results = await asyncio.gather(
            self._search_vector(query, top_k * 2, filters),
            self._search_fulltext(query, top_k * 2, filters)
        )
        
        logger.info(f"Retrieved {len(vector_results)} vector results, "
                   f"{len(fulltext_results)} full-text results")
        
        # Combine and rerank results
        combined_results = self._combine_results(
            vector_results,
            fulltext_results,
            top_k
        )
        
        if self.rerank:
            combined_results = self._rerank_results(query, combined_results)
        
        logger.info(f"Final retrieval returned {len(combined_results)} results")
        return combined_results
    
    async def _search_vector(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict]
    ) -> List[Dict]:
        """
        Perform vector similarity search.
        
        Args:
            query: Search query
            top_k: Number of results
            filters: Filter conditions
            
        Returns:
            List of vector search results
        """
        try:
            results = self.chroma_store.search(query, top_k, filters)
            return results
        except Exception as e:
            logger.error(f"Vector search error: {e}")
            return []
    
    async def _search_fulltext(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict]
    ) -> List[Dict]:
        """
        Perform full-text search.
        
        Args:
            query: Search query
            top_k: Number of results
            filters: Filter conditions
            
        Returns:
            List of full-text search results
        """
        try:
            results = self.es_store.search(query, top_k, filters)
            return results
        except Exception as e:
            logger.error(f"Full-text search error: {e}")
            return []
    
    def _combine_results(
        self,
        vector_results: List[Dict],
        fulltext_results: List[Dict],
        top_k: int
    ) -> List[Dict]:
        """
        Combine vector and full-text search results with weighted scores.
        
        Args:
            vector_results: Results from vector search
            fulltext_results: Results from full-text search
            top_k: Number of results to return
            
        Returns:
            Combined and sorted results
        """
        combined = {}
        
        # Process vector results
        for result in vector_results:
            doc_id = result.get("id") or result.get("metadata", {}).get("id")
            if doc_id not in combined:
                combined[doc_id] = result.copy()
                combined[doc_id]["combined_score"] = 0
            
            combined[doc_id]["combined_score"] += (
                result["score"] * self.vector_weight
            )
            combined[doc_id]["vector_score"] = result["score"]
        
        # Process full-text results
        for result in fulltext_results:
            doc_id = result.get("id") or result.get("metadata", {}).get("id")
            if doc_id not in combined:
                combined[doc_id] = result.copy()
                combined[doc_id]["combined_score"] = 0
                combined[doc_id]["vector_score"] = 0
            
            combined[doc_id]["combined_score"] += (
                result["score"] * self.fulltext_weight
            )
            combined[doc_id]["fulltext_score"] = result["score"]
        
        # Sort by combined score
        sorted_results = sorted(
            combined.values(),
            key=lambda x: x["combined_score"],
            reverse=True
        )
        
        return sorted_results[:top_k]
    
    def _rerank_results(
        self,
        query: str,
        results: List[Dict]
    ) -> List[Dict]:
        """
        Rerank results based on additional criteria.
        
        Args:
            query: Original search query
            results: Combined search results
            
        Returns:
            Reranked results
        """
        # Simple reranking based on document recency and relevance
        for result in results:
            metadata = result.get("metadata", {})
            
            # Boost recent documents
            year = metadata.get("year", 2020)
            recency_boost = (year - 2020) * 0.01
            
            # Boost exact matches
            query_lower = query.lower()
            content = result.get("content", "").lower()
            exact_match_boost = 0
            if query_lower in content:
                exact_match_boost = 0.1
            
            # Apply boosts
            result["combined_score"] += recency_boost + exact_match_boost
        
        # Re-sort
        return sorted(results, key=lambda x: x["combined_score"], reverse=True)
    
    def format_context(self, results: List[Dict], max_length: int = 4000) -> str:
        """
        Format retrieved results into context string for LLM.
        
        Args:
            results: Retrieved documents
            max_length: Maximum context length
            
        Returns:
            Formatted context string
        """
        context_parts = []
        current_length = 0
        
        for i, result in enumerate(results, 1):
            content = result.get("content", "")
            metadata = result.get("metadata", {})
            
            # Format single document
            doc_text = f"[文档{i}] "
            if "title" in metadata:
                doc_text += f"{metadata['title']}\n"
            
            doc_text += content[:1000] + ("..." if len(content) > 1000 else "")
            
            if current_length + len(doc_text) > max_length:
                break
            
            context_parts.append(doc_text)
            current_length += len(doc_text)
        
        return "\n\n".join(context_parts)
    
    def get_stats(self) -> Dict:
        """
        Get statistics about the RAG system.
        
        Returns:
            Dictionary with statistics
        """
        chroma_stats = self.chroma_store.get_collection_stats()
        es_stats = self.es_store.get_index_stats()
        
        return {
            "vector_weight": self.vector_weight,
            "fulltext_weight": self.fulltext_weight,
            "top_k": self.top_k,
            "rerank_enabled": self.rerank,
            "chromadb": chroma_stats,
            "elasticsearch": es_stats
        }
