"""
Audio processing module for real-time speech recognition and transcription.
Handles microphone input, noise detection, and speech-to-text conversion.
"""

import threading
import time
import wave
import tempfile
import os
from datetime import datetime
try:
    import pyaudio
    import speech_recognition as sr
except ImportError as e:
    print(f"Missing audio dependencies: {e}")
    print("Install with: pip install pyaudio SpeechRecognition")

class AudioProcessor:
    def __init__(self, config, logger):
        """Initialize audio processor with configuration."""
        self.config = config
        self.logger = logger
        self.running = False
        
        # Audio settings
        self.sample_rate = config.get('sample_rate', 16000)
        self.chunk_size = config.get('chunk_size', 1024)
        self.device_index = config.get('device_index', None)
        self.silence_threshold = config.get('silence_threshold', 500)
        self.min_speech_duration = config.get('min_speech_duration', 2.0)
        
        # Initialize audio components
        try:
            self.audio = pyaudio.PyAudio()
            self.recognizer = sr.Recognizer()
            self.microphone = sr.Microphone(
                device_index=self.device_index,
                sample_rate=self.sample_rate,
                chunk_size=self.chunk_size
            )
            
            # Adjust for ambient noise
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
                
            self.logger.log("Audio processor initialized successfully")
            
        except Exception as e:
            self.logger.log(f"Error initializing audio processor: {e}", "ERROR")
            self.audio = None
            self.recognizer = None
            self.microphone = None
        
        # Audio buffer and processing
        self.audio_buffer = []
        self.last_transcript = ""
        self.is_recording = False
        self.last_activity = datetime.now()
        
        # Status tracking
        self.status = {
            'initialized': self.audio is not None,
            'recording': False,
            'last_transcript_time': None,
            'error_count': 0
        }
    
    def process_audio(self):
        """Process audio input and return transcript if speech detected."""
        if not self.audio or not self.recognizer:
            return None
        
        try:
            # Listen for audio with timeout
            with self.microphone as source:
                # Listen for phrase with timeout
                try:
                    audio = self.recognizer.listen(
                        source, 
                        timeout=1, 
                        phrase_time_limit=5
                    )
                    self.status['recording'] = True
                    
                    # Attempt transcription
                    transcript = self.transcribe_audio(audio)
                    if transcript:
                        self.last_transcript = transcript
                        self.status['last_transcript_time'] = datetime.now().isoformat()
                        self.last_activity = datetime.now()
                        return transcript
                        
                except sr.WaitTimeoutError:
                    # No speech detected within timeout
                    self.status['recording'] = False
                    return None
                    
        except Exception as e:
            self.logger.log(f"Error processing audio: {e}", "ERROR")
            self.status['error_count'] += 1
            return None
        
        finally:
            self.status['recording'] = False
        
        return None
    
    def transcribe_audio(self, audio_data):
        """Transcribe audio data to text using speech recognition."""
        try:
            # Try Google Speech Recognition first (free tier)
            try:
                transcript = self.recognizer.recognize_google(audio_data)
                if transcript and len(transcript.strip()) > 0:
                    self.logger.log(f"Speech recognized: {transcript}")
                    return transcript.strip()
            except sr.UnknownValueError:
                # Speech was not understood
                return None
            except sr.RequestError as e:
                self.logger.log(f"Google Speech Recognition error: {e}", "WARNING")
                
            # Fallback to offline recognition if available
            try:
                transcript = self.recognizer.recognize_sphinx(audio_data)
                if transcript and len(transcript.strip()) > 0:
                    self.logger.log(f"Offline speech recognized: {transcript}")
                    return transcript.strip()
            except sr.UnknownValueError:
                return None
            except sr.RequestError:
                # Sphinx not available
                pass
                
        except Exception as e:
            self.logger.log(f"Error transcribing audio: {e}", "ERROR")
            
        return None
    
    def get_audio_devices(self):
        """Get list of available audio input devices."""
        if not self.audio:
            return []
        
        devices = []
        try:
            for i in range(self.audio.get_device_count()):
                device_info = self.audio.get_device_info_by_index(i)
                if device_info['maxInputChannels'] > 0:
                    devices.append({
                        'index': i,
                        'name': device_info['name'],
                        'sample_rate': int(device_info['defaultSampleRate'])
                    })
        except Exception as e:
            self.logger.log(f"Error getting audio devices: {e}", "ERROR")
        
        return devices
    
    def test_microphone(self):
        """Test microphone functionality."""
        if not self.microphone or not self.recognizer:
            return False
        
        try:
            with self.microphone as source:
                self.logger.log("Testing microphone... Please speak for 3 seconds")
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=3)
                
            transcript = self.transcribe_audio(audio)
            if transcript:
                self.logger.log(f"Microphone test successful: '{transcript}'")
                return True
            else:
                self.logger.log("Microphone test: No speech detected", "WARNING")
                return False
                
        except Exception as e:
            self.logger.log(f"Microphone test failed: {e}", "ERROR")
            return False
    
    def get_status(self):
        """Get current audio processor status."""
        return {
            **self.status,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None,
            'last_transcript': self.last_transcript,
            'device_count': self.audio.get_device_count() if self.audio else 0
        }
    
    def stop(self):
        """Stop audio processing and cleanup resources."""
        self.running = False
        
        try:
            if self.audio:
                self.audio.terminate()
                self.logger.log("Audio processor stopped")
        except Exception as e:
            self.logger.log(f"Error stopping audio processor: {e}", "ERROR")
