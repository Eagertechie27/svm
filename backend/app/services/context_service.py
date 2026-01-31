from fastapi import HTTPException
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import requests
from geopy.distance import geodesic
from ..models.user_model import User, AccessLog

# --- Rule Constants ---
RATE_LIMIT_MINUTES = 5
RATE_LIMIT_ATTEMPTS = 10
FAILED_ATTEMPTS_LIMIT = 3
LOCKOUT_MINUTES = 15

# --- Main Context Check Function ---
def check_all_contexts(user: User, ip_address: str, db: Session):
    """Runs all context checks in order. Raises HTTPException on failure."""
    log_attempt(user, ip_address, False, db) # Log every attempt as a failure initially

    #_check_lockout(user)#
    _check_rate_limit(user, db)
    _check_time_of_day(user)
    # _check_location(user, ip_address) # We can enable this later

def log_attempt(user: User, ip_address: str, success: bool, db: Session):
    """Logs an access attempt."""
    new_log = AccessLog(user_id=user.id, timestamp=datetime.utcnow(), was_successful=success, ip_address=ip_address)
    db.add(new_log)
    db.commit()

def handle_failed_attempt(user: User, db: Session):
    """Checks for consecutive failures and applies a lockout if needed."""
    recent_failures = db.query(AccessLog).filter(AccessLog.user_id == user.id).order_by(AccessLog.timestamp.desc()).limit(FAILED_ATTEMPTS_LIMIT).all()
    if len(recent_failures) == FAILED_ATTEMPTS_LIMIT and all(not log.was_successful for log in recent_failures):
        user.lockout_until = datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
        db.commit()
        print(f"User {user.username} locked out for {LOCKOUT_MINUTES} minutes.")

def handle_successful_attempt(user: User, db: Session):
    """Updates the latest log entry to be successful."""
    latest_log = db.query(AccessLog).filter(AccessLog.user_id == user.id).order_by(AccessLog.timestamp.desc()).first()
    if latest_log:
        latest_log.was_successful = True
        db.commit()

# --- Individual Check Helpers ---
def _check_lockout(user: User):
    if user.lockout_until and datetime.utcnow() < user.lockout_until:
        raise HTTPException(status_code=403, detail="Account is temporarily locked due to too many failed attempts.")

def _check_time_of_day(user: User):
    current_hour = datetime.now().hour
    if not (user.allowed_start_hour <= current_hour < user.allowed_end_hour):
        raise HTTPException(status_code=403, detail="Access denied: Operation not allowed at this time.")

def _check_rate_limit(user: User, db: Session):
    time_limit = datetime.utcnow() - timedelta(minutes=RATE_LIMIT_MINUTES)
    recent_attempts = db.query(AccessLog).filter(AccessLog.user_id == user.id, AccessLog.timestamp > time_limit).count()
    if recent_attempts > RATE_LIMIT_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many requests. Please try again later.")

def _check_location(user: User, ip_address: str):
    if not user.allowed_latitude or not user.allowed_longitude:
        return
    try:
        response = requests.get(f"https://ipapi.co/{ip_address}/json/").json()
        current_coords = (response.get("latitude"), response.get("longitude"))
        if not all(current_coords):
            raise ValueError("Could not determine current location from IP.")
        home_coords = (user.allowed_latitude, user.allowed_longitude)
        distance = geodesic(home_coords, current_coords).kilometers
        if distance > user.allowed_radius_km:
            raise HTTPException(status_code=403, detail="Access denied: Request from an unauthorized location.")
    except Exception as e:
        print(f"Location check failed: {e}")
        raise HTTPException(status_code=500, detail="Could not verify your location.")