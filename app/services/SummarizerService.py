import os
from typing import List, Dict, Any, Optional, Tuple
from langchain.memory import ConversationSummaryBufferMemory
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_openai import ChatOpenAI
from datetime import datetime
import json


class SummarizerService:
    def __init__(self, k: int = 10):
        self.k = k
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("Warning: OPENAI_API_KEY not set. Summarizer will use fallback mode.")
            self.llm = None
        else:
            self.llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                api_key=api_key
            )
        
        if self.llm:
            self.memory = ConversationSummaryBufferMemory(
                llm=self.llm,
                max_token_limit=2000,  # asdjust sesuai kebutuhan
                return_messages=True,
                k=self.k
            )
        else:
            self.memory = None
    
    def should_summarize(self, messages: List[BaseMessage], 
                        current_summary: Optional[str] = None) -> bool:
        # Always summarize if we have more than k messages and no current summary
        if len(messages) > self.k and not current_summary:
            return True
            
        # Summarize if we have significantly more messages than buffer size
        if len(messages) > self.k * 2:
            return True
            
        # Check token count (rough estimation)
        total_chars = sum(len(msg.content) for msg in messages if hasattr(msg, 'content'))
        if total_chars > 8000:
            return True
            
        return False
    
    def create_session_summary(self, messages: List[BaseMessage], 
                             session_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        # If no LLM available, use fallback immediately
        if not self.llm or not self.memory:
            return self._create_fallback_summary(messages, session_metadata)
            
        try:
            # Clear previous memory state
            self.memory.clear()
            
            # Add messages to memory buffer
            for message in messages:
                if isinstance(message, HumanMessage):
                    self.memory.chat_memory.add_user_message(message.content)
                elif isinstance(message, AIMessage):
                    self.memory.chat_memory.add_ai_message(message.content)
            
            # Get the summary and buffer from memory
            summary = self.memory.predict_new_summary(
                messages=self.memory.chat_memory.messages,
                existing_summary=""
            )
            
            # Get recent messages (buffer)
            buffer_messages = self.memory.chat_memory.messages[-self.k:]
            
            # Create comprehensive summary
            summary_data = {
                "session_summary": summary,
                "recent_messages": [
                    {
                        "role": "user" if isinstance(msg, HumanMessage) else "assistant",
                        "content": msg.content,
                        "timestamp": datetime.now().isoformat()
                    }
                    for msg in buffer_messages
                ],
                "total_messages": len(messages),
                "summary_created_at": datetime.now().isoformat(),
                "metadata": self._extract_session_metadata(messages, session_metadata)
            }
            
            return summary_data
            
        except Exception as e:
            # Fallback summary creation
            return self._create_fallback_summary(messages, session_metadata)
    
    def manage_context_buffer(self, messages: List[BaseMessage], 
                            current_summary: Optional[str] = None) -> Tuple[str, List[BaseMessage]]:
        # If no LLM available, use simple fallback
        if not self.llm or not self.memory:
            if not self.should_summarize(messages, current_summary):
                return current_summary or "", messages[-self.k:]
            
            # Create simple summary without LangChain
            simple_summary = f"Conversation with {len(messages)} messages about hospital and FAQ topics."
            return simple_summary, messages[-self.k:]
            
        try:
            if not self.should_summarize(messages, current_summary):
                # No summarization needed, return recent messages only
                return current_summary or "", messages[-self.k:]
            
            # Clear and rebuild memory
            self.memory.clear()
            
            # Add existing summary if available
            if current_summary:
                self.memory.moving_summary_buffer = current_summary
            
            # Add all messages to memory
            for message in messages:
                if isinstance(message, HumanMessage):
                    self.memory.chat_memory.add_user_message(message.content)
                elif isinstance(message, AIMessage):
                    self.memory.chat_memory.add_ai_message(message.content)
            
            # Get updated summary and recent messages
            updated_summary = self.memory.moving_summary_buffer
            recent_messages = self.memory.chat_memory.messages[-self.k:]
            
            return updated_summary, recent_messages
            
        except Exception as e:
            # Fallback to simple truncation
            return current_summary or "", messages[-self.k:]
    
    def _extract_session_metadata(self, messages: List[BaseMessage], 
                                session_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Extract relevant metadata from the session"""
        metadata = {
            "conversation_length": len(messages),
            "user_messages": len([msg for msg in messages if isinstance(msg, HumanMessage)]),
            "ai_messages": len([msg for msg in messages if isinstance(msg, AIMessage)]),
            "session_type": "hospital_faq_chat",
        }
        
        # Add external metadata if provided
        if session_metadata:
            metadata.update({
                "tools_used": session_metadata.get("tools_used", []),
                "routing_decisions": session_metadata.get("decisions", []),
                "search_results_used": {
                    "faq_searches": "faq_result" in session_metadata,
                    "hospital_searches": "hospital_result" in session_metadata
                }
            })
            
        return metadata
    
    def _create_fallback_summary(self, messages: List[BaseMessage], 
                                session_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a basic fallback summary when LangChain memory fails"""
        try:
            # Simple extractive summary
            user_questions = [msg.content for msg in messages if isinstance(msg, HumanMessage)]
            ai_responses = [msg.content for msg in messages if isinstance(msg, AIMessage)]
            
            summary = f"Conversation with {len(user_questions)} user questions about hospital and FAQ topics. "
            if user_questions:
                summary += f"Main topics discussed: {', '.join(user_questions[:3])}..."
            
            return {
                "session_summary": summary,
                "recent_messages": [
                    {
                        "role": "user" if isinstance(msg, HumanMessage) else "assistant",
                        "content": msg.content[:200] + "..." if len(msg.content) > 200 else msg.content,
                        "timestamp": datetime.now().isoformat()
                    }
                    for msg in messages[-self.k:]
                ],
                "total_messages": len(messages),
                "summary_created_at": datetime.now().isoformat(),
                "metadata": self._extract_session_metadata(messages, session_metadata),
                "fallback": True
            }
        except Exception:
            return {
                "session_summary": f"Conversation session with {len(messages)} messages",
                "recent_messages": [],
                "total_messages": len(messages),
                "summary_created_at": datetime.now().isoformat(),
                "metadata": {"error": "Failed to create summary"},
                "fallback": True
            }
    
    def get_context_for_response(self, summary_data: Dict[str, Any]) -> str:
        context_parts = []
        
        # Add session summary if available
        if summary_data.get("session_summary"):
            context_parts.append(f"Conversation Summary: {summary_data['session_summary']}")
        
        # Add recent messages context
        recent_messages = summary_data.get("recent_messages", [])
        if recent_messages:
            context_parts.append("Recent conversation:")
            for msg in recent_messages[-5:]:  # Last 5 for context
                role = msg["role"]
                content = msg["content"][:200] + "..." if len(msg["content"]) > 200 else msg["content"]
                context_parts.append(f"{role.title()}: {content}")
        
        return "\n".join(context_parts)


# Create global instance
summarizerService = SummarizerService(k=10)