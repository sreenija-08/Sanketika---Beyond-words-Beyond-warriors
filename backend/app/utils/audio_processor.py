import os
import shutil
import subprocess
import sys
import tempfile
from typing import Optional, Tuple
import wave

from app.core.logging import logger


def resolve_ffmpeg_executable() -> Optional[str]:
    """
    Resolves an FFmpeg executable reliably across system PATH, the active venv
    Scripts directory, and imageio-ffmpeg's bundled binary. Prepends its parent
    directory to PATH so libraries like openai-whisper can invoke `ffmpeg`.
    """
    found = shutil.which("ffmpeg")
    if found and os.path.exists(found):
        return found

    scripts_dir = os.path.dirname(sys.executable)
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    local_shim = os.path.join(scripts_dir, exe_name)
    if os.path.exists(local_shim):
        _prepend_to_path(scripts_dir)
        return local_shim

    try:
        import imageio_ffmpeg

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and os.path.exists(bundled):
            try:
                shutil.copy2(bundled, local_shim)
                _prepend_to_path(scripts_dir)
                return local_shim
            except Exception:
                _prepend_to_path(os.path.dirname(bundled))
                return bundled
    except Exception:
        pass

    return None


def _prepend_to_path(directory: str) -> None:
    current = os.environ.get("PATH", "")
    parts = current.split(os.pathsep) if current else []
    if directory and directory not in parts:
        os.environ["PATH"] = directory + (os.pathsep + current if current else "")


FFMPEG_PATH = resolve_ffmpeg_executable()
FFMPEG_AVAILABLE = FFMPEG_PATH is not None


class AudioProcessor:
    """
    Utility for audio format handling, temporary file management,
    FFmpeg format conversion to 16kHz mono PCM, and background noise bandpass filtering.
    """

    SUPPORTED_FORMATS = [".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac", ".aac"]

    def __init__(self):
        if FFMPEG_AVAILABLE:
            logger.info(f"AudioProcessor: FFmpeg detected at {FFMPEG_PATH}. Audio conversion and filtering enabled.")
        else:
            logger.warning("AudioProcessor: FFmpeg executable not found. Audio decoding/conversion will fail for non-WAV/Whisper.")

    @staticmethod
    def is_ffmpeg_available() -> bool:
        """Returns True if the FFmpeg binary is available on the system."""
        return FFMPEG_PATH is not None and os.path.exists(FFMPEG_PATH)

    @staticmethod
    def get_ffmpeg_path() -> Optional[str]:
        return FFMPEG_PATH

    @staticmethod
    def detect_format(file_bytes: bytes, filename: str = "") -> str:
        """Detects audio format based on file magic bytes or filename extension."""
        if len(file_bytes) >= 12:
            if file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WAVE":
                return ".wav"
            if file_bytes[:3] == b"ID3" or file_bytes[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
                return ".mp3"
            if file_bytes[:4] == b"\x1a\x45\xdf\xa3":
                return ".webm"
            if file_bytes[:4] == b"OggS":
                return ".ogg"
            if file_bytes[:4] == b"fLaC":
                return ".flac"

        if "." in filename:
            ext = "." + filename.split(".")[-1].lower()
            if ext in AudioProcessor.SUPPORTED_FORMATS:
                return ext

        return ".wav"

    @staticmethod
    def save_temp_audio(audio_bytes: bytes, suffix: str = ".wav") -> str:
        """Saves incoming audio byte stream to a temporary file on disk."""
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        try:
            temp_file.write(audio_bytes)
            temp_file.flush()
            return temp_file.name
        finally:
            temp_file.close()

    @staticmethod
    def cleanup_temp_file(file_path: Optional[str]) -> None:
        """Safely removes a temporary file from disk."""
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as e:
                logger.warning(f"AudioProcessor: Failed to remove temporary audio file '{file_path}': {e}")

    def preprocess_and_filter_audio(
        self,
        input_path: str,
        apply_noise_filter: bool = True
    ) -> Tuple[str, bool]:
        """
        Preprocesses audio using FFmpeg:
        - Downmixes audio to mono (1 channel).
        - Resamples to 16,000 Hz (Whisper standard sample rate).
        - Applies bandpass filter (200Hz - 3500Hz) to cut ambient hum and high-frequency noise.
        - Boosts voice volume slightly for clarity.

        Returns: (processed_audio_path, is_converted_bool)
        """
        if not FFMPEG_PATH:
            return input_path, False

        output_path = tempfile.NamedTemporaryFile(delete=False, suffix=".wav").name
        filter_chain = "highpass=f=200,lowpass=f=3500,volume=1.2" if apply_noise_filter else "volume=1.0"

        cmd = [
            FFMPEG_PATH, "-y",
            "-i", input_path,
            "-ac", "1",
            "-ar", "16000",
            "-af", filter_chain,
            "-f", "wav",
            output_path
        ]

        try:
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=True
            )
            return output_path, True
        except Exception as e:
            logger.warning(f"AudioProcessor: FFmpeg conversion failed ({e}). Falling back to original audio.")
            self.cleanup_temp_file(output_path)
            return input_path, False

    @staticmethod
    def is_silent_audio(file_path: str, rms_threshold: float = 0.005) -> bool:
        """
        Pure Python check for completely silent or zero-energy WAV audio files
        to avoid hallucinated Whisper transcriptions on pure silence.
        """
        try:
            if not file_path.lower().endswith(".wav"):
                return False

            with wave.open(file_path, "rb") as wf:
                n_frames = wf.getnframes()
                if n_frames == 0:
                    return True
                frames = wf.readframes(min(n_frames, 16000 * 2))
                if not frames:
                    return True
                if all(b == 0 for b in frames):
                    return True
            return False
        except Exception:
            return False


audio_processor = AudioProcessor()
