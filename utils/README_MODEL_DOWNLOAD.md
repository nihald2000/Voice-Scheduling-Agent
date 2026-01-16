# Piper TTS Model Downloader

This utility automatically downloads and manages Piper TTS voice models from HuggingFace.

## Quick Start

### Download Default Models (Automatic)

The app will automatically download required models on first run:

```bash
python app_new.py
```

### Download Models Manually

```bash
# Download default model (en_US-lessac-medium)
python utils/download_models.py

# Download specific model
python utils/download_models.py --model en_GB-alan-medium

# Download all available models
python utils/download_models.py --all

# Force re-download
python utils/download_models.py --force
```

## Available Commands

### List Available Models

```bash
python utils/download_models.py --list
```

Output:
```
Available Piper TTS Voice Models:
============================================================

en_US-lessac-medium
  Language: en_US
  Quality: medium
  Description: American English, medium quality, natural sounding

en_US-amy-medium
  Language: en_US
  Quality: medium
  Description: American English, medium quality, clear voice

en_GB-alan-medium
  Language: en_GB
  Quality: medium
  Description: British English, medium quality
```

### List Downloaded Models

```bash
python utils/download_models.py --list-downloaded
```

Output:
```
Downloaded Models:
============================================================
✓ en_US-lessac-medium
  Path: D:\Vibe Coding\Voice-Scheduling-Agent\models\piper\en_US-lessac-medium.onnx
```

## Model Details

### Default Model: en_US-lessac-medium

- **Language**: American English
- **Voice**: Natural, professional
- **Quality**: Medium (good balance of quality and size)
- **Files**: 
  - `en_US-lessac-medium.onnx` (~60MB)
  - `en_US-lessac-medium.onnx.json` (~1KB)

### Additional Models Available

1. **en_US-amy-medium**
   - Clear, friendly American English voice
   - Size: ~60MB

2. **en_GB-alan-medium**
   - British English accent
   - Size: ~60MB

## Features

### ✅ Smart Download Management

- **Checks existing files** before downloading
- **Verifies file integrity** after download
- **Progress bars** with tqdm
- **Resume capability** on interruption
- **Automatic directory creation**

### ✅ File Verification

- **JSON validation** for config files
- **ONNX format check** for model files
- **Size verification** (ensures files aren't empty)
- **SHA256 hashing** (optional)

### ✅ Error Handling

- **Network error recovery**
- **Invalid file detection**
- **Corrupt download cleanup**
- **Detailed error messages**

## Usage in Code

### Using ModelDownloader Class

```python
from utils.download_models import ModelDownloader

# Initialize downloader
downloader = ModelDownloader()

# Download specific model
success = downloader.download_model("en_US-lessac-medium")

# List available models
models = downloader.list_available_models()
for model in models:
    print(f"{model['name']}: {model['description']}")

# List downloaded models
downloaded = downloader.list_downloaded_models()
print(f"Downloaded: {downloaded}")

# Get path to model
model_path = downloader.get_model_path("en_US-lessac-medium")
print(f"Model at: {model_path}")
```

### Using Helper Function

```python
from utils.download_models import download_models_if_needed

# Download default models if not present
success = download_models_if_needed()

if success:
    print("Models ready!")
```

## Directory Structure

Models are saved to:
```
models/
└── piper/
    ├── en_US-lessac-medium.onnx
    ├── en_US-lessac-medium.onnx.json
    ├── en_US-amy-medium.onnx
    └── en_US-amy-medium.onnx.json
```

## Download Source

All models are downloaded from the official Piper voices repository:

**HuggingFace**: https://huggingface.co/rhasspy/piper-voices

**Base URL**: `https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0`

## Progress Display

### With tqdm (recommended)

```bash
pip install tqdm
```

Shows detailed progress bar:
```
Downloading en_US-lessac-medium.onnx: 45%|████▌     | 27.2MB/60.5MB [00:15<00:18, 1.8MB/s]
```

### Without tqdm

Shows percentage updates:
```
Downloading en_US-lessac-medium.onnx: 10% (6.0MB / 60.5MB)
Downloading en_US-lessac-medium.onnx: 20% (12.1MB / 60.5MB)
...
```

## Troubleshooting

### Downloads Fail

**Problem**: Network errors or timeouts

**Solutions**:
1. Check internet connection
2. Try again (downloads resume automatically)
3. Use `--force` to start fresh

### File Verification Fails

**Problem**: "File verification failed" message

**Solutions**:
1. Re-download with `--force` flag
2. Check disk space
3. Verify write permissions on models/ directory

### Models Not Found

**Problem**: App can't find downloaded models

**Solutions**:
1. Check models are in `models/piper/` directory
2. Verify both `.onnx` and `.onnx.json` files exist
3. Run `python utils/download_models.py --list-downloaded`

### Slow Downloads

**Problem**: Download speed is slow

**Solutions**:
1. HuggingFace servers may be busy - try later
2. Check your internet connection speed
3. Models are ~60MB each - first download takes time
4. Models are cached, subsequent runs are instant

## Integration with TTS Service

The downloaded models are automatically used by the TTS service:

```python
from services.tts_service import get_tts_service

# TTS service automatically finds downloaded models
tts = get_tts_service()

# Synthesize speech
tts.synthesize(
    text="Hello, this is a test",
    output_path="output.wav"
)
```

## Adding New Models

To add more voice models to the downloader:

1. Find model on [Piper Voices](https://huggingface.co/rhasspy/piper-voices)
2. Add to `MODELS` dict in `download_models.py`:

```python
"model_name": {
    "language": "en_US",
    "name": "voice_name",
    "quality": "medium",
    "files": [
        "model_file.onnx",
        "model_file.onnx.json"
    ],
    "description": "Voice description"
}
```

## Performance

- **First download**: ~30-60 seconds (depending on connection)
- **Verification**: <1 second per file
- **Subsequent runs**: Instant (files already cached)

## Dependencies

- **urllib**: Built-in (for downloads)
- **tqdm**: Optional (for progress bars)
- **hashlib**: Built-in (for verification)
- **json**: Built-in (for config validation)

## Command Reference

| Command | Description |
|---------|-------------|
| `python utils/download_models.py` | Download default model |
| `--model NAME` | Download specific model |
| `--all` | Download all available models |
| `--list` | List available models |
| `--list-downloaded` | List downloaded models |
| `--force` | Force re-download |

## Examples

### Download Multiple Models

```bash
# Download default
python utils/download_models.py

# Download British English
python utils/download_models.py --model en_GB-alan-medium

# Download everything
python utils/download_models.py --all
```

### Test Downloaded Models

```bash
# Run test script
python test_model_download.py
```

### Use in Your Code

```python
from utils.download_models import ModelDownloader

downloader = ModelDownloader()

# Ensure model exists
if "en_US-lessac-medium" not in downloader.list_downloaded_models():
    downloader.download_model("en_US-lessac-medium")

# Get model path for TTS
model_path = downloader.get_model_path("en_US-lessac-medium")
```

---

## License

Models are from [Piper TTS](https://github.com/rhasspy/piper) - see their license for usage terms.

## Support

- **Issues**: Check logs for detailed error messages
- **Documentation**: See main README_NEW.md
- **Model Questions**: Visit [Piper Voices](https://huggingface.co/rhasspy/piper-voices)
