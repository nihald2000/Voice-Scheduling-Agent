"""
Speech-to-Text Service using Faster-Whisper
Provides fast, local speech recognition with multiple language support.
"""

import os
import logging
from typing import Optional
from faster_whisper import WhisperModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class STTService:
    """Speech-to-Text service using Faster-Whisper."""
    
    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        download_root: Optional[str] = None
    ):
        """
        Initialize Faster-Whisper model.
        
        Args:
            model_size: Model size (tiny, base, small, medium, large-v2, large-v3)
            device: Device to run on (cpu, cuda)
            compute_type: Computation type (int8, float16, float32)
            download_root: Directory to download/cache models
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        
        if download_root is None:
            download_root = os.path.join(os.path.dirname(__file__), "..", "models", "whisper")
        
        logger.info(f"Loading Faster-Whisper model: {model_size} on {device}")
        
        try:
            self.model = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                download_root=download_root
            )
            logger.info("Faster-Whisper model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Faster-Whisper model: {e}")
            raise
    
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        task: str = "transcribe",
        beam_size: int = 5,
        vad_filter: bool = True
    ) -> dict:
        """
        Transcribe audio file to text.
        
        Args:
            audio_path: Path to audio file (wav, mp3, etc.)
            language: Language code (e.g., 'en', 'es', 'fr') or None for auto-detect
            task: 'transcribe' or 'translate' (translate to English)
            beam_size: Beam size for decoding (higher = more accurate but slower)
            vad_filter: Enable voice activity detection to filter silence
            
        Returns:
            Dictionary with transcription results
        """
        logger.info(f"Transcribing audio: {audio_path}")
        
        try:
            segments, info = self.model.transcribe(
                audio_path,
                language=language,
                task=task,
                beam_size=beam_size,
                vad_filter=vad_filter
            )
            
            # Collect all segments
            full_text = ""
            segment_list = []
            
            for segment in segments:
                full_text += segment.text + " "
                segment_list.append({
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text
                })
            
            result = {
                "text": full_text.strip(),
                "segments": segment_list,
                "language": info.language,
                "language_probability": info.language_probability,
                "duration": info.duration
            }
            
            logger.info(f"Transcription complete: '{result['text'][:100]}...'")
            return result
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise
    
    def transcribe_stream(
        self,
        audio_path: str,
        language: Optional[str] = None
    ):
        """
        Stream transcription results as they become available.
        
        Args:
            audio_path: Path to audio file
            language: Language code or None for auto-detect
            
        Yields:
            Transcription segments as they are processed
        """
        logger.info(f"Starting streaming transcription: {audio_path}")
        
        try:
            segments, info = self.model.transcribe(
                audio_path,
                language=language,
                beam_size=5,
                vad_filter=True
            )
            
            for segment in segments:
                yield {
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text,
                    "language": info.language
                }
                
        except Exception as e:
            logger.error(f"Streaming transcription failed: {e}")
            raise


# Global instance for reuse
_stt_instance: Optional[STTService] = None


def get_stt_service(
    model_size: str = "base",
    device: str = "cpu",
    compute_type: str = "int8"
) -> STTService:
    """
    Get or create STT service instance (singleton pattern).
    
    Args:
        model_size: Whisper model size
        device: Device to run on
        compute_type: Computation type
        
    Returns:
        STTService instance
    """
    global _stt_instance
    
    if _stt_instance is None:
        _stt_instance = STTService(
            model_size=model_size,
            device=device,
            compute_type=compute_type
        )
    
    return _stt_instance


if __name__ == "__main__":
    # Test the service
    stt = get_stt_service(model_size="base")
    print("STT Service initialized successfully!")
    print(f"Model: {stt.model_size}, Device: {stt.device}")
