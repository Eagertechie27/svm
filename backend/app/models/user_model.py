from sqlalchemy import Column, Integer, String, Enum as SQLAlchemyEnum, Float, DateTime, ForeignKey, Boolean, BLOB
from sqlalchemy.orm import relationship
from ..database import Base
import enum

class UserStatus(enum.Enum):
    PENDING_ENROLLMENT = "pending_enrollment"
    ENROLLED = "enrolled"
    LOCKED = "locked"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    status = Column(SQLAlchemyEnum(UserStatus), nullable=False, default=UserStatus.PENDING_ENROLLMENT)
    voiceprint_embedding = Column(BLOB, nullable=True)

    # Context-Aware Columns
    allowed_start_hour = Column(Integer, default=0)
    allowed_end_hour = Column(Integer, default=24)
    allowed_latitude = Column(Float, nullable=True)
    allowed_longitude = Column(Float, nullable=True)
    allowed_radius_km = Column(Float, default=5.0)
    lockout_until = Column(DateTime, nullable=True)
    
    logs = relationship("AccessLog", back_populates="user")

class AccessLog(Base):
    __tablename__ = "access_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    timestamp = Column(DateTime, nullable=False)
    was_successful = Column(Boolean, nullable=False)
    ip_address = Column(String, nullable=True)
    
    user = relationship("User", back_populates="logs")