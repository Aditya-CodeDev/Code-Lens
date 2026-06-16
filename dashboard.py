from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Repository, Activity
from app.schemas.schemas import DashboardStats
from app.api.repositories import map_repository_to_response

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

def map_activity_to_response(act: Activity) -> dict:
    return {
        "id": act.id,
        "action_type": act.action_type,
        "description": act.description,
        "created_at": act.created_at,
        "repository_id": act.repository_id,
        "repository_name": act.repository.name if act.repository else None
    }

@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Total repositories
    total_repos = db.query(Repository).filter(Repository.user_id == current_user.id).count()

    # Recent repositories
    recent_repos = db.query(Repository).filter(
        Repository.user_id == current_user.id
    ).order_by(Repository.created_at.desc()).limit(5).all()

    # Recent activities
    recent_activities = db.query(Activity).filter(
        Activity.user_id == current_user.id
    ).order_by(Activity.created_at.desc()).limit(10).all()

    return {
        "total_repositories": total_repos,
        "recent_repositories": [map_repository_to_response(r) for r in recent_repos],
        "recent_activity": [map_activity_to_response(act) for act in recent_activities]
    }
