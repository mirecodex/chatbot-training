from fastapi import APIRouter, HTTPException, Depends
from app.controllers.ChatbotController import chatbotController
from app.schemas.ChatbotSchema import (
    ChatRequest, 
    ChatResponse, 
    ConversationHistoryRequest,
    ConversationHistoryResponse
)
from app.middleware.JwtMiddleware import JwtMiddleware
from typing import Annotated

# Initialize JWT dependency
jwt_dependency = JwtMiddleware()

#pakai fastapi streaming response, tetap akan ngebind controller > StreamingResponse(controller), nanti pakai yield juga

router = APIRouter()

@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(jwt_dependency)])
async def chat_endpoint(request: ChatRequest):
    try:
        return await chatbotController.chat(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")

@router.post("/stream", dependencies=[Depends(jwt_dependency)])
async def stream_chat_endpoint(request: ChatRequest):
    try:
        return await chatbotController.stream_chat(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Stream chat error: {str(e)}")

@router.get("/history/{thread_id}", response_model=ConversationHistoryResponse, dependencies=[Depends(jwt_dependency)])
async def get_conversation_history_endpoint(thread_id: str):
    try:
        request = ConversationHistoryRequest(thread_id=thread_id)
        return await chatbotController.get_conversation_history(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"History error: {str(e)}")

@router.delete("/history/{thread_id}", dependencies=[Depends(jwt_dependency)])
async def clear_conversation_endpoint(thread_id: str):
    try:
        return await chatbotController.clear_conversation(thread_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Clear conversation error: {str(e)}")

@router.get("/health")
async def chatbot_health_check():
    try:
        return await chatbotController.health_check()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check error: {str(e)}")