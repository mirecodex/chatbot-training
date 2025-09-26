"""
JWT Authentication Middleware for FastAPI
"""
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
import re

from app.services.JWTService import JWTService

class JWTAuthMiddleware:
    def __init__(self):
        self.jwt_service = JWTService()
        self.security = HTTPBearer(auto_error=False)
        
        # public endpoint, no need to use auth
        self.public_endpoints = [
            "/",
            "/docs",
            "/openapi.json",
            "/redoc",
            "/health",
            "/api/v1/auth/login",
            "/api/v1/auth/validate-token",
        ]
        
        # gambahan aja
        self.public_patterns = [
            r"^/static/.*", 
            r"^/favicon\.ico$",
        ]
    
    def is_public_endpoint(self, path: str) -> bool:
        if path in self.public_endpoints:
            return True
        
        for pattern in self.public_patterns:
            if re.match(pattern, path):
                return True
        
        return False
    
    def extract_token_from_header(self, authorization: Optional[str]) -> Optional[str]:
        if not authorization:
            return None
        
        # check if the token is bearer type
        if not authorization.startswith("Bearer "):
            return None
        
        # Extract token
        token = authorization.replace("Bearer ", "").strip()
        return token if token else None
    
    async def authenticate_request(self, request: Request) -> Optional[dict]:
        path = request.url.path
        
        # skip authentication for public endpoints
        if self.is_public_endpoint(path):
            return None
        
        # get authorization header
        authorization = request.headers.get("Authorization")
        
        token = self.extract_token_from_header(authorization)
        
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid authorization header",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        if not self.jwt_service.validate_token(token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        user_info = self.jwt_service.get_user_from_token(token)
        
        if not user_info:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        return user_info
    
    async def __call__(self, request: Request, call_next):
        try:
            user_info = await self.authenticate_request(request)
            
            if user_info:
                request.state.current_user = user_info
                request.state.authenticated = True
            else:
                request.state.current_user = None
                request.state.authenticated = False
            
            # continue to next middleware/endpoint
            response = await call_next(request)
            return response
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Authentication middleware error: {str(e)}"
            )


def get_current_user(request: Request) -> dict:
    if not hasattr(request.state, 'authenticated') or not request.state.authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    return request.state.current_user


def get_current_user_optional(request: Request) -> Optional[dict]:
    if hasattr(request.state, 'authenticated') and request.state.authenticated:
        return request.state.current_user
    return None