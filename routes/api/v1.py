import app.schemas as schemas
from fastapi import APIRouter, Depends, Security


from app.controllers.SampleController import sampleController
from core.dummy.SimulateQueueController import simulateQueueController
from app.middleware import JwtMiddleware, RoleMiddleware
from routes.api import chatbot
from typing import Annotated

router = APIRouter()

router.include_router(chatbot.router, prefix="/chatbot", tags=["chatbot"])

@router.get("/test")
async def endpoint_test():
    return sampleController.process_input(schemas.SimulateItem(text="Hello"))

@router.get("/profile")
async def get_profile_endpoint(payload: schemas.SimulateItem):
    return sampleController.get_user_profile(payload)

@router.post("/simulate")
async def simulate_endpoint(payload: schemas.SimulateItem):
    return await simulateQueueController.add_queue(user_session_id="test_session", input_item=payload)

@router.post("/check")
async def simulate_check_endpoint(payload: schemas.SimulateItem):
    return await simulateQueueController.get_task_status(task_id=payload.text)
