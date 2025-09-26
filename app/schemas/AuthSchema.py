from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class LoginRequest(BaseModel):
    username: str = Field(..., description="")
    password: str = Field(..., description="")

class LoginResponse(BaseModel):
    access_token: str = Field(..., description="")
    token_type: str = Field(default="bearer", description="")
    expires_in: int = Field(..., description="")
    user_info: dict = Field(..., description="")

class TokenValidationRequest(BaseModel):
    token: str = Field(..., description="")

class TokenValidationResponse(BaseModel):
    valid: bool = Field(..., description="")
    user_info: Optional[dict] = Field(None, description="")
    message: str = Field(..., description="")

class UserInfo(BaseModel):
    user_id: str = Field(..., description="")
    username: str = Field(..., description="")
    role: str = Field(default="user", description="")
    created_at: Optional[datetime] = Field(None, description="")

class AuthError(BaseModel):
    error: str = Field(..., description="")
    message: str = Field(..., description="")
    status_code: int = Field(..., description="")