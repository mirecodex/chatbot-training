import os
import json
import uuid
import asyncio
from typing import AsyncGenerator
from dotenv import load_dotenv

load_dotenv()

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.mongodb import AsyncMongoDBSaver

from app.services.SiloamChatbotService import SiloamChatbotService
from app.services.ChatbotAgentService import ChatbotAgentService
from app.tools.FAQTool import faq_tools_node
from app.tools.HospitalTool import hospital_tools_node
from app.schemas.ChatbotSchema import (
    ChatRequest, 
    ChatResponse, 
    ConversationHistoryRequest, 
    ConversationHistoryResponse,
    ChatMessage
)
from app.models.AgentState import AgentState
    
class ChatbotController:
    def __init__(self):
        """Initialize services and build workflow"""
        self.chatbot_service = SiloamChatbotService()
        self.agent_service = ChatbotAgentService()
        
        self.mongodb_url = os.getenv('MONGODB_URL', 'mongodb://localhost:27017/')
        
        self._checkpointer_cm = None
        self._checkpointer = None
        self.app = None
    
    async def _get_workflow(self):
        if self.app is None:
            if self._checkpointer_cm is None:
                self._checkpointer_cm = AsyncMongoDBSaver.from_conn_string(self.mongodb_url, "siloam-chatbot")
                self._checkpointer = await self._checkpointer_cm.__aenter__()
            
            workflow = StateGraph(AgentState)
            
            workflow.add_node("router", self.agent_service.router_node)
            workflow.add_node("faq_tools", faq_tools_node)
            workflow.add_node("hospital_tools", hospital_tools_node)
            workflow.add_node("response", self.agent_service.response_node)
            workflow.add_node("summarizer", self.agent_service.summarizer_node)
            
            workflow.add_edge(START, "router")
            
            workflow.add_conditional_edges(
                "router",
                self.agent_service.route_to_tools,
                {
                    "faq_tools": "faq_tools",
                    "hospital_tools": "hospital_tools", 
                    "response": "response"
                }
            )
            
            workflow.add_conditional_edges(
                "faq_tools",
                self.agent_service.route_after_faq,
                {
                    "hospital_tools": "hospital_tools",
                    "response": "response"
                }
            )
            workflow.add_edge("hospital_tools", "response")
            workflow.add_edge("response", "summarizer")  # Route to summarizer before END
            workflow.add_edge("summarizer", END)         # Summarizer goes to END
            
            self.app = workflow.compile(checkpointer=self._checkpointer)
            
        return self.app
    
    async def cleanup(self):
        if self._checkpointer_cm is not None:
            await self._checkpointer_cm.__aexit__(None, None, None)
            self._checkpointer_cm = None
            self._checkpointer = None

    async def chat(self, request: ChatRequest) -> ChatResponse:
        try:
            if not request.thread_id:
                request.thread_id = str(uuid.uuid4())
            
            config = {"configurable": {"thread_id": request.thread_id}}
            
            app = await self._get_workflow()
            
            initial_state = {
                "messages": [HumanMessage(content=request.message)],
                "user_query": request.message,
                "needs_faq": False,
                "needs_hospital": False,
                "faq_result": "",
                "hospital_result": "", 
                "decisions": [],
                "routing_info": [],
                "tools_used": [],
                # Summarizer fields
                "session_summary": None,
                "conversation_buffer": [],
                "summarization_metadata": {},
                "needs_summarization": False
            }
            
            final_state = await app.ainvoke(initial_state, config)
            
            # Extract response
            response_message = final_state["messages"][-1].content if final_state["messages"] else "No response generated"
            
            # Prepare summarizer information for response
            summarizer_info = {
                "session_summary_exists": final_state.get("session_summary") is not None,
                "session_summary": final_state.get("session_summary"),
                "conversation_buffer_length": len(final_state.get("conversation_buffer", [])),
                "conversation_buffer": final_state.get("conversation_buffer", []),
                "summarization_triggered": final_state.get("needs_summarization", False),
                "summarization_metadata": final_state.get("summarization_metadata", {})
            }
            
            return ChatResponse(
                response=response_message,
                thread_id=request.thread_id,
                decision=final_state.get("decisions", []),
                routing=final_state.get("routing_info", []),
                tools_used=final_state.get("tools_used", []),
                summarizer_info=summarizer_info
            )
            
        except Exception as e:
            return ChatResponse(
                response=f"Maaf, terjadi kesalahan: {str(e)}",
                thread_id=request.thread_id or str(uuid.uuid4()),
                decision=[f"Error: {str(e)}"],
                routing=["Error routing"],
                tools_used=["Error"],
                summarizer_info={"error": "Summarizer not available due to error"}
            )
            raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")
    
    async def stream_chat(self, request: ChatRequest) -> StreamingResponse:
        if not request.thread_id:
            request.thread_id = str(uuid.uuid4())
        
        async def generate_stream():
            try:
                config = {"configurable": {"thread_id": request.thread_id}}
                
                # Get the workflow with async checkpointer
                app = await self._get_workflow()
                
                initial_state = {
                    "messages": [HumanMessage(content=request.message)],
                    "user_query": request.message,
                    "needs_faq": False,
                    "needs_hospital": False,
                    "faq_result": "",
                    "hospital_result": "", 
                    "decisions": [],
                    "routing_info": [],
                    "tools_used": [],
                    # Summarizer fields
                    "session_summary": None,
                    "conversation_buffer": [],
                    "summarization_metadata": {},
                    "needs_summarization": False
                }
                
                # use as a toggle for change v1/v2 (untuk eksperimental) kalau mau pake v2 set it to true
                USE_ASTREAM_V2 = True
                
                # stream progress indicators and capture natural LLM streaming
                final_state = {}
                
                # first implementation using astream (tapi dia fake streaming)
                
                # async for event in self.app.astream(initial_state, config):
                #     for node_name, node_output in event.items():
                #         if node_name == "response" and "messages" in node_output:
                #             message = node_output["messages"][-1].content
                            
                #             # Artificial word-by-word splitting
                #             words = message.split()
                #             for word in words:
                #                 yield f"data: {json.dumps({'content': word + ' ', 'thread_id': request.thread_id})}\n\n"
                #                 await asyncio.sleep(0.05)
                
                if USE_ASTREAM_V2:
                    # ini kalau pake v2 kita set true
                    async for event in app.astream_events(initial_state, config, version="v2"):
                        event_type = event.get("event")
                        event_name = event.get("name", "")
                        event_data = event.get("data", {})
                        
                        # for debugging v2 event structure
                        # print(f"event: {event_type} | name: {event_name} | data: {list(event_data.keys()) if event_data else 'None'}")
                        
                        if event_type == "on_chain_start":
                            if event_name == "router":
                                yield f"data: {json.dumps({'status': 'V2-Menganalisis pertanyaan Anda...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "faq_tools":
                                yield f"data: {json.dumps({'status': 'V2-Sedang mencari informasi layanan dan fasilitas...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "hospital_tools":
                                yield f"data: {json.dumps({'status': 'V2-Sedang mencari informasi lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "response":
                                yield f"data: {json.dumps({'status': 'V2-Sedang merangkum jawaban lengkap...', 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_tool_start":
                            if "faq" in event_name.lower():
                                yield f"data: {json.dumps({'status': 'V2-Mencari informasi FAQ...', 'thread_id': request.thread_id})}\n\n"
                            elif "hospital" in event_name.lower():
                                yield f"data: {json.dumps({'status': 'V2-Mencari lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_llm_start":
                            yield f"data: {json.dumps({'status': 'V2-Memproses dengan AI...', 'thread_id': request.thread_id})}\n\n"
                        
                        # beda di proses chunking streamingnya
                        elif event_type == "on_llm_stream":
                            chunk = event_data.get("chunk", "")
                            if not chunk:
                                chunk = event.get("chunk", "")
                            
                            if hasattr(chunk, 'content'):
                                content = chunk.content
                            else:
                                content = str(chunk)
                            
                            if content:
                                yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_chat_model_stream":
                            chunk = event_data.get("chunk", "") or event.get("chunk", "")
                            if hasattr(chunk, 'content'):
                                content = chunk.content
                            else:
                                content = str(chunk)
                            
                            if content:
                                yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_llm_new_token":
                            token = event_data.get("token", "") or event.get("token", "")
                            if token:
                                yield f"data: {json.dumps({'content': token, 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_chain_end" and event_name == "__start__":
                            final_state = event_data.get("output", {}) or event.get("output", {})
                
                else:
                    # use v1 implementatin if the USE_ASTREAM_V2 is false
                    async for event in app.astream_events(initial_state, config, version="v1"):
                        event_type = event.get("event")
                        event_name = event.get("name", "")
                        event_data = event.get("data", {})
                        
                        # print(f"Event: {event_type}, Name: {event_name}, Data: {list(event_data.keys()) if event_data else 'None'}")  # debugging events jalan
                        
                        # this is for track node execution
                        if event_type == "on_chain_start":
                            if event_name == "router":
                                yield f"data: {json.dumps({'status': 'Menganalisis pertanyaan Anda...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "faq_tools":
                                yield f"data: {json.dumps({'status': 'Sedang mencari informasi layanan dan fasilitas...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "hospital_tools":
                                yield f"data: {json.dumps({'status': 'Sedang mencari informasi lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                            elif event_name == "response":
                                yield f"data: {json.dumps({'status': 'Sedang merangkum jawaban lengkap...', 'thread_id': request.thread_id})}\n\n"
                        
                        # this if for track tool execution
                        elif event_type == "on_tool_start":
                            if "faq" in event_name.lower():
                                yield f"data: {json.dumps({'status': 'Mencari informasi FAQ...', 'thread_id': request.thread_id})}\n\n"
                            elif "hospital" in event_name.lower():
                                yield f"data: {json.dumps({'status': 'Mencari lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                        
                        # this if for track LLM execution start
                        elif event_type == "on_llm_start":
                            yield f"data: {json.dumps({'status': 'Memproses dengan AI...', 'thread_id': request.thread_id})}\n\n"
                        
                        # natural streaming ffrom astream event capture LLM token/chunk streaming events
                        elif event_type == "on_llm_stream":
                            chunk = event_data.get("chunk", "")
                            if hasattr(chunk, 'content'):
                                content = chunk.content
                            else:
                                content = str(chunk)
                            
                            if content:
                                yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                        
                        #event : entering agent untuk recognize biar tampilin ke user, messages
                        # instead of this : {"content": " the", "thread_id": "44a847d0-17cd-4070-9161-da4d0949ee5b"}
                        # better we use : event, messages (untuk labeling)
                        
                        # alternative streaming event types (bisa dipakai sesuai event yang ada)
                        elif event_type == "on_chat_model_stream":
                            chunk = event_data.get("chunk", "")
                            if hasattr(chunk, 'content'):
                                content = chunk.content
                            else:
                                content = str(chunk)
                            
                            if content:
                                yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                        
                        elif event_type == "on_llm_new_token":
                            token = event_data.get("token", "")
                            if token:
                                yield f"data: {json.dumps({'content': token, 'thread_id': request.thread_id})}\n\n"
                        
                        # captusr final state when chain ends
                        elif event_type == "on_chain_end" and event_name == "__start__":
                            final_state = event_data.get("output", {})
                    event_type = event.get("event")
                    event_name = event.get("name", "")
                    event_data = event.get("data", {})
                    
                    # print(f"Event: {event_type}, Name: {event_name}, Data: {list(event_data.keys()) if event data else 'None'}")  # debugging events jalan
                    
                    # this is for track node execution
                    if event_type == "on_chain_start":
                        if event_name == "router":
                            yield f"data: {json.dumps({'status': 'Menganalisis pertanyaan Anda...', 'thread_id': request.thread_id})}\n\n"
                        elif event_name == "faq_tools":
                            yield f"data: {json.dumps({'status': 'Sedang mencari informasi layanan dan fasilitas...', 'thread_id': request.thread_id})}\n\n"
                        elif event_name == "hospital_tools":
                            yield f"data: {json.dumps({'status': 'Sedang mencari informasi lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                        elif event_name == "response":
                            yield f"data: {json.dumps({'status': 'Sedang merangkum jawaban lengkap...', 'thread_id': request.thread_id})}\n\n"
                        elif event_name == "summarizer":
                            yield f"data: {json.dumps({'status': '🔍 Sedang merangkum percakapan...', 'thread_id': request.thread_id})}\n\n"
                    
                    # this if for track tool execution
                    elif event_type == "on_tool_start":
                        if "faq" in event_name.lower():
                            yield f"data: {json.dumps({'status': 'Mencari informasi FAQ...', 'thread_id': request.thread_id})}\n\n"
                        elif "hospital" in event_name.lower():
                            yield f"data: {json.dumps({'status': 'Mencari lokasi rumah sakit...', 'thread_id': request.thread_id})}\n\n"
                    
                    # this if for track LLM execution start
                    elif event_type == "on_llm_start":
                        yield f"data: {json.dumps({'status': 'Memproses dengan AI...', 'thread_id': request.thread_id})}\n\n"
                    
                    # natural streaming ffrom astream event capture LLM token/chunk streaming events
                    elif event_type == "on_llm_stream":
                        chunk = event_data.get("chunk", "")
                        if hasattr(chunk, 'content'):
                            content = chunk.content
                        else:
                            content = str(chunk)
                        
                        if content:
                            yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                    
                    elif event_type == "on_chat_model_stream":
                        chunk = event_data.get("chunk", "")
                        if hasattr(chunk, 'content'):
                            content = chunk.content
                        else:
                            content = str(chunk)
                        
                        if content:
                            yield f"data: {json.dumps({'content': content, 'thread_id': request.thread_id})}\n\n"
                    
                    elif event_type == "on_llm_new_token":
                        token = event_data.get("token", "")
                        if token:
                            yield f"data: {json.dumps({'content': token, 'thread_id': request.thread_id})}\n\n"
                    
                    # capture final state when chain ends
                    elif event_type == "on_chain_end" and event_name == "__start__":
                        final_state = event_data.get("output", {})
                
                # stream intermediate results if available
                if final_state:
                    decisions = final_state.get("decisions", [])
                    if decisions:
                        yield f"data: {json.dumps({'decisions': decisions, 'thread_id': request.thread_id})}\n\n"
                    
                    routing_info = final_state.get("routing_info", [])
                    if routing_info:
                        yield f"data: {json.dumps({'routing': routing_info, 'thread_id': request.thread_id})}\n\n"
                    
                    tools_used = final_state.get("tools_used", [])
                    if tools_used:
                        yield f"data: {json.dumps({'tools_used': tools_used, 'thread_id': request.thread_id})}\n\n"
                    
                    # Show search results
                    faq_result = final_state.get("faq_result", "")
                    if faq_result and faq_result != "No FAQ information searched":
                        yield f"data: {json.dumps({'faq_result': faq_result[:200] + '...', 'thread_id': request.thread_id})}\n\n"
                    
                    hospital_result = final_state.get("hospital_result", "")
                    if hospital_result and hospital_result != "No hospital information searched":
                        yield f"data: {json.dumps({'hospital_result': hospital_result[:200] + '...', 'thread_id': request.thread_id})}\n\n"
                
                # Completion indicator
                yield f"data: {json.dumps({'status': 'Selesai!', 'thread_id': request.thread_id})}\n\n"
                yield f"data: {json.dumps({'content': '[DONE]', 'thread_id': request.thread_id})}\n\n"
                
            except Exception as e:
                yield f"data: {json.dumps({'error': f'Errorrrr... Terjadi kesalahan: {str(e)}', 'thread_id': request.thread_id})}\n\n"
        
        return StreamingResponse(
            generate_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Content-Type": "text/event-stream",
            }
        )
    
    async def get_conversation_history(self, request: ConversationHistoryRequest) -> ConversationHistoryResponse:
        try:
            config = {"configurable": {"thread_id": request.thread_id}}
            
            # Get the workflow with async checkpointer
            app = await self._get_workflow()
            
            state_history = []
            async for state in app.aget_state_history(config):
                if state.values and "messages" in state.values:
                    state_history.append(state.values)
            
            chat_messages = []
            for state in reversed(state_history):
                for message in state["messages"]:
                    if isinstance(message, (HumanMessage, AIMessage)):
                        chat_messages.append(ChatMessage(
                            role="user" if isinstance(message, HumanMessage) else "assistant",
                            content=message.content
                        ))
            
            return ConversationHistoryResponse(
                thread_id=request.thread_id,
                messages=chat_messages
            )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error retrieving conversation history: {str(e)}")

    async def clear_conversation(self, thread_id: str) -> dict:
        """Clear conversation history for a thread"""
        try:
            config = {"configurable": {"thread_id": thread_id}}
            

            db = self.mongo_client["siloam-chatbot"]
            collection = db["checkpoints"]
            
            # Delete all checkpoints for this thread
            result = collection.delete_many({"thread_id": thread_id})
            
            return {
                "thread_id": thread_id,
                "deleted_count": result.deleted_count,
                "message": f"Cleared {result.deleted_count} messages for thread {thread_id}"
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error clearing conversation: {str(e)}")

# Create global instance
chatbotController = ChatbotController()