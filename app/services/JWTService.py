import jwt
import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

class JWTService:
    
    SECRET_KEY = os.getenv("JWT_SECRET_KEY", "siloam-chatbot-secret-key-2025")
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS = 24  #setting 24 jam token habis
    
    @classmethod
    def generate_token(cls, user_data: Dict[str, Any]) -> str:

        # Prepare token payload
        payload = {
            "sub": user_data.get("username"),
            "user_id": user_data.get("user_id"),
            "username": user_data.get("username"),
            "role": user_data.get("role", "user"),
            "iat": datetime.utcnow(), 
            "exp": datetime.utcnow() + timedelta(hours=cls.ACCESS_TOKEN_EXPIRE_HOURS)
        }
        
        token = jwt.encode(payload, cls.SECRET_KEY, algorithm=cls.ALGORITHM)
        return token
    
    @classmethod
    def validate_token(cls, token: str) -> bool:
        try:
            jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])
            return True
        except jwt.ExpiredSignatureError:
            return False
        except jwt.InvalidTokenError:
            return False
    
    @classmethod
    def decode_token(cls, token: str) -> Optional[Dict[str, Any]]:
        try:
            # cecode token and return payload
            payload = jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    @classmethod
    def get_user_from_token(cls, token: str) -> Optional[Dict[str, Any]]:
        payload = cls.decode_token(token)
        if payload:
            return {
                "user_id": payload.get("user_id"),
                "username": payload.get("username"),
                "role": payload.get("role"),
                "exp": payload.get("exp")
            }
        return None
    
    @classmethod
    def is_token_expired(cls, token: str) -> bool:
        try:
            payload = jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])
            exp_timestamp = payload.get("exp")
            if exp_timestamp:
                exp_datetime = datetime.fromtimestamp(exp_timestamp)
                return datetime.utcnow() > exp_datetime
            return True
        except jwt.InvalidTokenError:
            return True