"""
Shazam Clone - Audio Fingerprinting Engine
==========================================

This module implements the core audio fingerprinting algorithm based on
the Shazam paper by Avery Wang (2003).

Main steps:
1. Load and preprocess audio
2. Generate spectrogram using STFT
3. Find spectral peaks (constellation points)
4. Generate fingerprint hashes from peak pairs
"""

import numpy as np
import librosa
from scipy.ndimage import maximum_filter
from scipy.ndimage import generate_binary_structure, binary_erosion
from typing import List, Tuple, Dict
import hashlib

# ============================================================================
# CONFIGURATION
# ============================================================================

# Audio preprocessing
SAMPLE_RATE = 11025  # Lower sample rate for faster processing
MONO = True

# Spectrogram parameters
N_FFT = 4096  # FFT window size
HOP_LENGTH = 2048  # 50% overlap
WINDOW = 'hann'

# Peak detection parameters
PEAK_NEIGHBORHOOD_SIZE = 10  # Reduced for more peaks (was 20)
MIN_AMPLITUDE = -50  # More sensitive threshold in dB (was -40)
PEAKS_PER_SECOND = 50  # Higher density of peaks (was 30)

# Fingerprint generation parameters
FAN_VALUE = 10  # Reduced fan for faster matching (was 15)
MIN_TIME_DELTA = 0  # Minimum time difference between peaks (in frames)
MAX_TIME_DELTA = 100  # Reduced range for tighter matching (was 200)


# ============================================================================
# AUDIO LOADING & PREPROCESSING
# ============================================================================

def load_audio(file_path: str) -> Tuple[np.ndarray, int]:
    """
    Load an audio file and preprocess it for fingerprinting.
    
    Args:
        file_path: Path to the audio file (MP3, WAV, etc.)
        
    Returns:
        Tuple of (audio samples as numpy array, sample rate)
    """
    # Load audio with librosa (automatically resamples and converts to mono)
    y, sr = librosa.load(file_path, sr=SAMPLE_RATE, mono=MONO)
    
    # Normalize audio
    y = librosa.util.normalize(y)
    
    return y, sr


def load_audio_from_bytes(audio_bytes: bytes, original_sr: int = 44100) -> Tuple[np.ndarray, int]:
    """
    Load audio from raw bytes (for web audio input).
    
    Args:
        audio_bytes: Raw audio bytes
        original_sr: Original sample rate of the audio
        
    Returns:
        Tuple of (audio samples as numpy array, sample rate)
    """
    import io
    import soundfile as sf
    
    # Read audio from bytes
    audio_buffer = io.BytesIO(audio_bytes)
    y, sr = sf.read(audio_buffer)
    
    # Convert to mono if stereo
    if len(y.shape) > 1:
        y = np.mean(y, axis=1)
    
    # Resample if needed
    if sr != SAMPLE_RATE:
        y = librosa.resample(y, orig_sr=sr, target_sr=SAMPLE_RATE)
    
    # Normalize
    y = librosa.util.normalize(y)
    
    return y, SAMPLE_RATE


# ============================================================================
# SPECTROGRAM GENERATION
# ============================================================================

def generate_spectrogram(audio: np.ndarray, sr: int) -> np.ndarray:
    """
    Generate a spectrogram from audio samples using Short-Time Fourier Transform.
    
    Args:
        audio: Audio samples as numpy array
        sr: Sample rate
        
    Returns:
        Spectrogram as 2D numpy array (frequency x time)
    """
    # Compute STFT
    stft = librosa.stft(
        audio,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH,
        window=WINDOW
    )
    
    # Convert to magnitude spectrogram (discard phase)
    spectrogram = np.abs(stft)
    
    # Convert to dB scale for better peak detection
    spectrogram = librosa.amplitude_to_db(spectrogram, ref=np.max)
    
    return spectrogram


# ============================================================================
# PEAK DETECTION
# ============================================================================

def detect_peaks(spectrogram: np.ndarray) -> List[Tuple[int, int]]:
    """
    Detect local maxima (peaks) in the spectrogram.
    These peaks form the "constellation" of spectral landmarks.
    
    Args:
        spectrogram: 2D numpy array (frequency x time)
        
    Returns:
        List of (time_idx, freq_idx) tuples representing peak locations
    """
    # Create a binary structure for defining connectivity
    struct = generate_binary_structure(2, 1)
    
    # Apply maximum filter to find local maxima
    neighborhood = maximum_filter(
        spectrogram, 
        size=PEAK_NEIGHBORHOOD_SIZE
    )
    
    # Find peaks (points where value equals local maximum)
    peaks = (spectrogram == neighborhood)
    
    # Apply erosion to remove flat regions
    background = (spectrogram == 0)
    eroded_background = binary_erosion(
        background, 
        structure=struct, 
        border_value=1
    )
    
    # Boolean mask of peaks
    detected_peaks = peaks & ~eroded_background
    
    # Apply amplitude threshold
    detected_peaks = detected_peaks & (spectrogram > MIN_AMPLITUDE)
    
    # Get coordinates of peaks
    freq_idx, time_idx = np.where(detected_peaks)
    
    # Create list of (time, frequency) tuples
    peaks_list = list(zip(time_idx, freq_idx))
    
    # Sort by time
    peaks_list.sort(key=lambda x: x[0])
    
    return peaks_list


# ============================================================================
# FINGERPRINT GENERATION
# ============================================================================

def generate_fingerprints(peaks: List[Tuple[int, int]]) -> List[Tuple[str, int]]:
    """
    Generate fingerprint hashes from peak pairs.
    
    Each fingerprint consists of:
    - Two peak frequencies
    - Time difference between peaks
    
    This creates a robust signature that survives noise and distortion.
    
    Args:
        peaks: List of (time_idx, freq_idx) tuples
        
    Returns:
        List of (hash_str, time_offset) tuples
    """
    fingerprints = []
    
    for i, (t1, f1) in enumerate(peaks):
        # Look at subsequent peaks within the target zone
        for j in range(1, min(FAN_VALUE + 1, len(peaks) - i)):
            t2, f2 = peaks[i + j]
            
            # Calculate time difference
            delta_t = t2 - t1
            
            # Check if within valid time range
            if MIN_TIME_DELTA <= delta_t <= MAX_TIME_DELTA:
                # Create hash from frequency pair and time delta
                # Format: "f1|f2|delta_t"
                hash_input = f"{f1}|{f2}|{delta_t}"
                
                # Generate compact hash
                hash_value = hashlib.md5(hash_input.encode()).hexdigest()[:16]
                
                # Store hash with anchor time offset
                fingerprints.append((hash_value, t1))
    
    return fingerprints


# ============================================================================
# MAIN FINGERPRINTING FUNCTION
# ============================================================================

def fingerprint_audio(file_path: str = None, audio_data: np.ndarray = None, 
                      sr: int = SAMPLE_RATE) -> List[Tuple[str, int]]:
    """
    Generate fingerprints from an audio file or audio data.
    
    Args:
        file_path: Path to audio file (optional if audio_data provided)
        audio_data: Audio samples as numpy array (optional if file_path provided)
        sr: Sample rate (only used with audio_data)
        
    Returns:
        List of (hash, time_offset) tuples
    """
    # Load audio if file path provided
    if file_path:
        audio, sr = load_audio(file_path)
    elif audio_data is not None:
        audio = audio_data
    else:
        raise ValueError("Must provide either file_path or audio_data")
    
    # Generate spectrogram
    spectrogram = generate_spectrogram(audio, sr)
    
    # Detect peaks
    peaks = detect_peaks(spectrogram)
    
    # Generate fingerprints
    fingerprints = generate_fingerprints(peaks)
    
    return fingerprints


def fingerprint_audio_bytes(audio_bytes: bytes) -> List[Tuple[str, int]]:
    """
    Generate fingerprints from raw audio bytes.
    
    Args:
        audio_bytes: Raw audio bytes (WAV format)
        
    Returns:
        List of (hash, time_offset) tuples
    """
    audio, sr = load_audio_from_bytes(audio_bytes)
    return fingerprint_audio(audio_data=audio, sr=sr)


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_audio_duration(file_path: str) -> float:
    """Get duration of audio file in seconds."""
    return librosa.get_duration(path=file_path)


def get_fingerprint_stats(fingerprints: List[Tuple[str, int]]) -> Dict:
    """Get statistics about generated fingerprints."""
    if not fingerprints:
        return {"count": 0, "unique_hashes": 0}
    
    hashes = [fp[0] for fp in fingerprints]
    return {
        "count": len(fingerprints),
        "unique_hashes": len(set(hashes)),
        "time_range": (min(fp[1] for fp in fingerprints), 
                       max(fp[1] for fp in fingerprints))
    }
