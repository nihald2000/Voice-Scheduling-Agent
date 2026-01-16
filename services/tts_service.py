"""
Text-to-Speech Service using Piper TTS
Provides high-quality neural voice synthesis locally.
"""

import os
import logging
import subprocess
import wave
from typing import Optional, List
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TTSService:
    """Text-to-Speech service using Piper TTS."""
    
    def __init__(
        self,
        model_path: Optional[str] = None,
        config_path: Optional[str] = None,
        piper_executable: str = "piper"
    ):
        """
        Initialize Piper TTS.
        
        Args:
            model_path: Path to Piper .onnx model file
            config_path: Path to model config JSON file
            piper_executable: Path to piper executable (or 'piper' if in PATH)
        """
        self.piper_executable = piper_executable
        self.model_path = model_path
        self.config_path = config_path
        
        # Default model directory
        self.models_dir = os.path.join(
            os.path.dirname(__file__), "..", "models", "piper"
        )
        
        # If no model specified, use default
        if self.model_path is None:
            self.model_path = os.path.join(
                self.models_dir, "en_US-lessac-medium.onnx"
            )
        
        logger.info(f"Piper TTS initialized with model: {self.model_path}")
    
    def synthesize(
        self,
        text: str,
        output_path: str,
        speaker_id: Optional[int] = None,
        length_scale: float = 1.0,
        noise_scale: float = 0.667,
        noise_w: float = 0.8
    ) -> str:
        """
        Synthesize speech from text.
        
        Args:
            text: Text to convert to speech
            output_path: Path to save output WAV file
            speaker_id: Speaker ID for multi-speaker models
            length_scale: Speed of speech (1.0 = normal, <1.0 = faster, >1.0 = slower)
            noise_scale: Variation in speech
            noise_w: Variation in duration
            
        Returns:
            Path to output audio file
        """
        logger.info(f"Synthesizing speech: '{text[:50]}...'")
        
        try:
            # Build piper command
            cmd = [
                self.piper_executable,
                "--model", self.model_path,
                "--output_file", output_path,
                "--length_scale", str(length_scale),
                "--noise_scale", str(noise_scale),
                "--noise_w", str(noise_w)
            ]
            
            # Add config if specified
            if self.config_path:
                cmd.extend(["--config", self.config_path])
            
            # Add speaker ID if specified
            if speaker_id is not None:
                cmd.extend(["--speaker", str(speaker_id)])
            
            # Run piper with text as input
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = process.communicate(input=text)
            
            if process.returncode != 0:
                raise RuntimeError(f"Piper failed: {stderr}")
            
            logger.info(f"Speech synthesized successfully: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Speech synthesis failed: {e}")
            raise
    
    def synthesize_to_bytes(
        self,
        text: str,
        speaker_id: Optional[int] = None,
        length_scale: float = 1.0
    ) -> bytes:
        """
        Synthesize speech and return audio bytes.
        
        Args:
            text: Text to convert to speech
            speaker_id: Speaker ID for multi-speaker models
            length_scale: Speed of speech
            
        Returns:
            WAV audio data as bytes
        """
        import tempfile
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            temp_path = f.name
        
        try:
            self.synthesize(
                text=text,
                output_path=temp_path,
                speaker_id=speaker_id,
                length_scale=length_scale
            )
            
            with open(temp_path, "rb") as f:
                audio_bytes = f.read()
            
            return audio_bytes
            
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
    
    @staticmethod
    def list_available_voices(models_dir: Optional[str] = None) -> List[dict]:
        """
        List available voice models in the models directory.
        
        Args:
            models_dir: Directory containing Piper models
            
        Returns:
            List of available voice models with metadata
        """
        if models_dir is None:
            models_dir = os.path.join(
                os.path.dirname(__file__), "..", "models", "piper"
            )
        
        voices = []
        
        if not os.path.exists(models_dir):
            logger.warning(f"Models directory not found: {models_dir}")
            return voices
        
        for file in Path(models_dir).glob("*.onnx"):
            voice_info = {
                "name": file.stem,
                "model_path": str(file),
                "config_path": str(file.with_suffix(".onnx.json"))
                if file.with_suffix(".onnx.json").exists() else None
            }
            voices.append(voice_info)
        
        return voices
    
    @staticmethod
    def download_voice_model(voice_name: str, models_dir: Optional[str] = None):
        """
        Download a Piper voice model.
        
        Args:
            voice_name: Name of the voice (e.g., 'en_US-lessac-medium')
            models_dir: Directory to save models
            
        Note:
            This requires internet connection and uses wget or curl.
        """
        if models_dir is None:
            models_dir = os.path.join(
                os.path.dirname(__file__), "..", "models", "piper"
            )
        
        os.makedirs(models_dir, exist_ok=True)
        
        base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
        
        # Determine language from voice name
        lang = voice_name.split("-")[0]  # e.g., 'en_US'
        
        model_url = f"{base_url}/{lang}/{voice_name}.onnx"
        config_url = f"{base_url}/{lang}/{voice_name}.onnx.json"
        
        logger.info(f"Downloading voice model: {voice_name}")
        
        try:
            import urllib.request
            
            model_path = os.path.join(models_dir, f"{voice_name}.onnx")
            config_path = os.path.join(models_dir, f"{voice_name}.onnx.json")
            
            urllib.request.urlretrieve(model_url, model_path)
            urllib.request.urlretrieve(config_url, config_path)
            
            logger.info(f"Voice model downloaded successfully: {model_path}")
            
        except Exception as e:
            logger.error(f"Failed to download voice model: {e}")
            raise


# Global instance for reuse
_tts_instance: Optional[TTSService] = None


def get_tts_service(
    model_path: Optional[str] = None,
    config_path: Optional[str] = None
) -> TTSService:
    """
    Get or create TTS service instance (singleton pattern).
    
    Args:
        model_path: Path to Piper model
        config_path: Path to model config
        
    Returns:
        TTSService instance
    """
    global _tts_instance
    
    if _tts_instance is None:
        _tts_instance = TTSService(
            model_path=model_path,
            config_path=config_path
        )
    
    return _tts_instance


if __name__ == "__main__":
    # Test the service
    tts = get_tts_service()
    print("TTS Service initialized successfully!")
    print(f"Model: {tts.model_path}")
    
    # List available voices
    voices = TTSService.list_available_voices()
    print(f"\nAvailable voices: {len(voices)}")
    for voice in voices:
        print(f"  - {voice['name']}")
