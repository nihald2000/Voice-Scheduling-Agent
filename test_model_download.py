"""
Test script for model downloader
Demonstrates downloading and verifying Piper TTS models.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.download_models import ModelDownloader, download_models_if_needed

def main():
    """Test model downloader functionality."""
    print("=" * 70)
    print("Testing Piper TTS Model Downloader")
    print("=" * 70)
    print()
    
    downloader = ModelDownloader()
    
    # Show available models
    print("Available Models:")
    print("-" * 70)
    for model in downloader.list_available_models():
        print(f"\n{model['name']}")
        print(f"  Language: {model['language']}")
        print(f"  Quality: {model['quality']}")
        print(f"  Description: {model['description']}")
    print("\n" + "=" * 70)
    print()
    
    # Check downloaded models
    print("Checking for downloaded models...")
    downloaded = downloader.list_downloaded_models()
    
    if downloaded:
        print("\nAlready Downloaded:")
        print("-" * 70)
        for model in downloaded:
            path = downloader.get_model_path(model)
            size = path.stat().st_size / (1024 * 1024) if path else 0
            print(f"✓ {model}")
            print(f"  Path: {path}")
            print(f"  Size: {size:.1f} MB")
    else:
        print("\nNo models downloaded yet.")
    
    print("\n" + "=" * 70)
    print()
    
    # Download default model if needed
    print("Downloading default model if needed...")
    print("-" * 70)
    success = download_models_if_needed()
    
    if success:
        print("\n✓ Default model is ready!")
        
        # Show model path
        model_path = downloader.get_model_path("en_US-lessac-medium")
        if model_path:
            print(f"\nModel location: {model_path}")
            print(f"Model size: {model_path.stat().st_size / (1024*1024):.1f} MB")
    else:
        print("\n✗ Model download failed!")
    
    print("\n" + "=" * 70)
    print()
    
    # Final status
    all_downloaded = downloader.list_downloaded_models()
    print(f"Total models downloaded: {len(all_downloaded)}")
    print(f"Models directory: {downloader.models_dir}")
    
    print("\n" + "=" * 70)
    print("Test complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()
