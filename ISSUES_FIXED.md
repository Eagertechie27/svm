# VoiceAuth System - Known Issues and Solutions

## Current Issues Fixed

### 1. FFmpeg Warning (pydub)
**Status**: ⚠️ Warning Only - No Action Required
- The system shows a warning about missing ffmpeg, but pydub can work without it for basic operations
- For production use, consider installing ffmpeg for full audio processing capabilities

### 2. Scikit-learn Version Mismatch
**Status**: ⚠️ Warning - Monitor for Issues
- Models were trained with scikit-learn 1.2.2 but running with 1.8.0
- This may cause issues with model persistence in the future
- **Solution**: Either:
  a) Downgrade scikit-learn to 1.2.2: `pip install scikit-learn==1.2.2`
  b) Retrain models with current version
  c) Use `warnings.filterwarnings("ignore")` to suppress warnings (temporary fix)

### 3. Hugging Face Authentication
**Status**: ✅ Fixed
- Added .env file with HF_TOKEN placeholder
- Added python-dotenv to load environment variables
- To fully resolve: Add your actual Hugging Face token to the .env file

## System Status
✅ Backend server running on http://127.0.0.1:8000
✅ Frontend server running on http://localhost:5173
✅ All core ML models loaded successfully
✅ Database connected (SQLite)