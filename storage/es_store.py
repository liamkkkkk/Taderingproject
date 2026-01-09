"""
Elasticsearch store implementation for full-text search.
"""

from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class ESStore:
    """Elasticsearch store for full-text search."""
    
    def __init__(self, config: Dict):
        """
        Initialize Elasticsearch store.
        
        Args:
            config: Configuration dictionary containing Elasticsearch settings
        """
        self.config = config
        self.hosts = config.get("hosts", ["http://localhost:9200"])
        self.index_name = config.get("index_name", "tendering_index")
        self.username = config.get("username", "")
        self.password = config.get("password", "")
        
        # Initialize Elasticsearch client
        if self.username and self.password:
            self.client = Elasticsearch(
                hosts=self.hosts,
                basic_auth=(self.username, self.password),
                verify_certs=False,
                ssl_show_warn=False
            )
        else:
            self.client = Elasticsearch(hosts=self.hosts)
        
        # Check connection
        if self.client.ping():
            logger.info(f"Connected to Elasticsearch: {self.hosts}")
            # Create index if not exists
            self._create_index()
        else:
            logger.warning("Could not connect to Elasticsearch")
    
    def _create_index(self) -> bool:
        """
        Create index with mapping if it doesn't exist.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if not self.client.indices.exists(index=self.index_name):
                # Define index mapping
                mapping = {
                    "mappings": {
                        "properties": {
                            "content": {
                                "type": "text",
                                "analyzer": "ik_max_word",
                                "search_analyzer": "ik_smart"
                            },
                            "title": {
                                "type": "text",
                                "analyzer": "ik_max_word"
                            },
                            "doc_type": {
                                "type": "keyword"
                            },
                            "year": {
                                "type": "integer"
                            },
                            "keywords": {
                                "type": "keyword"
                            }
                        }
                    },
                    "settings": {
                        "number_of_shards": 1,
                        "number_of_replicas": 1
                    }
                }
                
                self.client.indices.create(index=self.index_name, body=mapping)
                logger.info(f"Created index: {self.index_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False
    
    def add_documents(
        self,
        documents: List[Dict],
        refresh: bool = True
    ) -> bool:
        """
        Add documents to Elasticsearch index.
        
        Args:
            documents: List of document dictionaries with fields like content, title, etc.
            refresh: Whether to refresh index after indexing
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Prepare bulk actions
            actions = []
            for i, doc in enumerate(documents):
                action = {
                    "_index": self.index_name,
                    "_id": doc.get("id", f"es_doc_{i}"),
                    "_source": doc
                }
                actions.append(action)
            
            # Bulk index
            success, failed = bulk(self.client, actions)
            
            if refresh:
                self.client.indices.refresh(index=self.index_name)
            
            logger.info(f"Added {success} documents to Elasticsearch, {failed} failed")
            return failed == 0
            
        except Exception as e:
            logger.error(f"Error adding documents to Elasticsearch: {e}")
            return False
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Search documents using full-text search.
        
        Args:
            query: Search query
            top_k: Number of results to return
            filters: Optional filter conditions
            
        Returns:
            List of search results with scores
        """
        try:
            # Build query
            search_query = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "multi_match": {
                                    "query": query,
                                    "fields": ["content^2", "title^3", "keywords^1.5"],
                                    "type": "best_fields"
                                }
                            }
                        ]
                    }
                },
                "size": top_k
            }
            
            # Add filters if provided
            if filters:
                filter_conditions = []
                for key, value in filters.items():
                    filter_conditions.append({"term": {key: value}})
                search_query["query"]["bool"]["filter"] = filter_conditions
            
            # Execute search
            response = self.client.search(index=self.index_name, body=search_query)
            
            # Format results
            formatted_results = []
            for hit in response["hits"]["hits"]:
                formatted_results.append({
                    "content": hit["_source"].get("content", ""),
                    "metadata": hit["_source"],
                    "score": hit["_score"],
                    "source": "elasticsearch",
                    "id": hit["_id"]
                })
            
            logger.info(f"Elasticsearch search returned {len(formatted_results)} results")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error searching Elasticsearch: {e}")
            return []
    
    def delete_index(self) -> bool:
        """
        Delete the entire index.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.client.indices.exists(index=self.index_name):
                self.client.indices.delete(index=self.index_name)
                logger.info(f"Index {self.index_name} deleted")
            return True
        except Exception as e:
            logger.error(f"Error deleting index: {e}")
            return False
    
    def get_index_stats(self) -> Dict:
        """
        Get statistics about the index.
        
        Returns:
            Dictionary containing index statistics
        """
        try:
            if not self.client.indices.exists(index=self.index_name):
                return {}
            
            stats = self.client.indices.stats(index=self.index_name)
            doc_count = stats["indices"][self.index_name]["primaries"]["docs"]["count"]
            
            return {
                "name": self.index_name,
                "document_count": doc_count,
                "hosts": self.hosts
            }
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            return {}
