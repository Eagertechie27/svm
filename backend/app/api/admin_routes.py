from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional

from ..database import get_db
from ..models import user_model

# --- Pydantic Models for API Data Structure ---

class AccessLogResponse(BaseModel):
    timestamp: str
    was_successful: bool
    ip_address: Optional[str]

class UserResponse(BaseModel):
    id: int
    username: str
    status: str
    allowed_start_hour: int
    allowed_end_hour: int
    allowed_latitude: Optional[float]
    allowed_longitude: Optional[float]
    allowed_radius_km: float

class UserUpdate(BaseModel):
    allowed_start_hour: int
    allowed_end_hour: int
    allowed_latitude: Optional[float]
    allowed_longitude: Optional[float]
    allowed_radius_km: float

# --- Router Setup ---
router = APIRouter()

@router.get("/users", response_model=List[UserResponse])
def get_all_users(db: Session = Depends(get_db)):
    """Fetches a list of all registered users."""
    users = db.query(user_model.User).all()
    return users

@router.put("/users/{user_id}", response_model=UserResponse)
def update_user_rules(user_id: int, rules: UserUpdate, db: Session = Depends(get_db)):
    """Updates the context-aware rules for a specific user."""
    db_user = db.query(user_model.User).filter(user_model.User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    db_user.allowed_start_hour = rules.allowed_start_hour
    db_user.allowed_end_hour = rules.allowed_end_hour
    db_user.allowed_latitude = rules.allowed_latitude
    db_user.allowed_longitude = rules.allowed_longitude
    db_user.allowed_radius_km = rules.allowed_radius_km
    
    db.commit()
    db.refresh(db_user)
    return db_user

@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """Deletes a user and all their associated access logs."""
    db_user = db.query(user_model.User).filter(user_model.User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
        
    # First, delete associated logs to avoid foreign key constraint errors
    db.query(user_model.AccessLog).filter(user_model.AccessLog.user_id == user_id).delete()
    
    db.delete(db_user)
    db.commit()
    return

@router.get("/users/{user_id}/logs", response_model=List[AccessLogResponse])
def get_user_logs(user_id: int, db: Session = Depends(get_db)):
    """Fetches the 20 most recent access logs for a specific user."""
    logs = db.query(user_model.AccessLog).filter(user_model.AccessLog.user_id == user_id).order_by(user_model.AccessLog.timestamp.desc()).limit(20).all()
    # Pydantic needs help with the datetime object
    return [{"timestamp": log.timestamp.isoformat(), "was_successful": log.was_successful, "ip_address": log.ip_address} for log in logs]