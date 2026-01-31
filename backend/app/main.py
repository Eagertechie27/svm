from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

from .database import engine
from .models import user_model

# Import the new routes
from .api import auth_routes, admin_routes

# This line creates the database tables based on your models
user_model.Base.metadata.create_all(bind=engine)

app = FastAPI(title="VoiceAuth Chain v2")

# --- Middleware ---
origins = ["http://localhost:5173", "http://localhost"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Welcome to the VoiceAuth Chain v2 API!"}

# We will add the API routers in the next phase
# from .api import auth_routes
app.include_router(auth_routes.router, prefix="/api")
app.include_router(auth_routes.router, prefix="/api", tags=["Authentication"])
app.include_router(admin_routes.router, prefix="/api/admin", tags=["Admin"])