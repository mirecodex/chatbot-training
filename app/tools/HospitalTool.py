import os
import typesense
from langchain_core.tools import tool
from config.setting import Settings

settings = Settings()

# Initialize Typesense client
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

@tool
def search_hospital_locations(query: str) -> str:
    """search for hospital locations, address, dan code"""
    try:
        # Clean the query - remove common stop words that don't add value
        stop_words = ["siloam", "hospital", "hospitals", "rumah", "sakit", "rs", "rumahsakit"]
        query_words = query.lower().split()
        cleaned_words = [word for word in query_words if word not in stop_words and len(word) > 2]
        cleaned_query = " ".join(cleaned_words) if cleaned_words else query
        
        # Primary search with optimized parameters
        search_params = {
            "q": cleaned_query,
            "query_by": "name,address,code",
            'query_by_weights': '3,2,1',
            "per_page": 3, 
            "num_typos": 1,
            "exhaustive_search": True,
            # "min_len_1typo": 4,
            # "min_len_2typo": 7
        }
        
        results = typesense_client.collections['siloam_hospitals'].documents.search(search_params)
        
        if results['found'] > 0:
            relevant_hits = []
            search_terms = set(word.lower() for word in cleaned_words if len(word) > 2)
            
            for hit in results['hits']:
                text_match = hit.get('text_match', 0)
                doc = hit['document']
                
                name_lower = doc.get('name', '').lower()
                address_lower = doc.get('address', '').lower()
                code_lower = doc.get('code', '').lower()
                
                # Check for direct keyword matches
                name_matches = sum(1 for term in search_terms if term in name_lower)
                address_matches = sum(1 for term in search_terms if term in address_lower)
                code_matches = sum(1 for term in search_terms if term in code_lower)
                
                total_matches = name_matches + address_matches + code_matches
                match_ratio = total_matches / len(search_terms) if search_terms else 0
                
                if (text_match > 1000000 or  # High text match
                    match_ratio >= 0.6 or    # Most terms match
                    (total_matches > 0 and text_match > 500000)):  # Some match + decent score
                    
                    relevance_score = text_match + (match_ratio * 1000000)
                    relevant_hits.append((hit, relevance_score, match_ratio))
            
            if relevant_hits:
                # Sort by relevance score
                relevant_hits.sort(key=lambda x: x[1], reverse=True)
                
                response = "LOKASI SILOAM\n\n"
                
                for i, (hit, relevance_score, match_ratio) in enumerate(relevant_hits[:3], 1):
                    doc = hit['document']
                    response += f"{i}. {doc.get('name', 'N/A')}\n"
                    response += f"alamat : {doc.get('address', 'N/A')}\n"
                    response += f"kode rumah sakit : {doc.get('code', 'N/A')}\n"
                    response += f"matching : {hit.get('text_match', 0)}/100\n\n"
                
                if len(relevant_hits) > 3:
                    response += f"*found {len(relevant_hits) - 3} lokasi lainnya. buat lebih spesifik*\n"
                
                return response
            else:
                # Improved "not found" message with the actual search location
                location_searched = cleaned_query if cleaned_query else query
                return f"Tidak ditemukan rumah sakit Siloam di '{location_searched}'. Pastikan nama lokasi benar atau coba kata kunci lain seperti nama kota atau wilayah."
        else:
            location_searched = cleaned_query if cleaned_query else query
            return f"Tidak ditemukan rumah sakit Siloam di '{location_searched}'. Pastikan nama lokasi benar atau coba kata kunci lain seperti nama kota atau wilayah."
                
    except Exception as e:
        return f"Terjadi kesalahan saat mencari lokasi: {str(e)}"


# Node function for LangGraph workflow  
def hospital_tools_node(state):
    """Hospital tools node - searches hospital locations"""
    from app.models.AgentState import AgentState
    
    user_query = state.get("user_query", "")
    
    try:
        result = search_hospital_locations.invoke({"query": user_query})
        current_tools = state.get("tools_used", [])
        if "Hospital Location Tool" not in current_tools:
            tools_used = current_tools + ["Hospital Location Tool"]
        else:
            tools_used = current_tools
        
        return {
            **state,
            "hospital_result": result,
            "tools_used": tools_used
        }
    except Exception as e:
        current_tools = state.get("tools_used", [])
        if "Hospital Location Tool (Error)" not in current_tools:
            tools_used = current_tools + ["Hospital Location Tool (Error)"]
        else:
            tools_used = current_tools
        return {
            **state,
            "hospital_result": f"Error searching hospitals: {str(e)}",
            "tools_used": tools_used
        }