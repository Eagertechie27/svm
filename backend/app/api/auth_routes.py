import io
import pickle
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Request
from sqlalchemy.orm import Session
import numpy as np
import librosa  # <-- Added missing import
from pydub import AudioSegment
import noisereduce as nr
import numpy as np
import soundfile as sf
import librosa

# Our application's components
from ..services import speech_service, context_service
from ..database import get_db
from ..models import user_model

# --- Setup ---
router = APIRouter()

# --- Helper Function for Audio ---
def decode_audio(audio_bytes: bytes):
    """Decodes, normalizes, cleans, and trims audio."""
    try:
        audio = AudioSegment.from_file(io.BytesIO(audio_bytes), format="webm")
        audio = audio.set_frame_rate(16000).set_channels(1)

        samples = np.array(audio.get_array_of_samples()).astype(np.float32)
        
        if audio.max > 0:
            y = samples / audio.max
        else:
            y = samples

        y_clean = nr.reduce_noise(y=y, sr=16000)
        
        # --- FIX: Added audio trimming ---
        y_trimmed, _ = librosa.effects.trim(y_clean, top_db=20)
        
        print(f"DEBUG: Audio data range after noise reduction: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
        return y_trimmed, 16000

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not decode audio file: {e}")

# --- API Endpoints ---
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(username: str = Form(...), db: Session = Depends(get_db)):
    """Registers a new user in the system."""
    db_user = db.query(user_model.User).filter(user_model.User.username == username).first()
    if db_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already registered")
    
    new_user = user_model.User(username=username)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": f"User '{username}' created successfully. Awaiting voice enrollment."}

@router.post("/enroll")
async def enroll_voice(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(...),
    audio_file_1: UploadFile = File(...),
    audio_file_2: UploadFile = File(...),
    audio_file_3: UploadFile = File(...)
):
    client_ip = request.client.host

    db_user = db.query(user_model.User).filter(
        user_model.User.username == username
    ).first()

    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")

    if db_user.status == user_model.UserStatus.ENROLLED:
        raise HTTPException(status_code=400, detail="User is already enrolled.")

    try:
        context_service.check_all_contexts(db_user, client_ip, db)

        audio_files = [audio_file_1, audio_file_2, audio_file_3]
        embeddings = []

        for i, audio_file in enumerate(audio_files):
            audio_bytes = await audio_file.read()
            y, sr = decode_audio(audio_bytes)

            print("================================")
            print(f"Sample {i+1}")
            print("Sample rate:", sr)
            print("Audio length:", len(y))
            print("Duration:", len(y) / sr)
            print("================================")

            duration = len(y) / sr
            if duration < 2.0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Sample {i+1} is too short for enrollment ({duration:.2f}s)"
                )

            embedding_bytes = speech_service.generate_embedding(y, sr)
            embeddings.append(pickle.loads(embedding_bytes))


        # Average embeddings
        avg_embedding = np.mean(embeddings, axis=0)
        final_embedding_bytes = pickle.dumps(avg_embedding)

        db_user.status = user_model.UserStatus.ENROLLED
        db_user.voiceprint_embedding = final_embedding_bytes
        db.commit()

        context_service.handle_successful_attempt(db_user, db)

    except HTTPException as e:
        context_service.handle_failed_attempt(db_user, db)
        raise e

    return {
        "message": f"Enrollment for user '{username}' complete. Averaged voiceprint stored."
    }


@router.post("/verify")
async def verify_voice(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(...),
    audio_file: UploadFile = File(...)
):
    client_ip = request.client.host
    db_user = db.query(user_model.User).filter(user_model.User.username == username).first()
    if not db_user or not db_user.voiceprint_embedding:
        raise HTTPException(status_code=404, detail="User not enrolled or voiceprint missing")

    try:
        # --- FIX: Corrected arguments ---
        context_service.check_all_contexts(db_user, client_ip, db)
        
        audio_bytes = await audio_file.read()
        y, sr = decode_audio(audio_bytes)

        if speech_service.get_speech_duration(y, sr) < 1.0: # VAD Check
             raise HTTPException(status_code=401, detail="Verification failed: No clear speech detected.")

        # --- NEW: Custom Anti-Spoofing Check ---
        if speech_service.is_voice_a_spoof_custom(y):
            raise HTTPException(status_code=401, detail="Verification failed: Spoofed voice detected.")

        live_embedding = speech_service.generate_embedding(y, sr)
        is_match = speech_service.verify_similarity(
            stored_embedding_bytes=db_user.voiceprint_embedding,
            live_embedding_bytes=live_embedding
        )

        if not is_match:
            raise HTTPException(status_code=401, detail="Voice verification failed.")

        # --- FIX: Corrected arguments ---
        context_service.handle_successful_attempt(db_user, db)

    except HTTPException as e:
        context_service.handle_failed_attempt(db_user, db)
        raise e

    return {"message": f"Verification successful for user '{username}'."}