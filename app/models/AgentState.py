"""
Agent State definitions for LangGraph workflows
"""

from typing import TypedDict, List, Any, Annotated, Dict, Optional
from operator import add

class AgentState(TypedDict):
    """State definition for the Siloam Chatbot Agent workflow"""
    messages: Annotated[List[Any], add]
    user_query: str
    needs_faq: bool
    needs_hospital: bool
    faq_result: str
    hospital_result: str
    decisions: List[str]
    routing_info: List[str]
    tools_used: List[str]
    
    # Summarizer fields
    session_summary: Optional[str]                    # Current session summary
    conversation_buffer: Annotated[List[Any], add]    # Recent messages buffer
    summarization_metadata: Dict[str, Any]            # Summary stats and info
    needs_summarization: bool                         # Flag for summarization trigger