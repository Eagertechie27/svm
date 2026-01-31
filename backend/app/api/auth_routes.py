import io
import pickle
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Request
from sqlalchemy.orm import Session
import numpy as np
import librosa
import noisereduce as nr
import soundfile as sf

# Try to import pydub, but handle missing ffmpeg gracefully
try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False
    print("Warning: pydub not available. Using librosa/soundfile for audio processing.")

# Our application's components
from ..services import speech_service, context_service
from ..database import get_db
from ..models import user_model

# --- Setup ---
router = APIRouter()

# --- Helper Function for Audio ---
def decode_audio(audio_bytes: bytes):
    """Decodes, normalizes, cleans, and trims audio using multiple fallback methods."""
    
    # Diagnostic: Check what we actually received
    print(f"DEBUG: Audio bytes length: {len(audio_bytes)}")
    if len(audio_bytes) < 100:
        raise HTTPException(status_code=400, detail=f"Audio file too small ({len(audio_bytes)} bytes). Not a valid audio file.")
    
    print(f"DEBUG: First 50 bytes: {audio_bytes[:50]}")
    
    # Check if it's HTML or JSON error response
    first_bytes = audio_bytes[:50].lower()
    if b'<!doctype' in first_bytes or b'<html' in first_bytes:
        raise HTTPException(status_code=400, detail="Received HTML response instead of audio file. Check API endpoint.")
    if b'{"error"' in first_bytes or b'{"message"' in first_bytes:
        raise HTTPException(status_code=400, detail="Received JSON error response instead of audio file.")
    
    # Check for WEBM format (EBML header)
    is_webm = audio_bytes[:4] == b'\x1aE\xdf\xa3'
    if is_webm:
        print("DEBUG: WEBM format detected (EBML header)")
    
    # Method 1: Try librosa/soundfile first (most reliable for WEBM)
    # This is more reliable than pydub when FFmpeg is not available
    try:
        # Reset BytesIO pointer
        audio_buffer = io.BytesIO(audio_bytes)
        audio_buffer.seek(0)
        
        # Try to read with soundfile first
        try:
            y, sr = sf.read(audio_buffer)
        except Exception as sf_error:
            # If soundfile fails, try librosa
            print(f"soundfile failed: {sf_error}, trying librosa...")
            audio_buffer.seek(0)
            y, sr = librosa.load(audio_buffer, sr=16000)
        
        # Ensure mono
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        
        # Normalize
        if np.max(np.abs(y)) > 0:
            y = y / np.max(np.abs(y))
        
        # Apply noise reduction
        y_clean = nr.reduce_noise(y=y, sr=sr)
        
        # Resample to 16kHz if needed
        if sr != 16000:
            y_clean = librosa.resample(y_clean, orig_sr=sr, target_sr=16000)
            sr = 16000
        
        # Trim silence
        y_trimmed, _ = librosa.effects.trim(y_clean, top_db=20)
        
        print(f"DEBUG: Audio decoded with librosa/soundfile. Range: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
        return y_trimmed, sr
        
    except Exception as e1:
        print(f"librosa/soundfile decoding failed: {e1}")
        
        # Method 2: Try pydub with explicit format specification
        if PYDUB_AVAILABLE:
            try:
                # Reset BytesIO pointer
                audio_buffer = io.BytesIO(audio_bytes)
                audio_buffer.seek(0)
                
                # Try format based on detection
                format_to_try = "webm" if is_webm else "wav"
                print(f"Trying pydub with format: {format_to_try}")
                
                audio = AudioSegment.from_file(audio_buffer, format=format_to_try)
                audio = audio.set_frame_rate(16000).set_channels(1)
                samples = np.array(audio.get_array_of_samples()).astype(np.float32)
                
                if audio.max > 0:
                    y = samples / audio.max
                else:
                    y = samples

                y_clean = nr.reduce_noise(y=y, sr=16000)
                y_trimmed, _ = librosa.effects.trim(y_clean, top_db=20)
                
                print(f"DEBUG: Audio decoded with pydub (format={format_to_try}). Range: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
                return y_trimmed, 16000
            except Exception as e2:
                print(f"pydub decoding failed: {e2}")
                
                # Try other explicit formats as fallback
                formats_to_try = ["wav", "mp3", "ogg"]
                for fmt in formats_to_try:
                    try:
                        audio_buffer = io.BytesIO(audio_bytes)
                        audio_buffer.seek(0)
                        audio = AudioSegment.from_file(audio_buffer, format=fmt)
                        audio = audio.set_frame_rate(16000).set_channels(1)
                        samples = np.array(audio.get_array_of_samples()).astype(np.float32)
                        
                        if audio.max > 0:
                            y = samples / audio.max
                        else:
                            y = samples

                        y_clean = nr.reduce_noise(y=y, sr=16000)
                        y_trimmed, _ = librosa.effects.trim(y_clean, top_db=20)
                        
                        print(f"DEBUG: Audio decoded with pydub (format={fmt}). Range: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
                        return y_trimmed, 16000
                    except Exception as e3:
                        print(f"pydub with format {fmt} failed: {e3}")
                        continue
    
    # Method 2: Try librosa + soundfile (no external dependencies)
    try:
        # Save bytes to temporary file-like object
        audio_buffer = io.BytesIO(audio_bytes)
        
        # Try to read with soundfile first
        try:
            y, sr = sf.read(audio_buffer)
        except Exception:
            # If soundfile fails, try librosa
            audio_buffer.seek(0)  # Reset buffer position
            y, sr = librosa.load(audio_buffer, sr=16000)
        
        # Ensure mono
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        
        # Normalize
        if np.max(np.abs(y)) > 0:
            y = y / np.max(np.abs(y))
        
        # Apply noise reduction
        y_clean = nr.reduce_noise(y=y, sr=sr)
        
        # Resample to 16kHz if needed
        if sr != 16000:
            y_clean = librosa.resample(y_clean, orig_sr=sr, target_sr=16000)
            sr = 16000
        
        # Trim silence
        y_trimmed, _ = librosa.effects.trim(y_clean, top_db=20)
        
        print(f"DEBUG: Audio decoded with librosa/soundfile. Range: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
        return y_trimmed, sr
        
    except Exception as e2:
        # Method 3: Last resort - basic numpy approach
        try:
            print(f"Advanced decoding failed: {e2}. Using basic approach...")
            audio_buffer = io.BytesIO(audio_bytes)
            y, sr = sf.read(audio_buffer)
            
            if y.ndim > 1:
                y = np.mean(y, axis=1)
            
            # Simple normalization
            y = y.astype(np.float32)
            if np.max(np.abs(y)) > 0:
                y = y / np.max(np.abs(y))
            
            # Resample if needed
            if sr != 16000:
                y = librosa.resample(y, orig_sr=sr, target_sr=16000)
                sr = 16000
            
            # Simple trimming (basic silence removal)
            # Find non-silent regions
            threshold = 0.01
            silent_start = 0
            silent_end = len(y)
            
            # Find start of non-silent audio
            for i in range(len(y)):
                if abs(y[i]) > threshold:
                    silent_start = max(0, i - int(0.1 * sr))  # 0.1 second before first sound
                    break
            
            # Find end of non-silent audio
            for i in range(len(y) - 1, -1, -1):
                if abs(y[i]) > threshold:
                    silent_end = min(len(y), i + int(0.1 * sr))  # 0.1 second after last sound
                    break
            
            y_trimmed = y[silent_start:silent_end]
            
            if len(y_trimmed) == 0:
                y_trimmed = y  # Fallback if trimming removes everything
            
            print(f"DEBUG: Audio decoded with basic method. Range: Min={np.min(y_trimmed):.4f}, Max={np.max(y_trimmed):.4f}")
            return y_trimmed, sr
            
        except Exception as e3:
            error_detail = f"Could not decode audio file. All methods failed. "
            error_detail += f"File size: {len(audio_bytes)} bytes. "
            error_detail += f"First bytes: {audio_bytes[:30]}. "
            error_detail += f"Error: {str(e3)}"
            raise HTTPException(status_code=400, detail=error_detail)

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
    except Exception as e:
        context_service.handle_failed_attempt(db_user, db)
        error_msg = f"Enrollment failed: {str(e)}"
        print(f"ENROLLMENT ERROR: {error_msg}")
        raise HTTPException(status_code=500, detail=error_msg)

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
    except Exception as e:
        context_service.handle_failed_attempt(db_user, db)
        error_msg = f"Verification failed: {str(e)}"
        print(f"VERIFICATION ERROR: {error_msg}")
        raise HTTPException(status_code=500, detail=error_msg)

    return {"message": f"Verification successful for user '{username}'."}