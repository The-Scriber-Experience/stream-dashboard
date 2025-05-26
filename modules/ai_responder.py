"""
AI response generation module using OpenAI GPT for contextual chat responses.
Handles personality configuration, sentiment analysis, and response generation.
"""

import json
import os
import time
import random
from datetime import datetime, timedelta
from openai import OpenAI

class AIResponder:
    def __init__(self, config, logger):
        """Initialize AI responder with OpenAI configuration."""
        self.config = config
        self.logger = logger
        
        # OpenAI configuration
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            self.logger.log("OpenAI API key not found in environment variables", "ERROR")
            self.client = None
        else:
            self.client = OpenAI(api_key=self.api_key)
        
        # AI settings
        self.personality = config.get('personality', 'friendly and engaging stream companion')
        self.response_delay_min = config.get('response_delay_min', 2)
        self.response_delay_max = config.get('response_delay_max', 5)
        self.context_window = config.get('context_window', 10)
        self.sentiment_threshold = config.get('sentiment_threshold', 0.6)
        
        # Response tracking
        self.last_response_time = datetime.now() - timedelta(minutes=5)
        self.response_count = 0
        self.context_memory = []
        
        # Status tracking
        self.status = {
            'api_available': self.client is not None,
            'last_response_time': None,
            'response_count': 0,
            'error_count': 0,
            'current_sentiment': 'neutral'
        }
        
        self.logger.log("AI responder initialized")
    
    def generate_response(self, context):
        """Generate AI response based on current context."""
        if not self.client:
            self.logger.log("OpenAI client not available", "ERROR")
            return None
        
        try:
            # Apply response delay
            now = datetime.now()
            time_since_last = (now - self.last_response_time).total_seconds()
            min_delay = random.uniform(self.response_delay_min, self.response_delay_max)
            
            if time_since_last < min_delay:
                return None
            
            # Analyze sentiment first
            sentiment = self.analyze_sentiment(context)
            self.status['current_sentiment'] = sentiment.get('sentiment', 'neutral')
            
            # Generate contextual response
            response = self.create_contextual_response(context, sentiment)
            
            if response:
                self.last_response_time = now
                self.response_count += 1
                self.status['last_response_time'] = now.isoformat()
                self.status['response_count'] = self.response_count
                
                # Store in context memory
                self.context_memory.append({
                    'type': 'ai_response',
                    'content': response,
                    'timestamp': now.isoformat(),
                    'context_summary': self.summarize_context(context)
                })
                
                # Keep context memory limited
                if len(self.context_memory) > self.context_window:
                    self.context_memory = self.context_memory[-self.context_window:]
                
                return response
            
        except Exception as e:
            self.logger.log(f"Error generating AI response: {e}", "ERROR")
            self.status['error_count'] += 1
        
        return None
    
    def analyze_sentiment(self, context):
        """Analyze sentiment of current context."""
        try:
            # Combine recent chat messages and audio for sentiment analysis
            text_content = []
            
            # Add recent chat messages
            for msg in context.get('chat_messages', [])[-5:]:
                text_content.append(msg.get('content', ''))
            
            # Add recent audio transcript
            audio_transcript = context.get('audio_transcript', '')
            if audio_transcript:
                text_content.append(audio_transcript)
            
            if not text_content:
                return {'sentiment': 'neutral', 'confidence': 0.5}
            
            combined_text = ' '.join(text_content)
            
            # the newest OpenAI model is "gpt-4o" which was released May 13, 2024.
            # do not change this unless explicitly requested by the user
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a sentiment analysis expert. Analyze the sentiment of the text and respond with JSON containing 'sentiment' (positive/negative/neutral) and 'confidence' (0-1)."
                    },
                    {
                        "role": "user",
                        "content": f"Analyze the sentiment of this stream content: {combined_text}"
                    }
                ],
                response_format={"type": "json_object"},
                max_tokens=100
            )
            
            result = json.loads(response.choices[0].message.content)
            return {
                'sentiment': result.get('sentiment', 'neutral'),
                'confidence': max(0, min(1, result.get('confidence', 0.5)))
            }
            
        except Exception as e:
            self.logger.log(f"Error analyzing sentiment: {e}", "ERROR")
            return {'sentiment': 'neutral', 'confidence': 0.5}
    
    def create_contextual_response(self, context, sentiment):
        """Create a contextual response based on current stream state."""
        try:
            # Build context prompt
            context_prompt = self.build_context_prompt(context, sentiment)
            
            # the newest OpenAI model is "gpt-4o" which was released May 13, 2024.
            # do not change this unless explicitly requested by the user
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "system",
                        "content": f"""You are a {self.personality}. You're helping with a live stream by providing engaging responses.
                        
                        Guidelines:
                        - Keep responses under 280 characters
                        - Be conversational and natural
                        - Reference stream content when relevant
                        - Match the current mood/sentiment
                        - Don't be overly promotional or repetitive
                        - Use emotes sparingly and appropriately
                        """
                    },
                    {
                        "role": "user",
                        "content": context_prompt
                    }
                ],
                max_tokens=100,
                temperature=0.7
            )
            
            response_text = response.choices[0].message.content.strip()
            
            # Clean up response
            response_text = self.clean_response(response_text)
            
            return response_text
            
        except Exception as e:
            self.logger.log(f"Error creating contextual response: {e}", "ERROR")
            return None
    
    def build_context_prompt(self, context, sentiment):
        """Build a context-aware prompt for response generation."""
        prompt_parts = []
        
        # Current sentiment
        sentiment_text = sentiment.get('sentiment', 'neutral')
        confidence = sentiment.get('confidence', 0.5)
        prompt_parts.append(f"Current mood: {sentiment_text} (confidence: {confidence:.2f})")
        
        # Recent chat messages
        recent_messages = context.get('chat_messages', [])[-3:]
        if recent_messages:
            prompt_parts.append("Recent chat:")
            for msg in recent_messages:
                username = msg.get('username', 'Unknown')
                content = msg.get('content', '')
                prompt_parts.append(f"  {username}: {content}")
        
        # Audio transcript
        audio_transcript = context.get('audio_transcript', '')
        if audio_transcript:
            prompt_parts.append(f"Stream audio: {audio_transcript}")
        
        # Context memory
        if self.context_memory:
            recent_context = self.context_memory[-2:]
            prompt_parts.append("Recent context:")
            for item in recent_context:
                if item['type'] == 'ai_response':
                    prompt_parts.append(f"  Previous response: {item['content']}")
        
        # Request for response
        if not recent_messages and not audio_transcript:
            prompt_parts.append("The stream seems quiet. Generate an engaging conversation starter.")
        else:
            prompt_parts.append("Generate an appropriate response to the current stream situation.")
        
        return '\n'.join(prompt_parts)
    
    def clean_response(self, response):
        """Clean and validate AI response."""
        if not response:
            return None
        
        # Remove quotes if the response is wrapped in them
        response = response.strip('"\'')
        
        # Remove common AI prefixes
        prefixes_to_remove = [
            "AI:", "Bot:", "Response:", "Reply:", 
            "I would say:", "I think:", "My response:"
        ]
        
        for prefix in prefixes_to_remove:
            if response.startswith(prefix):
                response = response[len(prefix):].strip()
        
        # Ensure it's not too long
        if len(response) > 280:
            response = response[:277] + "..."
        
        # Ensure it's not empty after cleaning
        if len(response.strip()) < 3:
            return None
        
        return response.strip()
    
    def summarize_context(self, context):
        """Create a brief summary of current context for memory."""
        summary_parts = []
        
        if context.get('chat_messages'):
            msg_count = len(context['chat_messages'])
            summary_parts.append(f"{msg_count} chat messages")
        
        if context.get('audio_transcript'):
            summary_parts.append("audio activity")
        
        return ', '.join(summary_parts) if summary_parts else 'quiet stream'
    
    def get_status(self):
        """Get current AI responder status."""
        return {
            **self.status,
            'context_memory_size': len(self.context_memory),
            'last_response_time': self.last_response_time.isoformat() if self.last_response_time else None
        }
