import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.models import User, Repository, Activity
from app.schemas.schemas import RepositoryCreate, RepositoryResponse
from app.services.github_parser import analyze_github_repo

router = APIRouter(prefix="/repositories", tags=["repositories"])

def map_repository_to_response(repo: Repository) -> dict:
    """Helper to deserialize JSON strings from the database back to dictionaries/lists."""
    try:
        languages = json.loads(repo.languages) if repo.languages else {}
    except Exception:
        languages = {}

    try:
        file_tree = json.loads(repo.file_tree) if repo.file_tree else []
    except Exception:
        file_tree = []

    try:
        dependencies = json.loads(repo.dependencies) if repo.dependencies else {}
    except Exception:
        dependencies = {}

    return {
        "id": repo.id,
        "name": repo.name,
        "url": repo.url,
        "description": repo.description,
        "total_files": repo.total_files,
        "total_folders": repo.total_folders,
        "languages": languages,
        "file_tree": file_tree,
        "architecture_summary": repo.architecture_summary,
        "dependencies": dependencies,
        "created_at": repo.created_at
    }

@router.post("", response_model=RepositoryResponse, status_code=status.HTTP_201_CREATED)
def create_repository(
    repo_in: RepositoryCreate, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    # Check if this repository URL is already imported for this user
    existing_repo = db.query(Repository).filter(
        Repository.user_id == current_user.id,
        Repository.url == repo_in.url
    ).first()
    if existing_repo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already imported this repository."
        )

    # Trigger GitHub parsing
    try:
        analysis = analyze_github_repo(repo_in.url, current_user.github_token)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while analyzing the repository: {str(e)}"
        )

    db_repo = Repository(
        user_id=current_user.id,
        name=analysis["name"],
        url=repo_in.url,
        description=analysis["description"],
        total_files=analysis["total_files"],
        total_folders=analysis["total_folders"],
        languages=analysis["languages"],
        file_tree=analysis["file_tree"],
        dependencies=analysis["dependencies"],
        architecture_summary=analysis["architecture_summary"]
    )
    db.add(db_repo)
    db.commit()
    db.refresh(db_repo)

    # Log activity
    activity = Activity(
        user_id=current_user.id,
        repository_id=db_repo.id,
        action_type="ADD_REPO",
        description=f"Imported repository '{db_repo.name}'"
    )
    db.add(activity)
    db.commit()

    return map_repository_to_response(db_repo)

@router.get("", response_model=List[RepositoryResponse])
def list_repositories(
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    repos = db.query(Repository).filter(Repository.user_id == current_user.id).order_by(Repository.created_at.desc()).all()
    return [map_repository_to_response(r) for r in repos]

@router.get("/{repo_id}", response_model=RepositoryResponse)
def get_repository(
    repo_id: int, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    repo = db.query(Repository).filter(
        Repository.id == repo_id,
        Repository.user_id == current_user.id
    ).first()
    if not repo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found."
        )
    return map_repository_to_response(repo)

@router.delete("/{repo_id}", status_code=status.HTTP_200_OK)
def delete_repository(
    repo_id: int, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    repo = db.query(Repository).filter(
        Repository.id == repo_id,
        Repository.user_id == current_user.id
    ).first()
    if not repo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found."
        )

    # Save details for activity log before deletion
    repo_name = repo.name

    db.delete(repo)
    db.commit()

    # Log activity
    activity = Activity(
        user_id=current_user.id,
        action_type="DELETE_REPO",
        description=f"Deleted repository '{repo_name}'"
    )
    db.add(activity)
    db.commit()

    return {"message": f"Repository '{repo_name}' deleted successfully."}
