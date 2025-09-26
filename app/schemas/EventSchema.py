from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from enum import Enum

class EventType(str, Enum):
    """Available event types for agent workflow"""
    # Router events
    ROUTER_ANALYZING = "router_analyzing"
    ROUTER_DECISION = "router_decision"
    
    # Tool events
    FAQ_SEARCHING = "faq_searching"
    FAQ_COMPLETE = "faq_complete"
    HOSPITAL_SEARCHING = "hospital_searching"
    HOSPITAL_COMPLETE = "hospital_complete"
    
    # Response events
    RESPONSE_GENERATING = "response_generating"
    RESPONSE_STREAMING = "response_streaming"
    RESPONSE_COMPLETE = "response_complete"
    
    # Error events
    TOOL_ERROR = "tool_error"
    WORKFLOW_ERROR = "workflow_error"

class AgentEvent(BaseModel):
    """Schema for agent workflow events"""
    event: EventType = Field(..., description="Type of event")
    message: str = Field(..., description="Human readable status message")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional event data")
    thread_id: Optional[str] = Field(default=None, description="Thread identifier")

# Event messages mapping
EVENT_MESSAGES = {
    EventType.ROUTER_ANALYZING: "Analyzing your question...",
    EventType.ROUTER_DECISION: "Determining search strategy...",
    EventType.FAQ_SEARCHING: "Searching knowledge base...",
    EventType.FAQ_COMPLETE: "Knowledge base search completed",
    EventType.HOSPITAL_SEARCHING: "Finding hospital locations...",
    EventType.HOSPITAL_COMPLETE: "Hospital search completed",
    EventType.RESPONSE_GENERATING: "Preparing response...",
    EventType.RESPONSE_STREAMING: "Streaming response...",
    EventType.RESPONSE_COMPLETE: "Response complete",
    EventType.TOOL_ERROR: "Search temporarily unavailable",
    EventType.WORKFLOW_ERROR: "Processing error occurred"
}

def create_event(event_type: EventType, custom_message: Optional[str] = None, 
                metadata: Optional[Dict[str, Any]] = None, thread_id: Optional[str] = None) -> AgentEvent:
    """Helper function to create standardized events"""
    message = custom_message or EVENT_MESSAGES.get(event_type, "Processing...")
    return AgentEvent(
        event=event_type,
        message=message,
        metadata=metadata,
        thread_id=thread_id
    )