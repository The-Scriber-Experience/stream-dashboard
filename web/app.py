"""
Web interface for Stream Companion monitoring and configuration.
Provides real-time status updates and configuration management.
"""

import json
import threading
from datetime import datetime
from flask import Flask, render_template, jsonify, request, send_from_directory

class WebApp:
    def __init__(self, config, logger, stream_companion):
        """Initialize web application."""
        self.config = config
        self.logger = logger
        self.stream_companion = stream_companion
        
        self.host = config.get('host', '0.0.0.0')
        self.port = config.get('port', 5000)
        self.debug = config.get('debug', False)
        
        # Initialize Flask app
        self.app = Flask(__name__, 
                        template_folder='templates',
                        static_folder='static')
        
        self.setup_routes()
        self.running = False
        
        self.logger.log("Web app initialized")
    
    def setup_routes(self):
        """Setup Flask routes."""
        
        @self.app.route('/')
        def index():
            """Main dashboard page."""
            return render_template('index.html')
        
        @self.app.route('/api/status')
        def get_status():
            """Get current application status."""
            try:
                status = self.stream_companion.get_status()
                return jsonify({
                    'success': True,
                    'data': status,
                    'timestamp': datetime.now().isoformat()
                })
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e),
                    'timestamp': datetime.now().isoformat()
                }), 500
        
        @self.app.route('/api/config', methods=['GET', 'POST'])
        def manage_config():
            """Get or update configuration."""
            if request.method == 'GET':
                try:
                    return jsonify({
                        'success': True,
                        'data': self.stream_companion.config
                    })
                except Exception as e:
                    return jsonify({
                        'success': False,
                        'error': str(e)
                    }), 500
            
            elif request.method == 'POST':
                try:
                    new_config = request.get_json()
                    
                    # Validate configuration
                    if self.validate_config(new_config):
                        # Save to file
                        with open('config.json', 'w') as f:
                            json.dump(new_config, f, indent=4)
                        
                        self.logger.log("Configuration updated via web interface")
                        
                        return jsonify({
                            'success': True,
                            'message': 'Configuration updated successfully'
                        })
                    else:
                        return jsonify({
                            'success': False,
                            'error': 'Invalid configuration'
                        }), 400
                        
                except Exception as e:
                    return jsonify({
                        'success': False,
                        'error': str(e)
                    }), 500
        
        @self.app.route('/api/logs')
        def get_logs():
            """Get recent application logs."""
            try:
                lines = request.args.get('lines', 50, type=int)
                logs = self.stream_companion.logger.get_recent_logs(lines)
                
                return jsonify({
                    'success': True,
                    'data': logs
                })
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/api/stats')
        def get_stats():
            """Get stream statistics."""
            try:
                # Get both file-based and database stats
                file_stats = self.stream_companion.logger.get_stream_stats()
                db_stats = self.stream_companion.database_manager.get_session_statistics()
                
                combined_stats = {
                    **file_stats,
                    'database': db_stats,
                    'data_collection': {
                        'database_enabled': True,
                        'current_session_active': self.stream_companion.database_manager.current_session is not None
                    }
                }
                
                return jsonify({
                    'success': True,
                    'data': combined_stats
                })
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/api/audio/test')
        def test_audio():
            """Test audio input."""
            try:
                result = self.stream_companion.audio_processor.test_microphone()
                return jsonify({
                    'success': True,
                    'data': {'test_passed': result}
                })
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/api/audio/devices')
        def get_audio_devices():
            """Get available audio devices."""
            try:
                devices = self.stream_companion.audio_processor.get_audio_devices()
                return jsonify({
                    'success': True,
                    'data': devices
                })
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/api/chat/send', methods=['POST'])
        def send_chat_message():
            """Send a chat message manually."""
            try:
                data = request.get_json()
                message = data.get('message', '')
                
                if not message:
                    return jsonify({
                        'success': False,
                        'error': 'Message cannot be empty'
                    }), 400
                
                success = self.stream_companion.chat_handler.send_message(message)
                
                return jsonify({
                    'success': success,
                    'message': 'Message sent successfully' if success else 'Failed to send message'
                })
                
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/api/ai/generate', methods=['POST'])
        def generate_ai_response():
            """Generate AI response manually."""
            try:
                response = self.stream_companion.ai_responder.generate_response(
                    self.stream_companion.current_context
                )
                
                return jsonify({
                    'success': True,
                    'data': {'response': response}
                })
                
            except Exception as e:
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
    
    def validate_config(self, config):
        """Validate configuration data."""
        try:
            # Basic validation - check required sections exist
            required_sections = ['audio', 'chat', 'ai', 'web', 'logging']
            for section in required_sections:
                if section not in config:
                    return False
            
            # Validate specific fields
            if not isinstance(config['audio'].get('sample_rate'), int):
                return False
            
            if not isinstance(config['web'].get('port'), int):
                return False
            
            return True
            
        except Exception as e:
            self.logger.log(f"Config validation error: {e}", "ERROR")
            return False
    
    def run(self):
        """Run the web application."""
        if self.running:
            return
        
        self.running = True
        try:
            self.logger.log(f"Starting web interface on {self.host}:{self.port}")
            self.app.run(
                host=self.host,
                port=self.port,
                debug=self.debug,
                threaded=True,
                use_reloader=False  # Disable reloader in production
            )
        except Exception as e:
            self.logger.log(f"Error running web app: {e}", "ERROR")
        finally:
            self.running = False
    
    def stop(self):
        """Stop the web application."""
        self.running = False
        self.logger.log("Web app stopped")
