"""
Chat handling module for monitoring and responding to stream chat messages.
Supports multiple streaming platforms with modular architecture.
"""

import time
import json
import threading
import requests
from datetime import datetime, timedelta
from collections import deque

class ChatHandler:
    def __init__(self, config, logger):
        """Initialize chat handler with platform-specific configuration."""
        self.config = config
        self.logger = logger
        
        self.platform = config.get('platform', 'twitch').lower()
        self.username = config.get('username', '')
        self.oauth_token = config.get('oauth_token', '')
        self.channel = config.get('channel', '')
        self.max_response_length = config.get('max_response_length', 280)
        
        # Message storage
        self.message_queue = deque(maxlen=100)
        self.sent_messages = deque(maxlen=50)
        self.last_message_time = datetime.now()
        
        # Connection status
        self.connected = False
        self.last_connection_attempt = None
        self.connection_errors = 0
        
        # Rate limiting
        self.message_rate_limit = 1  # messages per second
        self.last_sent_time = datetime.now() - timedelta(seconds=2)
        
        # Initialize platform-specific handler
        self.platform_handler = self._get_platform_handler()
        
        self.logger.log(f"Chat handler initialized for {self.platform}")
    
    def _get_platform_handler(self):
        """Get platform-specific chat handler."""
        if self.platform == 'twitch':
            return TwitchChatHandler(self.config, self.logger)
        elif self.platform == 'youtube':
            return YouTubeChatHandler(self.config, self.logger)
        else:
            self.logger.log(f"Unsupported platform: {self.platform}", "WARNING")
            return MockChatHandler(self.config, self.logger)
    
    def get_new_messages(self):
        """Get new chat messages from the platform."""
        try:
            messages = self.platform_handler.fetch_messages()
            new_messages = []
            
            for msg in messages:
                # Filter out bot's own messages
                if msg.get('username', '').lower() != self.username.lower():
                    self.message_queue.append(msg)
                    new_messages.append(msg)
                    self.last_message_time = datetime.now()
            
            self.connected = True
            self.connection_errors = 0
            return new_messages
            
        except Exception as e:
            self.logger.log(f"Error fetching chat messages: {e}", "ERROR")
            self.connected = False
            self.connection_errors += 1
            return []
    
    def send_message(self, message):
        """Send message to chat with rate limiting."""
        if not message or len(message.strip()) == 0:
            return False
        
        # Apply rate limiting
        now = datetime.now()
        time_since_last = (now - self.last_sent_time).total_seconds()
        if time_since_last < (1 / self.message_rate_limit):
            self.logger.log("Message rate limited, skipping", "WARNING")
            return False
        
        # Truncate message if too long
        if len(message) > self.max_response_length:
            message = message[:self.max_response_length - 3] + "..."
        
        try:
            success = self.platform_handler.send_message(message)
            if success:
                self.sent_messages.append({
                    'content': message,
                    'timestamp': now.isoformat(),
                    'platform': self.platform
                })
                self.last_sent_time = now
                self.logger.log(f"Message sent successfully: {message}")
                return True
            else:
                self.logger.log("Failed to send message", "ERROR")
                return False
                
        except Exception as e:
            self.logger.log(f"Error sending message: {e}", "ERROR")
            return False
    
    def get_viewer_count(self):
        """Get current viewer count from the platform."""
        try:
            return self.platform_handler.get_viewer_count()
        except Exception as e:
            self.logger.log(f"Error getting viewer count: {e}", "ERROR")
            return 0
    
    def get_status(self):
        """Get current chat handler status."""
        return {
            'platform': self.platform,
            'connected': self.connected,
            'channel': self.channel,
            'message_count': len(self.message_queue),
            'sent_count': len(self.sent_messages),
            'last_message_time': self.last_message_time.isoformat() if self.last_message_time else None,
            'connection_errors': self.connection_errors,
            'viewer_count': self.get_viewer_count()
        }
    
    def stop(self):
        """Stop chat handler and cleanup."""
        try:
            if self.platform_handler:
                self.platform_handler.stop()
            self.logger.log("Chat handler stopped")
        except Exception as e:
            self.logger.log(f"Error stopping chat handler: {e}", "ERROR")

class TwitchChatHandler:
    """Twitch-specific chat implementation using IRC."""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.username = config.get('username', '')
        self.oauth_token = config.get('oauth_token', '')
        self.channel = config.get('channel', '')
        
        # Simple HTTP-based approach for demonstration
        # In production, use proper IRC connection or Twitch API
        self.base_url = "https://api.twitch.tv/helix"
        self.headers = {
            'Client-ID': config.get('client_id', ''),
            'Authorization': f'Bearer {self.oauth_token}'
        }
        
        self.last_message_id = None
    
    def fetch_messages(self):
        """Fetch recent chat messages from Twitch."""
        # Simplified implementation - in production use IRC or WebSocket
        # This is a placeholder that would need proper Twitch API integration
        messages = []
        
        try:
            # Mock implementation for development
            # Replace with actual Twitch chat API calls
            if self.channel and self.oauth_token:
                # Would fetch from actual Twitch chat here
                pass
            
        except Exception as e:
            self.logger.log(f"Error fetching Twitch messages: {e}", "ERROR")
        
        return messages
    
    def send_message(self, message):
        """Send message to Twitch chat."""
        try:
            # Simplified implementation - would use IRC or Twitch API
            # This is a placeholder for actual implementation
            if self.channel and self.oauth_token and message:
                self.logger.log(f"Would send to Twitch: {message}")
                return True
            return False
            
        except Exception as e:
            self.logger.log(f"Error sending Twitch message: {e}", "ERROR")
            return False
    
    def get_viewer_count(self):
        """Get current viewer count from Twitch."""
        try:
            if not self.channel or not self.oauth_token:
                return 0
            
            # Would use Twitch API to get viewer count
            # Placeholder implementation
            return 0
            
        except Exception as e:
            self.logger.log(f"Error getting Twitch viewer count: {e}", "ERROR")
            return 0
    
    def stop(self):
        """Stop Twitch chat handler."""
        pass

class YouTubeChatHandler:
    """YouTube-specific chat implementation."""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.api_key = config.get('api_key', '')
        self.video_id = config.get('video_id', '')
        
    def fetch_messages(self):
        """Fetch recent chat messages from YouTube."""
        # Placeholder for YouTube Live Chat API integration
        return []
    
    def send_message(self, message):
        """Send message to YouTube chat."""
        # Placeholder for YouTube API integration
        return False
    
    def get_viewer_count(self):
        """Get current viewer count from YouTube."""
        return 0
    
    def stop(self):
        """Stop YouTube chat handler."""
        pass

class MockChatHandler:
    """Mock chat handler for testing and development."""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.message_counter = 0
    
    def fetch_messages(self):
        """Return mock messages for testing."""
        # Generate occasional mock messages for testing
        import random
        if random.random() < 0.1:  # 10% chance of new message
            self.message_counter += 1
            return [{
                'username': f'viewer_{self.message_counter}',
                'content': f'Test message {self.message_counter}',
                'timestamp': datetime.now().isoformat(),
                'platform': 'mock'
            }]
        return []
    
    def send_message(self, message):
        """Mock sending message."""
        self.logger.log(f"Mock chat send: {message}")
        return True
    
    def get_viewer_count(self):
        """Return mock viewer count."""
        import random
        return random.randint(0, 5)
    
    def stop(self):
        """Stop mock handler."""
        pass
