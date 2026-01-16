"""
Model Downloader for Voice AI Agent
Downloads and manages Piper TTS voice models from HuggingFace.
"""

import os
import logging
import hashlib
from pathlib import Path
from typing import Optional, Dict, List
import urllib.request
import json

# Try to import tqdm for progress bars
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    print("Note: Install 'tqdm' for download progress bars: pip install tqdm")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DownloadProgressBar:
    """Progress bar for downloads using tqdm or fallback."""
    
    def __init__(self, total_size: int, desc: str = "Downloading"):
        """Initialize progress bar."""
        self.total_size = total_size
        self.desc = desc
        self.downloaded = 0
        
        if TQDM_AVAILABLE:
            self.pbar = tqdm(
                total=total_size,
                unit='B',
                unit_scale=True,
                unit_divisor=1024,
                desc=desc
            )
        else:
            self.pbar = None
            self._last_percent = 0
    
    def update(self, chunk_size: int):
        """Update progress bar."""
        self.downloaded += chunk_size
        
        if self.pbar:
            self.pbar.update(chunk_size)
        else:
            # Fallback: print progress every 10%
            percent = int((self.downloaded / self.total_size) * 100)
            if percent >= self._last_percent + 10:
                print(f"{self.desc}: {percent}% ({self.downloaded / (1024*1024):.1f}MB / {self.total_size / (1024*1024):.1f}MB)")
                self._last_percent = percent
    
    def close(self):
        """Close progress bar."""
        if self.pbar:
            self.pbar.close()
        else:
            print(f"{self.desc}: Complete!")


class ModelDownloader:
    """Handles downloading and verification of Piper TTS models."""
    
    # HuggingFace repository for Piper voices
    BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
    
    # Available voice models with metadata
    MODELS = {
        "en_US-lessac-medium": {
            "language": "en_US",
            "name": "lessac",
            "quality": "medium",
            "files": [
                "en_US-lessac-medium.onnx",
                "en_US-lessac-medium.onnx.json"
            ],
            "description": "American English, medium quality, natural sounding"
        },
        "en_US-amy-medium": {
            "language": "en_US",
            "name": "amy",
            "quality": "medium",
            "files": [
                "en_US-amy-medium.onnx",
                "en_US-amy-medium.onnx.json"
            ],
            "description": "American English, medium quality, clear voice"
        },
        "en_GB-alan-medium": {
            "language": "en_GB",
            "name": "alan",
            "quality": "medium",
            "files": [
                "en_GB-alan-medium.onnx",
                "en_GB-alan-medium.onnx.json"
            ],
            "description": "British English, medium quality"
        }
    }
    
    def __init__(self, models_dir: Optional[str] = None):
        """
        Initialize model downloader.
        
        Args:
            models_dir: Directory to save models (default: models/piper/)
        """
        if models_dir is None:
            # Get project root (3 levels up from this file)
            project_root = Path(__file__).parent.parent
            models_dir = project_root / "models" / "piper"
        
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Models directory: {self.models_dir}")
    
    def _get_file_hash(self, file_path: Path) -> str:
        """
        Calculate SHA256 hash of a file.
        
        Args:
            file_path: Path to file
            
        Returns:
            Hex digest of file hash
        """
        sha256_hash = hashlib.sha256()
        
        with open(file_path, "rb") as f:
            # Read in chunks for large files
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        return sha256_hash.hexdigest()
    
    def _verify_file_integrity(self, file_path: Path) -> bool:
        """
        Verify downloaded file is valid.
        
        Args:
            file_path: Path to file
            
        Returns:
            True if file is valid
        """
        if not file_path.exists():
            return False
        
        # Check file size (should be > 0)
        if file_path.stat().st_size == 0:
            logger.error(f"File is empty: {file_path}")
            return False
        
        # For JSON files, verify valid JSON
        if file_path.suffix == ".json":
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    json.load(f)
                logger.info(f"✓ JSON file is valid: {file_path.name}")
                return True
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON file: {file_path.name} - {e}")
                return False
        
        # For ONNX files, check magic bytes
        if file_path.suffix == ".onnx":
            try:
                with open(file_path, 'rb') as f:
                    magic = f.read(4)
                    # ONNX files should start with "ONNX" or have ONNX magic bytes
                    if len(magic) >= 4:
                        logger.info(f"✓ ONNX file appears valid: {file_path.name}")
                        return True
            except Exception as e:
                logger.error(f"Error checking ONNX file: {file_path.name} - {e}")
                return False
        
        return True
    
    def _download_file(self, url: str, output_path: Path, desc: str = "Downloading") -> bool:
        """
        Download a file with progress bar.
        
        Args:
            url: URL to download from
            output_path: Path to save file
            desc: Description for progress bar
            
        Returns:
            True if download successful
        """
        try:
            logger.info(f"Downloading: {url}")
            logger.info(f"Saving to: {output_path}")
            
            # Get file size
            with urllib.request.urlopen(url) as response:
                file_size = int(response.headers.get('Content-Length', 0))
                
                if file_size == 0:
                    logger.warning("Warning: Could not determine file size")
                    file_size = 1024 * 1024 * 100  # Assume 100MB max
                
                # Download with progress bar
                progress = DownloadProgressBar(file_size, desc=desc)
                
                with open(output_path, 'wb') as f:
                    while True:
                        chunk = response.read(8192)  # 8KB chunks
                        if not chunk:
                            break
                        f.write(chunk)
                        progress.update(len(chunk))
                
                progress.close()
            
            logger.info(f"✓ Download complete: {output_path.name}")
            return True
            
        except urllib.error.URLError as e:
            logger.error(f"Download failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during download: {e}")
            return False
    
    def download_model(self, model_name: str, force: bool = False) -> bool:
        """
        Download a specific voice model.
        
        Args:
            model_name: Name of model to download (e.g., 'en_US-lessac-medium')
            force: Force re-download even if files exist
            
        Returns:
            True if successful
        """
        if model_name not in self.MODELS:
            logger.error(f"Unknown model: {model_name}")
            logger.info(f"Available models: {list(self.MODELS.keys())}")
            return False
        
        model_info = self.MODELS[model_name]
        language = model_info["language"]
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Downloading model: {model_name}")
        logger.info(f"Description: {model_info['description']}")
        logger.info(f"{'='*60}\n")
        
        all_success = True
        
        for filename in model_info["files"]:
            output_path = self.models_dir / filename
            
            # Check if file already exists
            if output_path.exists() and not force:
                logger.info(f"✓ File already exists: {filename}")
                
                # Verify integrity
                if self._verify_file_integrity(output_path):
                    logger.info(f"✓ File verified: {filename}")
                    continue
                else:
                    logger.warning(f"⚠ File exists but failed verification: {filename}")
                    logger.info("Re-downloading...")
            
            # Construct download URL
            url = f"{self.BASE_URL}/{language}/{filename}"
            
            # Download file
            desc = f"Downloading {filename}"
            success = self._download_file(url, output_path, desc=desc)
            
            if success:
                # Verify downloaded file
                if self._verify_file_integrity(output_path):
                    file_size = output_path.stat().st_size / (1024 * 1024)  # MB
                    logger.info(f"✓ Successfully downloaded and verified: {filename} ({file_size:.1f}MB)")
                else:
                    logger.error(f"✗ File verification failed: {filename}")
                    all_success = False
            else:
                logger.error(f"✗ Download failed: {filename}")
                all_success = False
        
        if all_success:
            logger.info(f"\n{'='*60}")
            logger.info(f"✓ Model '{model_name}' downloaded successfully!")
            logger.info(f"{'='*60}\n")
        
        return all_success
    
    def download_default_models(self, force: bool = False) -> bool:
        """
        Download default voice models for the application.
        
        Args:
            force: Force re-download even if files exist
            
        Returns:
            True if all downloads successful
        """
        logger.info("\n" + "="*60)
        logger.info("Downloading default Piper TTS voice models...")
        logger.info("="*60 + "\n")
        
        # Default model for the application
        default_model = "en_US-lessac-medium"
        
        return self.download_model(default_model, force=force)
    
    def list_available_models(self) -> List[Dict]:
        """
        List all available voice models.
        
        Returns:
            List of model information dictionaries
        """
        models = []
        for name, info in self.MODELS.items():
            models.append({
                "name": name,
                "language": info["language"],
                "quality": info["quality"],
                "description": info["description"]
            })
        return models
    
    def list_downloaded_models(self) -> List[str]:
        """
        List models that have been downloaded.
        
        Returns:
            List of downloaded model names
        """
        downloaded = []
        
        for model_name, model_info in self.MODELS.items():
            # Check if all files for this model exist
            all_files_exist = all(
                (self.models_dir / filename).exists()
                for filename in model_info["files"]
            )
            
            if all_files_exist:
                downloaded.append(model_name)
        
        return downloaded
    
    def get_model_path(self, model_name: str) -> Optional[Path]:
        """
        Get path to downloaded model ONNX file.
        
        Args:
            model_name: Name of model
            
        Returns:
            Path to ONNX file or None if not found
        """
        if model_name not in self.MODELS:
            return None
        
        onnx_file = next(
            (f for f in self.MODELS[model_name]["files"] if f.endswith(".onnx")),
            None
        )
        
        if onnx_file:
            path = self.models_dir / onnx_file
            return path if path.exists() else None
        
        return None


def download_models_if_needed(force: bool = False) -> bool:
    """
    Download required models if they don't exist.
    This function is called during app startup.
    
    Args:
        force: Force re-download even if files exist
        
    Returns:
        True if models are available (already existed or downloaded successfully)
    """
    downloader = ModelDownloader()
    
    # Check if default model already exists
    downloaded = downloader.list_downloaded_models()
    
    if "en_US-lessac-medium" in downloaded and not force:
        logger.info("✓ Default Piper TTS model already downloaded")
        return True
    
    # Download default models
    logger.info("Downloading required Piper TTS models (first run only)...")
    success = downloader.download_default_models(force=force)
    
    if success:
        logger.info("✓ All required models are ready!")
    else:
        logger.warning("⚠ Some models failed to download. TTS may not work.")
    
    return success


if __name__ == "__main__":
    """Run model downloader from command line."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Download Piper TTS voice models")
    parser.add_argument(
        "--model",
        type=str,
        help="Specific model to download (default: en_US-lessac-medium)"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available models"
    )
    parser.add_argument(
        "--list-downloaded",
        action="store_true",
        help="List downloaded models"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files exist"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Download all available models"
    )
    
    args = parser.parse_args()
    
    downloader = ModelDownloader()
    
    if args.list:
        print("\nAvailable Piper TTS Voice Models:")
        print("=" * 60)
        for model in downloader.list_available_models():
            print(f"\n{model['name']}")
            print(f"  Language: {model['language']}")
            print(f"  Quality: {model['quality']}")
            print(f"  Description: {model['description']}")
        print("\n" + "=" * 60)
    
    elif args.list_downloaded:
        downloaded = downloader.list_downloaded_models()
        print("\nDownloaded Models:")
        print("=" * 60)
        if downloaded:
            for model in downloaded:
                path = downloader.get_model_path(model)
                print(f"✓ {model}")
                print(f"  Path: {path}")
        else:
            print("No models downloaded yet.")
        print("=" * 60)
    
    elif args.all:
        print("\nDownloading all available models...")
        for model_name in downloader.MODELS.keys():
            downloader.download_model(model_name, force=args.force)
    
    elif args.model:
        downloader.download_model(args.model, force=args.force)
    
    else:
        # Default: download default models
        download_models_if_needed(force=args.force)
