# schemas.py


from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    avatar: str
    name: str
    
    class Config:
        from_attributes = True

class ChatQuery(BaseModel):
    query: str
    user_id: int

class ChatData(BaseModel):
    parameter: str
    value: float
    unit: str

class ChatSummary(BaseModel):
    totalFloats: int
    avgTemperature: float
    avgSalinity: float
    depthRange: str

class ChatResponse(BaseModel):
    role: str
    content: str
    data: Optional[List[ChatData]] = None
    summary: Optional[ChatSummary] = None
    timestamp: str

class ChatHistoryResponse(BaseModel):
    id: int
    user_id: int
    query: str
    response: str
    timestamp: datetime

