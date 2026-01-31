import torch
import numpy as np
import pickle
import warnings
from scipy.spatial.distance import cosine

# Suppress scikit-learn version warnings
warnings.filterwarnings("ignore", message="Trying to unpickle estimator.*version.*when using version")
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
from transformers import Wav2Vec2FeatureExtractor, WavLMForXVector
import librosa
from pathlib import Path
from scipy.stats import skew, kurtosis
from sklearn.preprocessing import StandardScaler

# ============================================================
#                 LOAD SILERO VAD (FOR VERIFY ONLY)
# ============================================================

print("Loading Silero VAD model...")
vad_model, utils = torch.hub.load(
    repo_or_dir="snakers4/silero-vad",
    model="silero_vad",
    force_reload=False
)
(get_speech_timestamps, _, read_audio, _, _) = utils
print("Silero VAD model loaded.")

# ============================================================
#            LOAD CUSTOM ANTI-SPOOFING MODEL
# ============================================================

MODEL_PATH = Path(__file__).resolve().parents[3] / "models_ml" / "anti_spoof_model_v2.pkl"
SCALER_PATH = Path(__file__).resolve().parents[3] / "models_ml" / "scaler_v2.pkl"

custom_spoof_model = None
scaler = None

try:
    with open(MODEL_PATH, "rb") as f:
        custom_spoof_model = pickle.load(f)
    with open(SCALER_PATH, "rb") as f:
        scaler = pickle.load(f)
    print("Custom anti-spoofing model (v2) and scaler loaded successfully.")
except Exception as e:
    print(f"WARNING: Anti-spoofing model not loaded: {e}")

# ============================================================
#              LOAD WAVLM SPEAKER MODEL
# ============================================================

print("Loading WavLM Speaker Embedding model...")
model_name = "microsoft/wavlm-base-plus-sv"
feature_extractor = Wav2Vec2FeatureExtractor.from_pretrained(model_name)
speaker_model = WavLMForXVector.from_pretrained(model_name)
speaker_model.eval()
print("WavLM model loaded successfully.")

# ============================================================
#                  SPEECH UTILITY FUNCTIONS
# ============================================================

def get_audio_duration(audio: np.ndarray, sample_rate: int) -> float:
    """Simple duration check (USED FOR ENROLLMENT)"""
    return len(audio) / sample_rate


def get_speech_duration(audio: np.ndarray, sample_rate: int) -> float:
    """
    VAD-based speech duration.
    ⚠️ USE THIS ONLY FOR VERIFICATION — NOT ENROLLMENT
    """

    try:
        # --- Hard gate (prevents Silero internal crash) ---
        min_samples = int(1.2 * sample_rate)
        if audio.shape[0] < min_samples:
            print("[VAD] Audio too short, skipping.")
            return 0.0

        # --- Silero expects float32 ---
        audio = np.asarray(audio, dtype=np.float32)

        # Mono safety
        if audio.ndim > 1:
            audio = np.mean(audio, axis=0)

        audio_tensor = torch.from_numpy(audio)

        # 🔥 CRITICAL: reset state for FastAPI
        vad_model.reset_states()

        speech_timestamps = get_speech_timestamps(
            audio_tensor,
            vad_model,
            sampling_rate=sample_rate
        )

        if not speech_timestamps:
            return 0.0

        speech_samples = sum(
            ts["end"] - ts["start"] for ts in speech_timestamps
        )

        return speech_samples / sample_rate

    except Exception as e:
        print("[VAD ERROR]:", e)
        return 0.0


def is_voice_a_spoof_custom(audio_data: np.ndarray) -> bool:
    """
    Custom SVM-based anti-spoofing
    ⚠️ USE FOR VERIFICATION ONLY
    """

    if custom_spoof_model is None or scaler is None:
        print("Anti-spoof model missing — FAIL SAFE.")
        return True

    try:
        # Feature extraction (same as training)
        mfccs = librosa.feature.mfcc(
            y=audio_data,
            sr=16000,
            n_mfcc=40
        ).T

        features = np.concatenate([
            np.mean(mfccs, axis=0),
            np.std(mfccs, axis=0),
            skew(mfccs, axis=0),
            kurtosis(mfccs, axis=0)
        ]).reshape(1, -1)

        features = scaler.transform(features)
        prediction = custom_spoof_model.predict(features)

        is_spoof = prediction[0] == 0
        print(f"[ANTI-SPOOF] Result: {'Spoof' if is_spoof else 'Real'}")

        return is_spoof

    except Exception as e:
        print("[ANTI-SPOOF ERROR]:", e)
        return True


def generate_embedding(audio: np.ndarray, sample_rate: int) -> bytes:
    """Generate speaker embedding using WavLM model."""
    try:
        # Ensure audio is 16kHz mono
        if sample_rate != 16000:
            audio = librosa.resample(audio, orig_sr=sample_rate, target_sr=16000)
            sample_rate = 16000
        
        # Ensure mono
        if audio.ndim > 1:
            audio = np.mean(audio, axis=1)
        
        # Normalize audio
        if np.max(np.abs(audio)) > 0:
            audio = audio / np.max(np.abs(audio))
        
        # Convert to tensor
        input_values = feature_extractor(
            audio, 
            sampling_rate=sample_rate, 
            return_tensors="pt"
        ).input_values
        
        # Generate embedding
        with torch.no_grad():
            embedding = speaker_model(input_values).embeddings
            embedding_np = embedding.cpu().numpy().flatten()
        
        # Return as pickle bytes
        return pickle.dumps(embedding_np)
        
    except Exception as e:
        print(f"[EMBEDDING ERROR]: {e}")
        raise Exception(f"Failed to generate embedding: {str(e)}")


def verify_similarity(stored_embedding_bytes: bytes, live_embedding_bytes: bytes, threshold: float = 0.7) -> bool:
    """Compare two embeddings using cosine similarity."""
    try:
        # Load embeddings
        stored_embedding = pickle.loads(stored_embedding_bytes)
        live_embedding = pickle.loads(live_embedding_bytes)
        
        # Calculate cosine similarity
        similarity = 1 - cosine(stored_embedding, live_embedding)
        
        print(f"[SIMILARITY] Score: {similarity:.4f}, Threshold: {threshold}")
        
        return similarity >= threshold
        
    except Exception as e:
        print(f"[VERIFICATION ERROR]: {e}")
        return False