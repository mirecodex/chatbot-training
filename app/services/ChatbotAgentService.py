"""
Chatbot Agent Service containing all agent logic and node implementations
"""

import os
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_openai import ChatOpenAI

from app.models.AgentState import AgentState
from app.tools.HospitalTool import search_hospital_locations, hospital_tools_node
from app.tools.FAQTool import search_siloam_knowledge_base, faq_tools_node
from app.schemas.RouterSchema import ROUTER_JSON_SCHEMA
from app.services.SummarizerService import summarizerService

class ChatbotAgentService:
    
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-4o-mini", 
            temperature=0,
            api_key=os.getenv('OPENAI_API_KEY')
        )
        
        # Router setup
        self.router_parser = JsonOutputParser(schema=ROUTER_JSON_SCHEMA)
        self.router_prompt = ChatPromptTemplate.from_messages([
            ("system", f"""You are a helpful assistant for Siloam Hospitals. Analyze the user's query and determine what tools are needed.

            Routing Rules:
            - needs_faq: true if asking about services, facilities, procedures, medical info, room types, prices, etc.
            - needs_hospital: true if asking about locations, addresses, specific hospital branches, contact info, etc.
            - Both can be true for compound questions
            - Both can be false for general greetings, unrelated questions, OR MEMORY/CONVERSATION HISTORY questions
            
            IMPORTANT: If user is asking about previous conversation that he make or same questions with the first questions, 
            set BOTH needs_faq=false and needs_hospital=false because the answer is in conversation history, not in external tools.
            
            {self.router_parser.get_format_instructions()}
            
            Return JSON with: needs_faq (boolean), needs_hospital (boolean)"""),
            "{messages}"
        ])
        # chain router prompt with parser
        self.router_chain = self.router_prompt | self.llm | self.router_parser
        
        # Response generator prompt using messages placeholder
        self.response_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful assistant for Siloam Hospitals. Generate a comprehensive response based on the search results and conversation history.

            Guidelines:
            - ALWAYS use and reference the search results when they are provided - don't say "no information available" if search results contain relevant data
            - For hospital location questions: if search results show hospitals, provide the specific hospital names, addresses, and locations mentioned
            - For FAQ questions: use the detailed information from search results to give comprehensive answers
            - If user asks about previous conversation, refer directly to the conversation history 
            - Be conversational and friendly while being specific and helpful
            - When hospital search results are provided, present them clearly with names and addresses
            - If multiple types of information are requested, address all aspects using the search results"""),
            "{messages}"
        ])
    

    
    def _trim_conversation_context(self, messages, max_messages=10):
        """
        Trim conversation to prevent context length overflow
        Keep recent messages and always preserve the first system message if any
        """
        if len(messages) <= max_messages:
            return messages
        
        # Keep the most recent max_messages
        return messages[-max_messages:]
    
    def router_node(self, state: AgentState) -> AgentState:
        """Router node that determines what tools are needed"""
        messages = state["messages"]
        
        # Trim conversation to prevent context overflow
        trimmed_messages = self._trim_conversation_context(messages)
        
        try:
            # Use router chain with JSON Output Parser
            # AsyncMongoDBSaver automatically provides full conversation history
            decision_json = self.router_chain.invoke({
                "messages": trimmed_messages,
                "format_instructions": self.router_parser.get_format_instructions()
            })
            
            # Get routing decisions from JsonOutputParser
            needs_faq = decision_json.get("needs_faq", False)
            needs_hospital = decision_json.get("needs_hospital", False)
            
            # Simple routing decisions based on LLM analysis
            decisions = [f"needs_faq: {needs_faq}, needs_hospital: {needs_hospital}"]
            routing_info = []
            
            if needs_faq:
                routing_info.append("route to FAQ search")
            if needs_hospital:
                routing_info.append("route to Hospital search")
            if not needs_faq and not needs_hospital:
                routing_info.append("route to general response (using conversation history)")

            return {
                **state,
                "needs_faq": needs_faq,
                "needs_hospital": needs_hospital,
                "decisions": decisions,
                "routing_info": routing_info
            }
            
        except Exception as e:
            # Simple fallback - let LLM handle it in response_node
            return {
                **state,
                "needs_faq": False,
                "needs_hospital": False,
                "decisions": [f"Router error - defaulting to general response: {str(e)}"],
                "routing_info": ["route to general response (fallback)"]
            }
    
    def response_node(self, state: AgentState) -> AgentState:
        """Generate final response using all collected information"""
        messages = state["messages"].copy()
        faq_result = state.get("faq_result", "")
        hospital_result = state.get("hospital_result", "")
        
        # Trim conversation to prevent context overflow
        trimmed_messages = self._trim_conversation_context(messages)
        
        try:
            # Create a separate context for the LLM without polluting conversation history
            context_messages = trimmed_messages.copy()
            
            # Add search results to context (NOT to conversation history)
            if faq_result and faq_result != "No information searched from FAQ":
                context_messages.append(HumanMessage(content=f"FAQ Search Result: {faq_result}"))
            
            if hospital_result and hospital_result != "No hospital information searched":
                context_messages.append(HumanMessage(content=f"Hospital Search Result: {hospital_result}"))
            
            context_messages.append(HumanMessage(content="Please provide a comprehensive response based on the above information."))
            
            response_chain = self.response_prompt | self.llm
            final_response = response_chain.invoke({"messages": context_messages})
            
            ai_message = AIMessage(content=final_response.content)
            
            return {
                **state,
                "messages": messages + [ai_message]  # Keep original messages + only AI response
            }
            
        except Exception as e:
            # Fallback response
            fallback_response = f"Maaf, saya mengalami kesulitan memproses permintaan Anda. Error: {str(e)}"
            ai_message = AIMessage(content=fallback_response)
            
            return {
                **state,
                "messages": messages + [ai_message]
            }
    
    def route_after_faq(self, state: AgentState) -> str:
        """Determine next step after FAQ search"""
        if state.get("needs_hospital", False):
            return "hospital_tools"
        else:
            return "response"
        
    def route_to_tools(self, state: AgentState) -> str:
        """Determine which tools to route to based on router decisions"""
        needs_faq = state.get("needs_faq", False)
        needs_hospital = state.get("needs_hospital", False)
        
        # Priority: if both needed, start with FAQ then hospital via route_after_faq
        if needs_faq:
            return "faq_tools"
        elif needs_hospital:
            return "hospital_tools"
        else:
            return "response"
    
    def summarizer_node(self, state: AgentState) -> AgentState:
        """
        Summarize the conversation session before ending
        Uses LangChain's ConversationSummaryBuffer for intelligent context management
        """
        try:
            messages = state.get("messages", [])
            current_summary = state.get("session_summary")
            
            # Prepare session metadata for comprehensive summary
            session_metadata = {
                "tools_used": state.get("tools_used", []),
                "decisions": state.get("decisions", []),
                "routing_info": state.get("routing_info", []),
                "faq_result": state.get("faq_result", ""),
                "hospital_result": state.get("hospital_result", ""),
                "user_query": state.get("user_query", "")
            }
            
            # Check if summarization is needed
            needs_summarization = summarizerService.should_summarize(messages, current_summary)
            
            if needs_summarization or not current_summary:
                # Create comprehensive session summary
                summary_data = summarizerService.create_session_summary(
                    messages=messages,
                    session_metadata=session_metadata
                )
                
                # Manage context buffer for optimal context window
                updated_summary, recent_messages_buffer = summarizerService.manage_context_buffer(
                    messages=messages,
                    current_summary=current_summary
                )
                
                return {
                    **state,
                    "session_summary": updated_summary,
                    "conversation_buffer": recent_messages_buffer,
                    "summarization_metadata": {
                        "total_messages": summary_data.get("total_messages", len(messages)),
                        "summary_created_at": summary_data.get("summary_created_at"),
                        "buffer_size": len(recent_messages_buffer),
                        "summarization_triggered": True,
                        "metadata": summary_data.get("metadata", {})
                    },
                    "needs_summarization": False
                }
            else:
                # No summarization needed, just update buffer
                recent_messages_buffer = messages[-summarizerService.k:]
                
                return {
                    **state,
                    "conversation_buffer": recent_messages_buffer,
                    "summarization_metadata": {
                        "total_messages": len(messages),
                        "buffer_size": len(recent_messages_buffer),
                        "summarization_triggered": False,
                        "no_summarization_reason": "not_needed"
                    },
                    "needs_summarization": False
                }
                
        except Exception as e:
            # Fallback handling
            messages = state.get("messages", [])
            fallback_buffer = messages[-10:] if messages else []
            
            return {
                **state,
                "session_summary": f"Session completed with {len(messages)} messages",
                "conversation_buffer": fallback_buffer,
                "summarization_metadata": {
                    "total_messages": len(messages),
                    "buffer_size": len(fallback_buffer),
                    "summarization_triggered": False,
                    "error": f"Summarization failed: {str(e)}",
                    "fallback_used": True
                },
                "needs_summarization": False
            }