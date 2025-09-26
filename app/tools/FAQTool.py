import os
import typesense
from langchain_core.tools import tool
from config.setting import Settings
from app.services.EmbeddingService import EmbeddingService
from config.typesenseDb import TypesenseDB

settings = Settings()

# Lazy initialization - will be created when first used
embedding_service = None

def get_embedding_service():
    global embedding_service
    if embedding_service is None:
        embedding_service = EmbeddingService()
    return embedding_service

# already init in config/typesenseDb.py

typesense_client = typesense.Client({
    'nodes': [{
        'host': settings.TYPESENSE_HOST,
        'port': settings.TYPESENSE_PORT,
        'protocol': settings.TYPESENSE_PROTOCOL
    }],
    'api_key': settings.TYPESENSE_API_KEY,
    'connection_timeout_seconds': 5,
    'retry_interval_seconds': 2
})

COLLECTION_NAME = "siloam_faqs_openai"

@tool
def search_siloam_knowledge_base(query: str) -> str:
    """search entire knowledge base siloam"""
    try:
        query_embedding = get_embedding_service().embed_query(query)
        
        # Improved search parameters for better relevance
        search_params = {
            "union": True,
            "searches": [
                {
                    "collection": COLLECTION_NAME,
                    "q": query,
                    "query_by": "question,answer",
                    "per_page": 5,
                    "max_candidates": 100,
                    "vector_query": f"embedding:([{','.join(map(str, query_embedding))}], alpha:0.4, k:100)",
                    "exclude_fields": "embedding",
                    "sort_by": "_text_match:desc"
                }
            ]
        }
        
        results = typesense_client.multi_search.perform(search_params)
        
        if results['results'][0]['found'] > 0:
            hits = results['results'][0]['hits']
            
            # Improved filtering: look for keyword matches in questions
            relevant_hits = []
            query_lower = query.lower()
            query_keywords = set(query_lower.split())
            
            for hit in hits:
                doc = hit['document']
                question_lower = doc['question'].lower()
                answer_lower = doc['answer'].lower()
                
                # Check for keyword overlap
                question_keywords = set(question_lower.split())
                answer_keywords = set(answer_lower.split())
                
                question_overlap = len(query_keywords & question_keywords) / len(query_keywords) if query_keywords else 0
                answer_overlap = len(query_keywords & answer_keywords) / len(query_keywords) if query_keywords else 0
                
                # Score based on text match and keyword relevance
                text_score = hit.get('text_match', 0)
                relevance_score = max(question_overlap, answer_overlap)
                
                # Include if has good keyword overlap or high text match
                if relevance_score > 0.3 or text_score > 100:
                    relevant_hits.append((hit, relevance_score + text_score/1000))
            
            if relevant_hits:
                # Sort by combined relevance score
                relevant_hits.sort(key=lambda x: x[1], reverse=True)
                
                # Take the best result
                best_hit = relevant_hits[0][0]
                doc = best_hit['document']
                
                return f"Q: {doc['question']}\nA: {doc['answer']}"
            else:
                return "Tidak ditemukan informasi yang relevan dalam database Siloam."
        else:
            return "Tidak ditemukan informasi yang relevan dalam database Siloam."
            
    except Exception as e:
        return f"Error dalam pencarian: {str(e)}"


# Node function for LangGraph workflow
def faq_tools_node(state):
    """FAQ tools node - searches knowledge base"""
    from app.models.AgentState import AgentState
    
    user_query = state.get("user_query", "")
    
    try:
        result = search_siloam_knowledge_base.invoke({"query": user_query})
        current_tools = state.get("tools_used", [])
        if "FAQ Search Tool" not in current_tools:
            tools_used = current_tools + ["FAQ Search Tool"]
        else:
            tools_used = current_tools
        
        return {
            **state,
            "faq_result": result,
            "tools_used": tools_used
        }
    except Exception as e:
        current_tools = state.get("tools_used", [])
        if "FAQ Search Tool (Error)" not in current_tools:
            tools_used = current_tools + ["FAQ Search Tool (Error)"]
        else:
            tools_used = current_tools
        return {
            **state,
            "faq_result": f"Error searching FAQ: {str(e)}",
            "tools_used": tools_used
        }