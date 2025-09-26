"""
Authentication API Routes - v1
"""
from fastapi import APIRouter, Depends, Request, HTTPException
from typing import Dict, Any

from app.controllers.AuthController import AuthController
from app.schemas.AuthSchema import (
    LoginRequest, 
    LoginResponse, 
    TokenValidationRequest, 
    TokenValidationResponse,
    UserInfo
)
from app.middleware.JWTAuthMiddleware import get_current_user, get_current_user_optional

router = APIRouter()

# Initialize controller
auth_controller = AuthController()

@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest) -> LoginResponse:
    """
    Authenticate user and return JWT token
    
    This endpoint accepts username and password, validates credentials,
    and returns a JWT token for accessing protected endpoints.
    
    **Static Credentials:**
    - Username: `miracle_testing`  
    - Password: `password123`
    """
    return await auth_controller.login(request)

@router.post("/validate-token", response_model=TokenValidationResponse)
async def validate_token(request: TokenValidationRequest) -> TokenValidationResponse:
    """
    Validate JWT token and return user information
    
    This endpoint accepts a JWT token and validates it,
    returning user information if the token is valid.
    """
    return await auth_controller.validate_token(request)

@router.get("/me", response_model=UserInfo)
async def get_current_user_info(current_user: Dict[str, Any] = Depends(get_current_user)) -> UserInfo:
    """
    Get current authenticated user information
    
    This endpoint returns information about the currently authenticated user.
    Requires a valid JWT token in the Authorization header.
    """
    return UserInfo(
        user_id=current_user["user_id"],
        username=current_user["username"],
        role=current_user["role"]
    )

@router.post("/refresh", response_model=LoginResponse)
async def refresh_token(request: Request, current_user: Dict[str, Any] = Depends(get_current_user)) -> LoginResponse:
    """
    Refresh JWT token
    
    This endpoint generates a new JWT token with extended expiration time
    using the current valid token.
    """
    # Extract current token from Authorization header
    authorization = request.headers.get("Authorization", "")
    current_token = authorization.replace("Bearer ", "").strip() if authorization.startswith("Bearer ") else ""
    
    if not current_token:
        raise HTTPException(status_code=401, detail="No token provided")
    
    return await auth_controller.refresh_token(current_token)

@router.get("/status")
async def auth_status(current_user: Dict[str, Any] = Depends(get_current_user_optional)) -> Dict[str, Any]:
    """
    Check authentication status
    
    This endpoint returns the current authentication status.
    Does not require authentication.
    """
    if current_user:
        return {
            "authenticated": True,
            "user": {
                "username": current_user["username"],
                "role": current_user["role"]
            }
        }
    else:
        return {
            "authenticated": False,
            "message": "No valid authentication token provided"
        }