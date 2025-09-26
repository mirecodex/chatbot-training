from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum

class ChatMessage(BaseModel):
    role: str = Field(..., description="")
    content: str = Field(..., description="")

class ChatRequest(BaseModel):
    message: str = Field(..., description="")
    thread_id: Optional[str] = Field(None, description="")

class ChatResponse(BaseModel):
    response: str = Field(..., description="")
    thread_id: str = Field(..., description="")
    decision: List[str] = Field(default=[], description="Sequential decisions made by workflow ['faq', 'hospital']")
    routing: List[str] = Field(default=[], description="")
    tools_used: List[str] = Field(default=[], description="")
    # summarizer_info: Optional[Dict[str, Any]] = Field(None, description="Information about summarization process")
    # error: Optional[bool] = Field(False, description="Whether an error occurred")

class ChatbotResponse(BaseModel):
    message: str = Field(..., description="")
    thread_id: str = Field(..., description="")
    tool_info: Optional[str] = Field(None, description="")
    timestamp: Optional[str] = Field(None, description="")

class ConversationHistoryRequest(BaseModel):
    thread_id: str = Field(..., description="")

class ConversationHistoryResponse(BaseModel):
    thread_id: str = Field(..., description="Thread ID")
    messages: List[ChatMessage] = Field(..., description="List of messages in the conversation")

class StreamChatResponse(BaseModel):
    type: str = Field(..., description="Type of stream event: 'tool_usage', 'response', 'error'")
    data: Dict[str, Any] = Field(..., description="Event data")
    thread_id: str = Field(..., description="Thread ID for the conversation")