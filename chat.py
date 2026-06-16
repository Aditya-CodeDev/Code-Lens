import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Repository, ChatMessage, Activity
from app.schemas.schemas import ChatMessageCreate, ChatMessageResponse
from app.services.ai_service import answer_repository_query

router = APIRouter(prefix="/repositories", tags=["chat"])

def map_chat_message_to_response(msg: ChatMessage) -> dict:
    """Helper to convert JSON strings of references to python list."""
    try:
        references = json.loads(msg.references) if msg.references else []
    except Exception:
        references = []
    return {
        "id": msg.id,
        "sender": msg.sender,
        "message": msg.message,
        "references": references,
        "created_at": msg.created_at
    }

@router.post("/{repo_id}/chat", response_model=ChatMessageResponse)
def ask_repository_question(
    repo_id: int,
    message_in: ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Fetch repository and check permissions
    repo = db.query(Repository).filter(
        Repository.id == repo_id,
        Repository.user_id == current_user.id
    ).first()
    if not repo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found."
        )

    # 1. Save user's message
    user_msg = ChatMessage(
        repository_id=repo_id,
        user_id=current_user.id,
        sender="user",
        message=message_in.message,
        references="[]"
    )
    db.add(user_msg)
    db.commit()

    # Prepare repository details for the AI engine
    repo_details = {
        "name": repo.name,
        "description": repo.description,
        "languages": repo.languages,
        "file_tree": repo.file_tree,
        "dependencies": repo.dependencies,
        "architecture_summary": repo.architecture_summary
    }

    # 2. Get AI answer
    ai_answer = answer_repository_query(
        prompt=message_in.message,
        repo_details=repo_details,
        user_openai_key=current_user.openai_api_key
    )

    # 3. Save AI's response
    ai_msg = ChatMessage(
        repository_id=repo_id,
        user_id=current_user.id,
        sender="ai",
        message=ai_answer["message"],
        references=json.dumps(ai_answer.get("references", []))
    )
    db.add(ai_msg)
    db.commit()
    db.refresh(ai_msg)

    # Log activity
    activity = Activity(
        user_id=current_user.id,
        repository_id=repo_id,
        action_type="CHAT",
        description=f"Asked AI about repository '{repo.name}': '{message_in.message[:30]}...'"
    )
    db.add(activity)
    db.commit()

    return map_chat_message_to_response(ai_msg)

@router.get("/{repo_id}/chat/messages", response_model=List[ChatMessageResponse])
def get_chat_history(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Fetch repository and check permissions
    repo = db.query(Repository).filter(
        Repository.id == repo_id,
        Repository.user_id == current_user.id
    ).first()
    if not repo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found."
        )

    messages = db.query(ChatMessage).filter(
        ChatMessage.repository_id == repo_id,
        ChatMessage.user_id == current_user.id
    ).order_by(ChatMessage.created_at.asc()).all()

    return [map_chat_message_to_response(msg) for msg in messages]
