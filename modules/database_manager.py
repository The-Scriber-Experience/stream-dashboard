"""
Database manager for Stream Companion data storage and retrieval.
Handles storing chat messages, audio transcripts, AI responses, and analytics.
"""

import os
from datetime import datetime, timedelta
from models import (
    db, app, StreamSession, ChatMessage, AudioTranscript, 
    AIResponse, StreamAnalytics, AITrainingData
)
from sqlalchemy import func, desc

class DatabaseManager:
    def __init__(self, logger):
        """Initialize database manager."""
        self.logger = logger
        self.current_session = None
        self.app_context = app.app_context()
        self.app_context.push()
        
        self.logger.log("Database manager initialized")
    
    def start_stream_session(self, platform, channel_name):
        """Start a new streaming session."""
        try:
            session = StreamSession(
                platform=platform,
                channel_name=channel_name,
                start_time=datetime.utcnow()
            )
            
            db.session.add(session)
            db.session.commit()
            
            self.current_session = session
            self.logger.log(f"Started new stream session: {session.id} on {platform}")
            
            return session.id
            
        except Exception as e:
            self.logger.log(f"Error starting stream session: {e}", "ERROR")
            db.session.rollback()
            return None
    
    def end_stream_session(self, viewer_count_avg=None, viewer_count_peak=None):
        """End the current streaming session."""
        if not self.current_session:
            return
        
        try:
            self.current_session.end_time = datetime.utcnow()
            
            if self.current_session.start_time:
                duration = self.current_session.end_time - self.current_session.start_time
                self.current_session.duration_minutes = int(duration.total_seconds() / 60)
            
            if viewer_count_avg:
                self.current_session.viewer_count_avg = viewer_count_avg
            if viewer_count_peak:
                self.current_session.viewer_count_peak = viewer_count_peak
            
            db.session.commit()
            self.logger.log(f"Ended stream session: {self.current_session.id}")
            
            self.current_session = None
            
        except Exception as e:
            self.logger.log(f"Error ending stream session: {e}", "ERROR")
            db.session.rollback()
    
    def store_chat_message(self, username, content, platform, sentiment=None, sentiment_confidence=None):
        """Store a chat message with analysis."""
        if not self.current_session:
            self.logger.log("No active session for chat message", "WARNING")
            return None
        
        try:
            message = ChatMessage(
                session_id=self.current_session.id,
                username=username,
                content=content,
                platform=platform,
                sentiment=sentiment,
                sentiment_confidence=sentiment_confidence,
                word_count=len(content.split()),
                contains_mention='@' in content,
                contains_question='?' in content
            )
            
            db.session.add(message)
            db.session.commit()
            
            self.logger.log(f"Stored chat message from {username}")
            return message.id
            
        except Exception as e:
            self.logger.log(f"Error storing chat message: {e}", "ERROR")
            db.session.rollback()
            return None
    
    def store_audio_transcript(self, content, confidence_score=None, duration_seconds=None, 
                             sentiment=None, sentiment_confidence=None):
        """Store audio transcript with analysis."""
        if not self.current_session:
            self.logger.log("No active session for audio transcript", "WARNING")
            return None
        
        try:
            transcript = AudioTranscript(
                session_id=self.current_session.id,
                content=content,
                confidence_score=confidence_score,
                duration_seconds=duration_seconds,
                sentiment=sentiment,
                sentiment_confidence=sentiment_confidence,
                word_count=len(content.split()),
                speaking_pace=len(content.split()) / max(duration_seconds or 1, 1) * 60  # words per minute
            )
            
            db.session.add(transcript)
            db.session.commit()
            
            self.logger.log(f"Stored audio transcript: {len(content)} characters")
            return transcript.id
            
        except Exception as e:
            self.logger.log(f"Error storing audio transcript: {e}", "ERROR")
            db.session.rollback()
            return None
    
    def store_ai_response(self, content, response_type='auto', trigger_event=None, 
                         context_summary=None, chat_context=None, audio_context=None,
                         sentiment_target=None, model_used='gpt-4o', generation_time_ms=None):
        """Store AI response with context and metadata."""
        if not self.current_session:
            self.logger.log("No active session for AI response", "WARNING")
            return None
        
        try:
            response = AIResponse(
                session_id=self.current_session.id,
                content=content,
                response_type=response_type,
                trigger_event=trigger_event,
                context_summary=context_summary,
                chat_context=chat_context,
                audio_context=audio_context,
                sentiment_target=sentiment_target,
                model_used=model_used,
                generation_time_ms=generation_time_ms,
                token_count=len(content.split())  # Rough estimate
            )
            
            db.session.add(response)
            db.session.commit()
            
            self.logger.log(f"Stored AI response: {len(content)} characters")
            return response.id
            
        except Exception as e:
            self.logger.log(f"Error storing AI response: {e}", "ERROR")
            db.session.rollback()
            return None
    
    def get_recent_chat_messages(self, limit=10, minutes_back=30):
        """Get recent chat messages for context."""
        if not self.current_session:
            return []
        
        try:
            cutoff_time = datetime.utcnow() - timedelta(minutes=minutes_back)
            
            messages = ChatMessage.query.filter(
                ChatMessage.session_id == self.current_session.id,
                ChatMessage.timestamp >= cutoff_time
            ).order_by(desc(ChatMessage.timestamp)).limit(limit).all()
            
            return [{
                'username': msg.username,
                'content': msg.content,
                'timestamp': msg.timestamp.isoformat(),
                'sentiment': msg.sentiment
            } for msg in messages]
            
        except Exception as e:
            self.logger.log(f"Error getting recent chat messages: {e}", "ERROR")
            return []
    
    def get_recent_audio_transcripts(self, limit=5, minutes_back=10):
        """Get recent audio transcripts for context."""
        if not self.current_session:
            return []
        
        try:
            cutoff_time = datetime.utcnow() - timedelta(minutes=minutes_back)
            
            transcripts = AudioTranscript.query.filter(
                AudioTranscript.session_id == self.current_session.id,
                AudioTranscript.timestamp >= cutoff_time
            ).order_by(desc(AudioTranscript.timestamp)).limit(limit).all()
            
            return [{
                'content': t.content,
                'timestamp': t.timestamp.isoformat(),
                'confidence': t.confidence_score,
                'sentiment': t.sentiment
            } for t in transcripts]
            
        except Exception as e:
            self.logger.log(f"Error getting recent audio transcripts: {e}", "ERROR")
            return []
    
    def get_session_statistics(self, session_id=None):
        """Get comprehensive statistics for a session."""
        target_session = session_id or (self.current_session.id if self.current_session else None)
        if not target_session:
            return {}
        
        try:
            # Get basic counts
            chat_count = ChatMessage.query.filter_by(session_id=target_session).count()
            audio_count = AudioTranscript.query.filter_by(session_id=target_session).count()
            ai_count = AIResponse.query.filter_by(session_id=target_session).count()
            
            # Get sentiment analysis
            chat_sentiments = db.session.query(
                ChatMessage.sentiment, 
                func.count(ChatMessage.sentiment)
            ).filter_by(session_id=target_session).group_by(ChatMessage.sentiment).all()
            
            # Get unique chatters
            unique_chatters = db.session.query(
                func.count(func.distinct(ChatMessage.username))
            ).filter_by(session_id=target_session).scalar()
            
            return {
                'session_id': target_session,
                'chat_messages': chat_count,
                'audio_transcripts': audio_count,
                'ai_responses': ai_count,
                'unique_chatters': unique_chatters or 0,
                'sentiment_breakdown': dict(chat_sentiments) if chat_sentiments else {},
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            self.logger.log(f"Error getting session statistics: {e}", "ERROR")
            return {}
    
    def create_training_data(self, context_type, input_text, target_response, 
                           response_quality_score=None, context_metadata=None):
        """Create training data entry for AI improvement."""
        try:
            training_data = AITrainingData(
                context_type=context_type,
                input_text=input_text,
                target_response=target_response,
                response_quality_score=response_quality_score,
                context_metadata=context_metadata,
                source_session_id=self.current_session.id if self.current_session else None
            )
            
            db.session.add(training_data)
            db.session.commit()
            
            self.logger.log(f"Created training data entry: {context_type}")
            return training_data.id
            
        except Exception as e:
            self.logger.log(f"Error creating training data: {e}", "ERROR")
            db.session.rollback()
            return None
    
    def get_training_data(self, context_type=None, limit=1000):
        """Retrieve training data for AI model improvement."""
        try:
            query = AITrainingData.query
            
            if context_type:
                query = query.filter_by(context_type=context_type)
            
            training_data = query.filter_by(used_for_training=False).limit(limit).all()
            
            return [{
                'id': td.id,
                'context_type': td.context_type,
                'input_text': td.input_text,
                'target_response': td.target_response,
                'quality_score': td.response_quality_score,
                'metadata': td.context_metadata
            } for td in training_data]
            
        except Exception as e:
            self.logger.log(f"Error getting training data: {e}", "ERROR")
            return []
    
    def mark_training_data_used(self, training_data_ids, epoch=None):
        """Mark training data as used."""
        try:
            AITrainingData.query.filter(
                AITrainingData.id.in_(training_data_ids)
            ).update({
                'used_for_training': True,
                'training_epoch': epoch
            }, synchronize_session=False)
            
            db.session.commit()
            self.logger.log(f"Marked {len(training_data_ids)} training entries as used")
            
        except Exception as e:
            self.logger.log(f"Error marking training data as used: {e}", "ERROR")
            db.session.rollback()
    
    def cleanup_old_data(self, days_to_keep=30):
        """Clean up old data to manage database size."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            
            # Delete old sessions and related data
            old_sessions = StreamSession.query.filter(
                StreamSession.created_at < cutoff_date
            ).all()
            
            for session in old_sessions:
                # Delete related data
                ChatMessage.query.filter_by(session_id=session.id).delete()
                AudioTranscript.query.filter_by(session_id=session.id).delete()
                AIResponse.query.filter_by(session_id=session.id).delete()
                
                # Delete session
                db.session.delete(session)
            
            db.session.commit()
            self.logger.log(f"Cleaned up {len(old_sessions)} old sessions")
            
        except Exception as e:
            self.logger.log(f"Error cleaning up old data: {e}", "ERROR")
            db.session.rollback()
    
    def close(self):
        """Close database connection."""
        try:
            if self.current_session:
                self.end_stream_session()
            
            self.app_context.pop()
            self.logger.log("Database manager closed")
            
        except Exception as e:
            self.logger.log(f"Error closing database manager: {e}", "ERROR")