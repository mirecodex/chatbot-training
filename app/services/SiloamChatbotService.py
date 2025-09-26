import os
import typesense
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from pymongo import MongoClient
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.mongodb import MongoDBSaver

from app.services.EmbeddingService import EmbeddingService
from config.typesenseDb import TypesenseDB
from config.setting import Settings

class SiloamChatbotService: 
    def __init__(self):
        self.settings = Settings()
        
        self.openai_client = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            api_key=os.getenv('OPENAI_API_KEY')
        )
        
        mongodb_url = os.getenv('MONGODB_URL', 'mongodb://localhost:27017/')
        self.mongo_client = MongoClient(mongodb_url)
        
        self.typesense_client = TypesenseDB().client
        self.embedding_service = EmbeddingService()
        self.checkpointer = MongoDBSaver(self.mongo_client, "siloam-chatbot")
    
    def test_connections(self) -> dict:
        results = {}
        
        try:
            self.openai_client.invoke([{"role": "user", "content": "test"}])
            results["openai"] = "Connected"
        except Exception as e:
            results["openai"] = f"Error: {str(e)}"
        
        try:
            # Test MongoDB
            self.mongo_client.admin.command('ping')
            results["mongodb"] = "Connected"
        except Exception as e:
            results["mongodb"] = f"Error: {str(e)}"
        
        try:
            # Test Typesense
            self.typesense_client.collections.retrieve()
            results["typesense"] = "Connected"
        except Exception as e:
            results["typesense"] = f"Error: {str(e)}"
        
        try:
            # Test Embeddings
            test_embedding = self.embedding_service.embed_query("test")
            if test_embedding and len(test_embedding) > 0:
                results["embeddings"] = "Connected"
            else:
                results["embeddings"] = "No embedding generated"
        except Exception as e:
            results["embeddings"] = f"Error: {str(e)}"
        
        return results
    
    def get_collection_stats(self) -> dict:
        """Get statistics about Typesense collections"""
        try:
            collections = self.typesense_client.collections.retrieve()
            stats = {}
            
            for collection in collections:
                collection_name = collection['name']
                try:
                    collection_info = self.typesense_client.collections[collection_name].retrieve()
                    stats[collection_name] = {
                        "num_documents": collection_info.get('num_documents', 0),
                        "fields": len(collection_info.get('fields', [])),
                        "created_at": collection_info.get('created_at', 'Unknown')
                    }
                except Exception as e:
                    stats[collection_name] = {"error": str(e)}
            
            return stats
            
        except Exception as e:
            return {"error": f"Failed to get collection stats: {str(e)}"}
    
    def health_check(self) -> dict:
        """Comprehensive health check of all services"""
        return {
            "service": "SiloamChatbotService",
            "status": "active",
            "connections": self.test_connections(),
            "collections": self.get_collection_stats()
        }