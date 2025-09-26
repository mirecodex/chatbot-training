"""
Health check routes
"""
from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Siloam Chatbot API",
        "version": "1.0.0",
        "authentication": "JWT enabled"
    }

@router.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Siloam Chatbot API with JWT Authentication",
        "docs": "/docs",
        "authentication": {
            "login": "/api/v1/auth/login",
            "credentials": {
                "username": "miracle_testing",
                "password": "password123"
            }
        }
    }