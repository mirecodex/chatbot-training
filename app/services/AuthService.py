"""
Authentication Service for handling user authentication with static credentials
"""
from typing import Optional, Dict, Any
from datetime import datetime
import hashlib

class AuthService:
    STATIC_USERS = {
        "miracle_testing": {
            "password_hash": "a665a45920422f9d417e4867efdc4fb8a04a1f3fff1fa07e998e86f7f7a27ae3",  # "hello" hashed
            "user_id": "1",
            "role": "admin_testing",
            "created_at": "2025-09-25T12:00:00Z"
        }
    }
    
    @classmethod
    def _hash_password(cls, password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()
    
    @classmethod
    def authenticate_user(cls, username: str, password: str) -> Optional[Dict[str, Any]]:
        # Check if username exists
        if username not in cls.STATIC_USERS:
            return None
        
        user_data = cls.STATIC_USERS[username]
        
        password_hash = cls._hash_password(password)
        if password_hash != user_data["password_hash"]:
            return None
        
        return {
            "user_id": user_data["user_id"],
            "username": username,
            "role": user_data["role"],
            "created_at": user_data["created_at"]
        }
    
    @classmethod
    def get_user_by_username(cls, username: str) -> Optional[Dict[str, Any]]:
        if username not in cls.STATIC_USERS:
            return None
        
        user_data = cls.STATIC_USERS[username]
        return {
            "user_id": user_data["user_id"],
            "username": username,
            "role": user_data["role"],
            "created_at": user_data["created_at"]
        }
    
    @classmethod
    def validate_credentials(cls, username: str, password: str) -> bool:
        return cls.authenticate_user(username, password) is not None
    
    @classmethod
    def add_static_user(cls, username: str, password: str, role: str = "user") -> Dict[str, Any]:
        # Generate user ID
        user_id = f"usr_{len(cls.STATIC_USERS) + 1:03d}"
        
        password_hash = cls._hash_password(password)
        
        cls.STATIC_USERS[username] = {
            "password_hash": password_hash,
            "user_id": user_id,
            "role": role,
            "created_at": datetime.utcnow().isoformat() + "Z"
        }
        
        return {
            "user_id": user_id,
            "username": username,
            "role": role,
            "created_at": cls.STATIC_USERS[username]["created_at"]
        }

AuthService.STATIC_USERS["miracle_testing"]["password_hash"] = AuthService._hash_password("password123")