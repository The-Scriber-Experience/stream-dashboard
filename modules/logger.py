"""
Logging module for Stream Companion with file rotation and structured logging.
Handles application logs, stream data collection, and error tracking.
"""

import os
import json
import logging
import logging.handlers
from datetime import datetime
from pathlib import Path

class StreamLogger:
    def __init__(self, config=None):
        """Initialize logger with configuration."""
        if config is None:
            config = {
                'level': 'INFO',
                'max_file_size_mb': 10,
                'backup_count': 3
            }
        
        self.config = config
        
        # Create logs directory
        self.log_dir = Path('logs')
        self.log_dir.mkdir(exist_ok=True)
        
        # Create data directory for stream data collection
        self.data_dir = Path('data')
        self.data_dir.mkdir(exist_ok=True)
        
        # Setup application logger
        self.setup_app_logger()
        
        # Setup stream data logger
        self.setup_data_logger()
        
        self.log("StreamLogger initialized")
    
    def setup_app_logger(self):
        """Setup main application logger with rotation."""
        self.app_logger = logging.getLogger('stream_companion')
        self.app_logger.setLevel(getattr(logging, self.config.get('level', 'INFO')))
        
        # Clear existing handlers
        self.app_logger.handlers.clear()
        
        # File handler with rotation
        log_file = self.log_dir / 'stream_companion.log'
        max_bytes = self.config.get('max_file_size_mb', 10) * 1024 * 1024
        backup_count = self.config.get('backup_count', 3)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count
        )
        
        # Console handler
        console_handler = logging.StreamHandler()
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # Add handlers
        self.app_logger.addHandler(file_handler)
        self.app_logger.addHandler(console_handler)
    
    def setup_data_logger(self):
        """Setup stream data collection logger."""
        self.data_logger = logging.getLogger('stream_data')
        self.data_logger.setLevel(logging.INFO)
        
        # Clear existing handlers
        self.data_logger.handlers.clear()
        
        # Data file handler
        data_file = self.data_dir / 'stream_data.jsonl'
        data_handler = logging.handlers.RotatingFileHandler(
            data_file,
            maxBytes=50 * 1024 * 1024,  # 50MB for data files
            backupCount=5
        )
        
        # Simple formatter for JSON lines
        data_formatter = logging.Formatter('%(message)s')
        data_handler.setFormatter(data_formatter)
        
        self.data_logger.addHandler(data_handler)
        # Don't propagate to avoid console output for data
        self.data_logger.propagate = False
    
    def log(self, message, level="INFO"):
        """Log application message."""
        log_method = getattr(self.app_logger, level.lower(), self.app_logger.info)
        log_method(message)
    
    def log_stream_data(self, data_type, data):
        """Log stream data for future training and analysis."""
        try:
            log_entry = {
                'timestamp': datetime.now().isoformat(),
                'type': data_type,
                'data': data
            }
            
            self.data_logger.info(json.dumps(log_entry))
            
        except Exception as e:
            self.log(f"Error logging stream data: {e}", "ERROR")
    
    def log_audio_transcript(self, transcript, confidence=None):
        """Log audio transcript data."""
        self.log_stream_data('audio_transcript', {
            'transcript': transcript,
            'confidence': confidence,
            'length': len(transcript)
        })
    
    def log_chat_message(self, username, content, platform):
        """Log chat message data."""
        self.log_stream_data('chat_message', {
            'username': username,
            'content': content,
            'platform': platform,
            'length': len(content)
        })
    
    def log_ai_response(self, response, context_summary, sentiment=None):
        """Log AI response data."""
        self.log_stream_data('ai_response', {
            'response': response,
            'context_summary': context_summary,
            'sentiment': sentiment,
            'length': len(response)
        })
    
    def log_error(self, error, component=None, context=None):
        """Log error with additional context."""
        error_data = {
            'error': str(error),
            'component': component,
            'context': context
        }
        
        self.log_stream_data('error', error_data)
        self.log(f"Error in {component}: {error}", "ERROR")
    
    def get_recent_logs(self, lines=50):
        """Get recent application logs."""
        try:
            log_file = self.log_dir / 'stream_companion.log'
            if not log_file.exists():
                return []
            
            with open(log_file, 'r') as f:
                all_lines = f.readlines()
                return all_lines[-lines:] if len(all_lines) > lines else all_lines
        
        except Exception as e:
            self.log(f"Error reading recent logs: {e}", "ERROR")
            return []
    
    def get_stream_stats(self):
        """Get basic statistics from stream data."""
        try:
            stats = {
                'total_transcripts': 0,
                'total_chat_messages': 0,
                'total_ai_responses': 0,
                'total_errors': 0,
                'data_files': []
            }
            
            # Count entries in current data file
            data_file = self.data_dir / 'stream_data.jsonl'
            if data_file.exists():
                with open(data_file, 'r') as f:
                    for line in f:
                        try:
                            entry = json.loads(line.strip())
                            data_type = entry.get('type', '')
                            
                            if data_type == 'audio_transcript':
                                stats['total_transcripts'] += 1
                            elif data_type == 'chat_message':
                                stats['total_chat_messages'] += 1
                            elif data_type == 'ai_response':
                                stats['total_ai_responses'] += 1
                            elif data_type == 'error':
                                stats['total_errors'] += 1
                        
                        except json.JSONDecodeError:
                            continue
            
            # List data files
            for file_path in self.data_dir.glob('stream_data.jsonl*'):
                stats['data_files'].append({
                    'name': file_path.name,
                    'size': file_path.stat().st_size,
                    'modified': datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                })
            
            return stats
        
        except Exception as e:
            self.log(f"Error getting stream stats: {e}", "ERROR")
            return {}
    
    def export_data(self, start_date=None, end_date=None, data_types=None):
        """Export stream data for analysis."""
        try:
            exported_data = []
            
            data_file = self.data_dir / 'stream_data.jsonl'
            if not data_file.exists():
                return exported_data
            
            with open(data_file, 'r') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        
                        # Filter by date if specified
                        if start_date or end_date:
                            entry_date = datetime.fromisoformat(entry['timestamp'])
                            if start_date and entry_date < start_date:
                                continue
                            if end_date and entry_date > end_date:
                                continue
                        
                        # Filter by data type if specified
                        if data_types and entry.get('type') not in data_types:
                            continue
                        
                        exported_data.append(entry)
                    
                    except json.JSONDecodeError:
                        continue
            
            return exported_data
        
        except Exception as e:
            self.log(f"Error exporting data: {e}", "ERROR")
            return []
    
    def cleanup_old_logs(self, days_to_keep=30):
        """Clean up old log files."""
        try:
            cutoff_date = datetime.now().timestamp() - (days_to_keep * 24 * 60 * 60)
            
            # Clean up application logs
            for log_file in self.log_dir.glob('stream_companion.log.*'):
                if log_file.stat().st_mtime < cutoff_date:
                    log_file.unlink()
                    self.log(f"Removed old log file: {log_file.name}")
            
            # Clean up data logs
            for data_file in self.data_dir.glob('stream_data.jsonl.*'):
                if data_file.stat().st_mtime < cutoff_date:
                    data_file.unlink()
                    self.log(f"Removed old data file: {data_file.name}")
        
        except Exception as e:
            self.log(f"Error cleaning up old logs: {e}", "ERROR")
