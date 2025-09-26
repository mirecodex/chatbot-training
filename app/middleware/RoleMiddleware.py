from fastapi import HTTPException, status, Depends

class RoleMiddleware:
    def __new__(cls, role: str, security_func: callable):
        async def dependency(user_roles_str: str = Depends(security_func)):
            if not any(r in user_roles_str.split(',') for r in role.split(',')):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, 
                    detail={"msg": "User does not have the required role"},
                    headers={"Authorization": "Bearer"},
                )
            return user_roles_str
        return dependency
