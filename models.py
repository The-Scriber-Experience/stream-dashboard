"""
Database models for Stream Companion data storage and AI training.
Stores chat messages, audio transcripts, AI responses, and stream analytics.
"""

import os
from datetime import datetime
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import String, Text, DateTime, Integer, Float, Boolean, JSON

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Initialize Flask app for database
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or "stream-companion-secret"
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

db.init_app(app)

class StreamSession(db.Model):
    """Track individual streaming sessions."""
    __tablename__ = 'stream_sessions'
    
    id = db.Column(Integer, primary_key=True)
    platform = db.Column(String(50), nullable=False)  # twitch, youtube, etc
    channel_name = db.Column(String(100), nullable=False)
    start_time = db.Column(DateTime, default=datetime.utcnow)
    end_time = db.Column(DateTime)
    duration_minutes = db.Column(Integer)
    viewer_count_avg = db.Column(Float)
    viewer_count_peak = db.Column(Integer)
    created_at = db.Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    chat_messages = db.relationship('ChatMessage', backref='session', lazy=True)
    audio_transcripts = db.relationship('AudioTranscript', backref='session', lazy=True)
    ai_responses = db.relationship('AIResponse', backref='session', lazy=True)

class ChatMessage(db.Model):
    """Store chat messages for analysis and training."""
    __tablename__ = 'chat_messages'
    
    id = db.Column(Integer, primary_key=True)
    session_id = db.Column(Integer, db.ForeignKey('stream_sessions.id'), nullable=False)
    username = db.Column(String(100), nullable=False)
    content = db.Column(Text, nullable=False)
    platform = db.Column(String(50), nullable=False)
    timestamp = db.Column(DateTime, default=datetime.utcnow)
    
    # Analysis fields
    sentiment = db.Column(String(20))  # positive, negative, neutral
    sentiment_confidence = db.Column(Float)
    toxicity_score = db.Column(Float)
    word_count = db.Column(Integer)
    contains_mention = db.Column(Boolean, default=False)
    contains_question = db.Column(Boolean, default=False)
    
    # AI training metadata
    response_generated = db.Column(Boolean, default=False)
    response_delay_seconds = db.Column(Float)
    
    created_at = db.Column(DateTime, default=datetime.utcnow)

class AudioTranscript(db.Model):
    """Store audio transcriptions for context and training."""
    __tablename__ = 'audio_transcripts'
    
    id = db.Column(Integer, primary_key=True)
    session_id = db.Column(Integer, db.ForeignKey('stream_sessions.id'), nullable=False)
    content = db.Column(Text, nullable=False)
    confidence_score = db.Column(Float)
    duration_seconds = db.Column(Float)
    timestamp = db.Column(DateTime, default=datetime.utcnow)
    
    # Analysis fields
    sentiment = db.Column(String(20))
    sentiment_confidence = db.Column(Float)
    word_count = db.Column(Integer)
    speaking_pace = db.Column(Float)  # words per minute
    
    # Context metadata
    game_or_activity = db.Column(String(200))
    topic_detected = db.Column(String(200))
    
    created_at = db.Column(DateTime, default=datetime.utcnow)

class AIResponse(db.Model):
    """Store AI-generated responses for training and analysis."""
    __tablename__ = 'ai_responses'
    
    id = db.Column(Integer, primary_key=True)
    session_id = db.Column(Integer, db.ForeignKey('stream_sessions.id'), nullable=False)
    content = db.Column(Text, nullable=False)
    response_type = db.Column(String(50))  # auto, manual, scheduled
    
    # Context when response was generated
    trigger_event = db.Column(String(100))  # chat_message, audio_activity, silence, etc
    context_summary = db.Column(Text)
    chat_context = db.Column(JSON)  # Recent messages that influenced response
    audio_context = db.Column(Text)  # Recent audio transcript
    
    # Response quality metrics
    sentiment_target = db.Column(String(20))
    sentiment_achieved = db.Column(String(20))
    engagement_score = db.Column(Float)  # Measured by subsequent chat activity
    
    # Technical details
    model_used = db.Column(String(50))
    generation_time_ms = db.Column(Integer)
    token_count = db.Column(Integer)
    temperature = db.Column(Float)
    
    timestamp = db.Column(DateTime, default=datetime.utcnow)
    created_at = db.Column(DateTime, default=datetime.utcnow)

class StreamAnalytics(db.Model):
    """Store aggregated stream analytics for insights."""
    __tablename__ = 'stream_analytics'
    
    id = db.Column(Integer, primary_key=True)
    session_id = db.Column(Integer, db.ForeignKey('stream_sessions.id'), nullable=False)
    
    # Time-based metrics (hourly aggregation)
    hour_start = db.Column(DateTime, nullable=False)
    
    # Chat metrics
    total_messages = db.Column(Integer, default=0)
    unique_chatters = db.Column(Integer, default=0)
    messages_per_minute = db.Column(Float, default=0.0)
    average_sentiment = db.Column(Float, default=0.0)
    
    # Audio metrics
    audio_activity_minutes = db.Column(Float, default=0.0)
    average_speaking_pace = db.Column(Float, default=0.0)
    silent_periods_count = db.Column(Integer, default=0)
    
    # AI metrics
    ai_responses_count = db.Column(Integer, default=0)
    average_response_time = db.Column(Float, default=0.0)
    engagement_boost = db.Column(Float, default=0.0)  # Chat increase after AI response
    
    # Viewer metrics
    average_viewers = db.Column(Float, default=0.0)
    peak_viewers = db.Column(Integer, default=0)
    viewer_growth_rate = db.Column(Float, default=0.0)
    
    created_at = db.Column(DateTime, default=datetime.utcnow)
    updated_at = db.Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class AITrainingData(db.Model):
    """Preprocessed training data for AI model improvement."""
    __tablename__ = 'ai_training_data'
    
    id = db.Column(Integer, primary_key=True)
    
    # Input context
    context_type = db.Column(String(50))  # chat_response, conversation_starter, etc
    input_text = db.Column(Text, nullable=False)
    context_metadata = db.Column(JSON)  # Platform, time, viewer count, etc
    
    # Target output
    target_response = db.Column(Text, nullable=False)
    response_quality_score = db.Column(Float)  # 0-1 based on engagement
    
    # Training metadata
    source_session_id = db.Column(Integer, db.ForeignKey('stream_sessions.id'))
    source_response_id = db.Column(Integer, db.ForeignKey('ai_responses.id'))
    
    # Quality indicators
    human_approved = db.Column(Boolean, default=False)
    engagement_metrics = db.Column(JSON)
    
    created_at = db.Column(DateTime, default=datetime.utcnow)
    used_for_training = db.Column(Boolean, default=False)
    training_epoch = db.Column(Integer)

def create_tables():
    """Create all database tables."""
    with app.app_context():
        db.create_all()
        print("Database tables created successfully!")

def get_session_stats(session_id):
    """Get comprehensive stats for a streaming session."""
    session = StreamSession.query.get(session_id)
    if not session:
        return None
    
    stats = {
        'session': {
            'id': session.id,
            'platform': session.platform,
            'channel': session.channel_name,
            'duration_minutes': session.duration_minutes,
            'viewer_stats': {
                'average': session.viewer_count_avg,
                'peak': session.viewer_count_peak
            }
        },
        'chat': {
            'total_messages': len(session.chat_messages),
            'unique_users': len(set(msg.username for msg in session.chat_messages)),
            'sentiment_breakdown': {}
        },
        'audio': {
            'total_transcripts': len(session.audio_transcripts),
            'total_duration': sum(t.duration_seconds or 0 for t in session.audio_transcripts),
            'average_confidence': sum(t.confidence_score or 0 for t in session.audio_transcripts) / max(len(session.audio_transcripts), 1)
        },
        'ai': {
            'total_responses': len(session.ai_responses),
            'average_generation_time': sum(r.generation_time_ms or 0 for r in session.ai_responses) / max(len(session.ai_responses), 1)
        }
    }
    
    return stats

if __name__ == "__main__":
    create_tables()