from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Activity
from app.schemas.schemas import SettingsResponse, SettingsUpdate
from app.core.security import get_password_hash

router = APIRouter(prefix="/settings", tags=["settings"])

@router.get("", response_model=SettingsResponse)
def get_settings(current_user: User = Depends(get_current_user)):
    return {
        "email": current_user.email,
        "has_github_token": bool(current_user.github_token),
        "has_openai_api_key": bool(current_user.openai_api_key)
    }

@router.put("", response_model=SettingsResponse)
def update_settings(
    settings_in: SettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Update email
    if settings_in.email:
        # Check if email is already taken
        if settings_in.email != current_user.email:
            existing = db.query(User).filter(User.email == settings_in.email).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This email address is already in use."
                )
            current_user.email = settings_in.email

    # Update password
    if settings_in.password:
        current_user.hashed_password = get_password_hash(settings_in.password)

    # Update GitHub Token (if provided as empty string, delete it)
    if settings_in.github_token is not None:
        token = settings_in.github_token.strip()
        current_user.github_token = token if token else None

    # Update OpenAI API Key (if provided as empty string, delete it)
    if settings_in.openai_api_key is not None:
        key = settings_in.openai_api_key.strip()
        current_user.openai_api_key = key if key else None

    db.commit()
    db.refresh(current_user)

    # Log activity
    activity = Activity(
        user_id=current_user.id,
        action_type="UPDATE_SETTINGS",
        description="Updated account settings and credentials"
    )
    db.add(activity)
    db.commit()

    return {
        "email": current_user.email,
        "has_github_token": bool(current_user.github_token),
        "has_openai_api_key": bool(current_user.openai_api_key)
    }
