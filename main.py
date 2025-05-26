#!/usr/bin/env python3
"""
AI-powered Stream Companion
Main application entry point that coordinates audio processing, chat monitoring, and AI responses.
"""

import os
import json
import time
import threading
import signal
import sys
from datetime import datetime
from modules.audio_processor import AudioProcessor
from modules.chat_handler import ChatHandler
from modules.ai_responder import AIResponder
from modules.logger import StreamLogger
from modules.database_manager import DatabaseManager
from web.app import WebApp

class StreamCompanion:
    def __init__(self):
        """Initialize the Stream Companion application."""
        self.config = self.load_config()
        self.running = False
        
        # Initialize modules
        self.logger = StreamLogger()
        self.database_manager = DatabaseManager(self.logger)
        self.audio_processor = AudioProcessor(self.config['audio'], self.logger)
        self.chat_handler = ChatHandler(self.config['chat'], self.logger)
        self.ai_responder = AIResponder(self.config['ai'], self.logger)
        self.web_app = WebApp(self.config['web'], self.logger, self)
        
        # Threading events
        self.shutdown_event = threading.Event()
        
        # Context storage
        self.current_context = {
            'audio_transcript': '',
            'chat_messages': [],
            'sentiment': 'neutral',
            'last_activity': datetime.now().isoformat()
        }
        
        self.logger.log("StreamCompanion initialized successfully")
    
    def load_config(self):
        """Load configuration from config.json."""
        try:
            with open('config.json', 'r') as f:
                config = json.load(f)
            return config
        except FileNotFoundError:
            self.logger.log("Config file not found, creating default config", "ERROR")
            default_config = self.create_default_config()
            with open('config.json', 'w') as f:
                json.dump(default_config, f, indent=4)
            return default_config
        except Exception as e:
            self.logger.log(f"Error loading config: {e}", "ERROR")
            return self.create_default_config()
    
    def create_default_config(self):
        """Create default configuration."""
        return {
            "audio": {
                "device_index": None,
                "sample_rate": 16000,
                "chunk_size": 1024,
                "silence_threshold": 500,
                "min_speech_duration": 2.0
            },
            "chat": {
                "platform": "twitch",
                "username": "",
                "oauth_token": "",
                "channel": "",
                "response_probability": 0.3,
                "max_response_length": 280
            },
            "ai": {
                "personality": "friendly and engaging stream companion",
                "response_delay_min": 2,
                "response_delay_max": 5,
                "context_window": 10,
                "sentiment_threshold": 0.6
            },
            "web": {
                "host": "0.0.0.0",
                "port": 5000,
                "debug": False
            },
            "logging": {
                "level": "INFO",
                "max_file_size_mb": 10,
                "backup_count": 3
            }
        }
    
    def start(self):
        """Start all components of the stream companion."""
        if self.running:
            self.logger.log("StreamCompanion is already running", "WARNING")
            return
        
        self.running = True
        self.logger.log("Starting StreamCompanion...")
        
        # Start database session for this stream
        platform = self.config['chat'].get('platform', 'twitch')
        channel = self.config['chat'].get('channel', 'unknown')
        self.database_manager.start_stream_session(platform, channel)
        
        try:
            # Start background threads
            self.audio_thread = threading.Thread(target=self.audio_loop, daemon=True)
            self.chat_thread = threading.Thread(target=self.chat_loop, daemon=True)
            self.ai_thread = threading.Thread(target=self.ai_loop, daemon=True)
            
            self.audio_thread.start()
            self.chat_thread.start()
            self.ai_thread.start()
            
            # Start web interface
            self.web_thread = threading.Thread(target=self.web_app.run, daemon=True)
            self.web_thread.start()
            
            self.logger.log("All components started successfully")
            
            # Main loop
            self.main_loop()
            
        except Exception as e:
            self.logger.log(f"Error starting StreamCompanion: {e}", "ERROR")
            self.stop()
    
    def audio_loop(self):
        """Main audio processing loop."""
        while self.running and not self.shutdown_event.is_set():
            try:
                transcript = self.audio_processor.process_audio()
                if transcript:
                    self.current_context['audio_transcript'] = transcript
                    self.current_context['last_activity'] = datetime.now().isoformat()
                    self.logger.log(f"Audio transcript: {transcript}")
                    
                    # Store audio transcript in database
                    self.database_manager.store_audio_transcript(transcript)
                    
                time.sleep(0.1)  # Small delay to prevent CPU overload
                
            except Exception as e:
                self.logger.log(f"Error in audio loop: {e}", "ERROR")
                time.sleep(1)
    
    def chat_loop(self):
        """Main chat monitoring loop."""
        while self.running and not self.shutdown_event.is_set():
            try:
                messages = self.chat_handler.get_new_messages()
                if messages:
                    self.current_context['chat_messages'].extend(messages)
                    # Keep only recent messages
                    self.current_context['chat_messages'] = \
                        self.current_context['chat_messages'][-self.config['ai']['context_window']:]
                    self.current_context['last_activity'] = datetime.now().isoformat()
                    
                    for msg in messages:
                        self.logger.log(f"Chat message from {msg['username']}: {msg['content']}")
                        
                        # Store chat message in database
                        self.database_manager.store_chat_message(
                            msg['username'], 
                            msg['content'], 
                            msg.get('platform', 'unknown')
                        )
                
                time.sleep(1)  # Check for new messages every second
                
            except Exception as e:
                self.logger.log(f"Error in chat loop: {e}", "ERROR")
                time.sleep(5)
    
    def ai_loop(self):
        """Main AI response generation loop."""
        while self.running and not self.shutdown_event.is_set():
            try:
                # Check if we should generate a response
                if self.should_generate_response():
                    response = self.ai_responder.generate_response(self.current_context)
                    if response:
                        self.chat_handler.send_message(response)
                        self.logger.log(f"AI response sent: {response}")
                        
                        # Store AI response in database
                        self.database_manager.store_ai_response(
                            response,
                            response_type='auto',
                            trigger_event='scheduled_check',
                            context_summary=f"Chat messages: {len(self.current_context.get('chat_messages', []))}, Audio: {bool(self.current_context.get('audio_transcript'))}"
                        )
                
                time.sleep(5)  # Check every 5 seconds
                
            except Exception as e:
                self.logger.log(f"Error in AI loop: {e}", "ERROR")
                time.sleep(10)
    
    def should_generate_response(self):
        """Determine if AI should generate a response based on context."""
        # Check if there are recent chat messages or audio activity
        recent_messages = len(self.current_context['chat_messages']) > 0
        recent_audio = len(self.current_context['audio_transcript']) > 0
        
        # Check viewer count (simplified - always respond when no viewers)
        viewer_count = self.chat_handler.get_viewer_count()
        
        if viewer_count == 0:
            return True  # Always respond when no viewers
        
        # Probability-based response for active chat
        if recent_messages or recent_audio:
            import random
            return random.random() < self.config['chat']['response_probability']
        
        return False
    
    def main_loop(self):
        """Main application loop."""
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            self.logger.log("Received interrupt signal, shutting down...")
            self.stop()
    
    def stop(self):
        """Stop all components gracefully."""
        if not self.running:
            return
        
        self.logger.log("Stopping StreamCompanion...")
        self.running = False
        self.shutdown_event.set()
        
        # Stop individual components
        try:
            self.audio_processor.stop()
            self.chat_handler.stop()
            self.web_app.stop()
            self.database_manager.close()
        except Exception as e:
            self.logger.log(f"Error during shutdown: {e}", "ERROR")
        
        self.logger.log("StreamCompanion stopped")
    
    def get_status(self):
        """Get current status for web interface."""
        return {
            'running': self.running,
            'context': self.current_context,
            'audio_status': self.audio_processor.get_status(),
            'chat_status': self.chat_handler.get_status(),
            'ai_status': self.ai_responder.get_status()
        }

def signal_handler(signum, frame):
    """Handle shutdown signals."""
    print("\nReceived shutdown signal...")
    if 'app' in globals():
        app.stop()
    sys.exit(0)

if __name__ == "__main__":
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create and start the application
    app = StreamCompanion()
    
    try:
        app.start()
    except Exception as e:
        print(f"Fatal error: {e}")
        app.stop()
        sys.exit(1)
