"""
Authentication Controller for handling authentication endpoints
"""
from fastapi import HTTPException, status
from datetime import datetime

from app.services.JWTService import JWTService
from app.services.AuthService import AuthService
from app.schemas.AuthSchema import (
    LoginRequest, 
    LoginResponse, 
    TokenValidationRequest, 
    TokenValidationResponse,
    AuthError,
    UserInfo
)

class AuthController:    
    def __init__(self):
        self.jwt_service = JWTService()
        self.auth_service = AuthService()
    
    async def login(self, request: LoginRequest) -> LoginResponse:
        try:
            # request body
            user_data = self.auth_service.authenticate_user(
                username=request.username,
                password=request.password
            )
            
            if not user_data:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid username or password"
                )
            
            # kalau valid, dia langsung generate token
            token = self.jwt_service.generate_token(user_data)
            
            user_info = {
                "user_id": user_data["user_id"],
                "username": user_data["username"],
                "role": user_data["role"],
                "login_time": datetime.utcnow().isoformat() + "Z"
            }
            
            return LoginResponse(
                access_token=token,
                token_type="bearer",
                expires_in=self.jwt_service.ACCESS_TOKEN_EXPIRE_HOURS,
                user_info=user_info
            )
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Authentication error: {str(e)}"
            )
    
    async def validate_token(self, request: TokenValidationRequest) -> TokenValidationResponse:
        try:
            # validate token
            is_valid = self.jwt_service.validate_token(request.token)
            
            if not is_valid:
                return TokenValidationResponse(
                    valid=False,
                    user_info=None,
                    message="Token is invalid or expired"
                )
            
            # get user info from token
            user_info = self.jwt_service.get_user_from_token(request.token)
            
            return TokenValidationResponse(
                valid=True,
                user_info=user_info,
                message="Token is valid"
            )
            
        except Exception as e:
            return TokenValidationResponse(
                valid=False,
                user_info=None,
                message=f"Token validation error: {str(e)}"
            )
    
    async def get_current_user(self, token: str) -> UserInfo:
        try:
            # Validate and decode token
            user_data = self.jwt_service.get_user_from_token(token)
            
            if not user_data:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired token"
                )
            
            return UserInfo(
                user_id=user_data["user_id"],
                username=user_data["username"],
                role=user_data["role"]
            )
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error getting user info: {str(e)}"
            )
    
    # gapake refresh token dulu
    
    # async def refresh_token(self, current_token: str) -> LoginResponse:
    #     """
    #     Refresh JWT token (generate new token with extended expiration)
        
    #     Args:
    #         current_token: Current JWT token
            
    #     Returns:
    #         LoginResponse: New token and user info
            
    #     Raises:
    #         HTTPException: If current token is invalid
    #     """
    #     try:
    #         # Validate current token
    #         user_data = self.jwt_service.get_user_from_token(current_token)
            
    #         if not user_data:
    #             raise HTTPException(
    #                 status_code=status.HTTP_401_UNAUTHORIZED,
    #                 detail="Invalid or expired token"
    #             )
            
    #         # Get full user data
    #         full_user_data = self.auth_service.get_user_by_username(user_data["username"])
            
    #         if not full_user_data:
    #             raise HTTPException(
    #                 status_code=status.HTTP_404_NOT_FOUND,
    #                 detail="User not found"
    #             )
            
    #         # Generate new token
    #         new_token = self.jwt_service.generate_token(full_user_data)
            
    #         # Prepare user info
    #         user_info = {
    #             "user_id": full_user_data["user_id"],
    #             "username": full_user_data["username"],
    #             "role": full_user_data["role"],
    #             "refresh_time": datetime.utcnow().isoformat() + "Z"
    #         }
            
    #         return LoginResponse(
    #             access_token=new_token,
    #             token_type="bearer",
    #             expires_in=self.jwt_service.ACCESS_TOKEN_EXPIRE_HOURS,
    #             user_info=user_info
    #         )
            
    #     except HTTPException:
    #         raise
    #     except Exception as e:
    #         raise HTTPException(
    #             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    #             detail=f"Token refresh error: {str(e)}"
    #         )