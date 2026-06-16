from pydantic import BaseModel, EmailStr
from typing import Optional, List, Any
from datetime import datetime

# --- Auth Schemas ---
class UserBase(BaseModel):
    email: EmailStr

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

# --- Repository Schemas ---
class RepositoryCreate(BaseModel):
    url: str

class RepositoryResponse(BaseModel):
    id: int
    name: str
    url: str
    description: Optional[str] = None
    total_files: int
    total_folders: int
    languages: Optional[Any] = None
    file_tree: Optional[Any] = None
    architecture_summary: Optional[str] = None
    dependencies: Optional[Any] = None
    created_at: datetime

    model_config = {"from_attributes": True}

# --- Chat Schemas ---
class ChatMessageCreate(BaseModel):
    message: str

class ChatMessageResponse(BaseModel):
    id: int
    sender: str
    message: str
    references: Optional[Any] = None
    created_at: datetime

    model_config = {"from_attributes": True}

# --- Activity Schemas ---
class ActivityResponse(BaseModel):
    id: int
    action_type: str
    description: str
    created_at: datetime
    repository_id: Optional[int] = None
    repository_name: Optional[str] = None

    model_config = {"from_attributes": True}

# --- Dashboard Schemas ---
class DashboardStats(BaseModel):
    total_repositories: int
    recent_repositories: List[RepositoryResponse]
    recent_activity: List[ActivityResponse]

# --- Settings Schemas ---
class SettingsResponse(BaseModel):
    email: str
    has_github_token: bool
    has_openai_api_key: bool

class SettingsUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    github_token: Optional[str] = None
    openai_api_key: Optional[str] = None
