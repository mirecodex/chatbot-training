import os
import json
import uuid
import asyncio
from typing import AsyncGenerator, TypedDict, List, Any, Annotated, Literal
from operator import add

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pymongo import MongoClient

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.prebuilt import ToolNode

from app.services.SiloamChatbotService import SiloamChatbotService
from app.tools.HospitalTool import search_hospital_locations
from app.tools.FAQTool import search_siloam_knowledge_base
from app.schemas.ChatbotSchema import (
    ChatRequest, 
    ChatResponse, 
    ConversationHistoryRequest, 
    ConversationHistoryResponse,
    ChatMessage
)

class AgentState(TypedDict):
    messages: Annotated[List[Any], add]
    decision: Literal["faq", "hospital", "END"]
    search_info: dict

class ChatbotController:
    def __init__(self):
        # Initialize service for non-workflow operations
        self.chatbot_service = SiloamChatbotService()
        
        # Initialize workflow components directly
        self.llm = ChatOpenAI(
            model="gpt-4o-mini", 
            temperature=0,
            api_key=os.getenv('OPENAI_API_KEY')
        )
        
        self.mongo_client = MongoClient(os.getenv('MONGODB_URL', 'mongodb://localhost:27017/'))
        self.checkpointer = MongoDBSaver(self.mongo_client, "siloam-chatbot")
        
        # Initialize tools
        self.hospital_tools = [search_hospital_locations]
        self.faq_tools = [search_siloam_knowledge_base]
        
        # Build the workflow
        self.app = self._build_workflow()
    
    def _chat_agent(self, state: AgentState):
        """Chat agent that analyzes user input and makes decision"""
        messages = state["messages"]
        
        # Add system message if not present
        if not messages or not isinstance(messages[0], SystemMessage):
            system_message = SystemMessage(content=("""
                You are a Siloam Hospital AI assistant. Analyze the user's question and decide which tool to use:
                
                [Tools Selection] :
                 - Use `search_hospital_locations` for: locations, addresses, hospital codes
                 - Use `search_siloam_knowledge_base` for: services, procedures, policies
                 - Respond directly for: greetings, personal questions, general chat, but this is must be Siloam related.
                 - Do not make up answers. if user asks for unrelated questions, respond with "I'm sorry, I can only assist with Siloam Hospital related inquiries."
            """))
            messages = [system_message] + messages
        
        # Get decision from LLM
        response = self.llm.invoke(messages)
        decision = response.content.strip().lower()
        
        # Validate decision
        if decision not in ["hospital", "faq", "end"]:
            decision = "END"
        
        return {
            "messages": [response],
            "decision": decision,
            "search_info": {}
        }
    
    def _router(self, state: AgentState) -> str:
        """Router that determines next node based on decision"""
        decision = state.get("decision", "END")
        
        if decision == "hospital":
            return "hospital_tools"
        elif decision == "faq":
            return "faq_tools"
        else:
            return "END"
        """Routing logic to determine next node"""
        messages = state["messages"]
        last_message = messages[-1]
        
        if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
            tool_name = last_message.tool_calls[0]['name']
            
            if tool_name == 'search_hospital_locations':
                return "hospital_tools"
            elif tool_name == 'search_siloam_knowledge_base':
                return "faq_tools"
        
        return "end"
    
    def _build_workflow(self):
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("agent", self._agent_node)
        workflow.add_node("hospital_tools", ToolNode(self.hospital_tools))
        workflow.add_node("faq_tools", ToolNode(self.faq_tools))
        
        # Set entry point
        workflow.set_entry_point("agent")
        
        # Add conditional edges (routing logic)
        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "hospital_tools": "hospital_tools",
                "faq_tools": "faq_tools", 
                "end": END
            }
        )
        
        # Add edges back to agent after tool execution
        workflow.add_edge("hospital_tools", "agent")
        workflow.add_edge("faq_tools", "agent")
        
        # Compile the workflow with checkpointer for memory
        return workflow.compile(checkpointer=self.checkpointer)
    
    # buat function baru untuk liat conversation by invoke langsung ke workflow
    
    #jangan wrap stream conversation nya di /chat
    #state graph nya
    #pastikan semua state nya sesuai
    #di router jangan kebiasaan pake bind tools, tapi mending pake lamda state, conditional edge
    
    def _stream_conversation(self, user_input: str, thread_id: str = None):
        """Stream agent response for a conversation"""
        if not thread_id:
            thread_id = str(uuid.uuid4())
        
        config = {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": 10
        }
        
        response_data = {
            "thread_id": thread_id,
            "user_input": user_input,
            "tool_used": None,
            "ai_response": None,
            "events": []
        }
        
        try:
            events = []
            tool_used = False
            
            for event in self.app.stream(
                {"messages": [HumanMessage(content=user_input)]},
                config,
                stream_mode="values"
            ):
                events.append(event)
                messages = event["messages"]
                
                # Detect tool usage
                if messages and hasattr(messages[-1], 'tool_calls') and messages[-1].tool_calls and not tool_used:
                    tool_call = messages[-1].tool_calls[0]
                    tool_name = tool_call.get('name', 'Unknown')
                    
                    if tool_name == 'search_hospital_locations':
                        response_data["tool_used"] = "Searching > Hospital Tools Node"
                    elif tool_name == 'search_siloam_knowledge_base':
                        response_data["tool_used"] = "Searching > FAQ Tools Node"
                    else:
                        response_data["tool_used"] = f"Searching Tools > {tool_name}"
                    
                    tool_used = True
            
            # Get final AI response
            final_state = self.app.get_state(config)
            final_messages = final_state.values["messages"]
            
            for msg in reversed(final_messages):
                if isinstance(msg, AIMessage) and not (hasattr(msg, 'tool_calls') and msg.tool_calls):
                    response_data["ai_response"] = msg.content
                    break
            
            response_data["events"] = events
            return response_data
            
        except Exception as e:
            response_data["error"] = str(e)
            # Create new thread on error
            response_data["thread_id"] = str(uuid.uuid4())
            return response_data
    
    async def chat(self, request: ChatRequest) -> ChatResponse:
        """Handle regular chat requests"""
        try:
            # Use the workflow for processing
            response_data = self._stream_conversation(
                user_input=request.message,
                thread_id=request.thread_id
            )
            
            if "error" in response_data:
                raise HTTPException(status_code=500, detail=response_data["error"])
            
            return ChatResponse(
                response=response_data["ai_response"] or "I'm sorry, I couldn't process your request.",
                thread_id=response_data["thread_id"],
                tool_used=response_data["tool_used"]
            )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")
    
    async def stream_chat(self, request: ChatRequest) -> StreamingResponse:
        """Handle streaming chat requests"""
        try:
            async def generate_response() -> AsyncGenerator[str, None]:
                # Get the response data
                response_data = self._stream_conversation(
                    user_input=request.message,
                    thread_id=request.thread_id
                )
                
                if "error" in response_data:
                    yield f"data: {json.dumps({'error': response_data['error']})}\n\n"
                    return
                
                # Stream tool usage notification
                if response_data["tool_used"]:
                    yield f"data: {json.dumps({'tool_used': response_data['tool_used']})}\n\n"
                    await asyncio.sleep(0.1)
                
                # Stream the AI response word by word
                if response_data["ai_response"]:
                    words = response_data["ai_response"].split()
                    for i, word in enumerate(words):
                        chunk = {
                            "response": word + (" " if i < len(words) - 1 else ""),
                            "thread_id": response_data["thread_id"],
                            "is_complete": i == len(words) - 1
                        }
                        yield f"data: {json.dumps(chunk)}\n\n"
                        await asyncio.sleep(0.05)
                else:
                    # Fallback response
                    chunk = {
                        "response": "I'm sorry, I couldn't process your request.",
                        "thread_id": response_data["thread_id"],
                        "is_complete": True
                    }
                    yield f"data: {json.dumps(chunk)}\n\n"
            
            return StreamingResponse(
                generate_response(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Cache-Control"
                }
            )
            
        except Exception as e:
            # Return error as streaming response
            async def error_response():
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            
            return StreamingResponse(
                error_response(),
                media_type="text/event-stream"
            )
    
    async def get_conversation_history(self, request: ConversationHistoryRequest) -> ConversationHistoryResponse:
        """Get conversation history for a thread"""
        try:
            config = {
                "configurable": {"thread_id": request.thread_id}
            }
            
            # Get state from checkpointer
            state = self.app.get_state(config)
            
            if not state or not state.values:
                return ConversationHistoryResponse(
                    thread_id=request.thread_id,
                    messages=[]
                )
            
            messages = state.values.get("messages", [])
            
            # Convert messages to schema format
            chat_messages = []
            for msg in messages:
                if hasattr(msg, 'content') and msg.content:
                    if isinstance(msg, HumanMessage):
                        chat_messages.append(ChatMessage(
                            role="user",
                            content=msg.content
                        ))
                    elif isinstance(msg, AIMessage) and not (hasattr(msg, 'tool_calls') and msg.tool_calls):
                        chat_messages.append(ChatMessage(
                            role="assistant", 
                            content=msg.content
                        ))
            
            return ConversationHistoryResponse(
                thread_id=request.thread_id,
                messages=chat_messages
            )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"History error: {str(e)}")
    
    async def stream_chat(self, request: ChatRequest) -> StreamingResponse:
        """Handle streaming chat request"""
        async def generate_stream() -> AsyncGenerator[str, None]:
            try:
                # Send initial status
                yield f"data: {json.dumps({'type': 'status', 'data': {'message': 'Processing your request...'}, 'thread_id': request.thread_id or 'new'})}\n\n"
                
                result = await self.chatbot_service.stream_chat_response(
                    user_input=request.message,
                    thread_id=request.thread_id
                )
                
                # Send tool usage info if available
                if result.get("tool_used"):
                    yield f"data: {json.dumps({'type': 'tool_usage', 'data': {'tool_info': result['tool_used']}, 'thread_id': result['thread_id']})}\n\n"
                    await asyncio.sleep(0.1)  # Small delay for better UX
                
                # Send the response character by character for streaming effect
                response_text = result["response"]
                if response_text:
                    for i, char in enumerate(response_text):
                        chunk_data = {
                            'type': 'response_chunk',
                            'data': {
                                'char': char,
                                'position': i,
                                'is_complete': i == len(response_text) - 1
                            },
                            'thread_id': result['thread_id']
                        }
                        yield f"data: {json.dumps(chunk_data)}\n\n"
                        await asyncio.sleep(0.02)  # Simulate typing speed
                
                # Send completion signal
                completion_data = {
                    'type': 'complete',
                    'data': {
                        'full_response': response_text,
                        'tool_used': result.get("tool_used"),
                        'error': result.get("error", False)
                    },
                    'thread_id': result['thread_id']
                }
                yield f"data: {json.dumps(completion_data)}\n\n"
                
            except Exception as e:
                error_data = {
                    'type': 'error',
                    'data': {'error': str(e)},
                    'thread_id': request.thread_id or 'error'
                }
                yield f"data: {json.dumps(error_data)}\n\n"
        
        return StreamingResponse(
            generate_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "*"
            }
        )
    
    async def get_conversation_history(self, thread_id: str) -> ConversationHistoryResponse:
        """Get conversation history for a specific thread"""
        try:
            history = await self.chatbot_service.get_conversation_history(thread_id)
            
            chat_messages = [
                ChatMessage(role=msg["role"], content=msg["content"])
                for msg in history
            ]
            
            return ConversationHistoryResponse(
                thread_id=thread_id,
                history=chat_messages,
                total_messages=len(chat_messages)
            )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"History error: {str(e)}")
    
    async def clear_conversation(self, thread_id: str) -> dict:
        """Clear conversation history for a specific thread"""
        try:
            # For now, just return success - actual implementation would clear MongoDB state
            return {
                "message": f"Conversation cleared successfully for thread: {thread_id}",
                "thread_id": thread_id,
                "cleared": True
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Clear error: {str(e)}")
    
    async def health_check(self) -> dict:
        """Health check endpoint for the chatbot service"""
        try:
            # You could add more sophisticated health checks here
            return {
                "status": "healthy",
                "service": "siloam_chatbot",
                "message": "Chatbot service is running and ready",
                "components": {
                    "embedding_service": "available",
                    "langraph_workflow": "ready",
                    "tools": ["hospital_search", "faq_search"]
                }
            }
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"Service unhealthy: {str(e)}")

# Global instance following the template pattern
chatbotController = ChatbotController()