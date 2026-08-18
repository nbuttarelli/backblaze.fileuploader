from flask import Flask, request, jsonify
from config import Config
from services.file_uploader import FileUploader, FileUploaderError
from services.ai_describer import AIDescriber, AIDescriberError
import logging
import os
from functools import wraps

app = Flask(__name__)
app.config.from_object(Config)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize services
try:
    # Validate required configuration
    required_env_vars = ['BACKBLAZE_APP_KEY_ID', 'BACKBLAZE_APP_KEY', 'BACKBLAZE_BUCKET_NAME']
    missing_vars = [var for var in required_env_vars if not getattr(Config, var)]
    
    # At least one AI API key is required
    if not Config.OPENAI_API_KEY and not Config.ANTHROPIC_API_KEY:
        missing_vars.append('OPENAI_API_KEY or ANTHROPIC_API_KEY')
    
    if missing_vars:
        raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")
    
    file_uploader = FileUploader(
        app_key_id=Config.BACKBLAZE_APP_KEY_ID,
        app_key=Config.BACKBLAZE_APP_KEY,
        bucket_name=Config.BACKBLAZE_BUCKET_NAME
    )
    
    ai_describer = AIDescriber(api_key=Config.OPENAI_API_KEY, anthropic_api_key=Config.ANTHROPIC_API_KEY)
    logger.info("Services initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize services: {str(e)}")
    raise


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'service': 'file-upload-service'})


@app.route('/', methods=['GET'])
def index():
    """Serve the HTML upload interface"""
    html_path = os.path.join(os.path.dirname(__file__), 'index.html')
    with open(html_path, 'r', encoding='utf-8') as f:
        return f.read()


@app.route('/upload', methods=['POST'])
def upload_file():
    """
    Upload a file to Backblaze B2 and generate AI description.
    
    Returns:
        JSON with file_name, size, status, and AI-generated description
    """
    try:
        # Validate file presence
        if 'file' not in request.files:
            logger.warning("Upload attempt with no file provided")
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            logger.warning("Upload attempt with empty filename")
            return jsonify({'error': 'No file selected'}), 400
        
        # Validate file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size == 0:
            logger.warning(f"Upload attempt with empty file: {file.filename}")
            return jsonify({'error': 'File is empty'}), 400
        
        if file_size > Config.MAX_FILE_SIZE:
            logger.warning(f"Upload attempt with oversized file: {file.filename} ({file_size} bytes)")
            return jsonify({
                'error': f'File too large. Maximum size is {Config.MAX_FILE_SIZE / 1024 / 1024}MB'
            }), 413
        
        # Validate file extension
        if not allowed_file(file.filename):
            logger.warning(f"Upload attempt with disallowed file type: {file.filename}")
            return jsonify({
                'error': f'File type not allowed. Allowed: {Config.ALLOWED_EXTENSIONS}'
            }), 400
        
        logger.info(f"Processing upload: {file.filename} ({file_size} bytes)")
        
        # Read file content once
        file_content = file.read()
        
        # Upload to Backblaze B2
        try:
            upload_result = file_uploader.upload(file, file_content)
            logger.info(f"Successfully uploaded to B2: {file.filename}")
        except FileUploaderError as e:
            logger.error(f"B2 upload failed: {str(e)}")
            return jsonify({'error': f'Upload to storage failed: {str(e)}'}), 502
        
        # Generate AI description
        try:
            description = ai_describer.generate_description(
                file_content=file_content,
                file_name=file.filename,
                file_type=file.content_type
            )
            logger.info(f"Generated AI description for: {file.filename}")
        except AIDescriberError as e:
            logger.error(f"AI description generation failed: {str(e)}")
            return jsonify({
                'error': f'Failed to generate description: {str(e)}',
                'upload_status': 'partial - file uploaded but description failed'
            }), 502
        
        # Attach metadata to B2 object
        try:
            file_uploader.attach_metadata(
                file_id=upload_result['file_id'],
                metadata={'description': description}
            )
        except Exception as e:
            logger.warning(f"Failed to attach metadata (non-critical): {str(e)}")
        
        response = {
            'file_name': upload_result['file_name'],
            'size': upload_result['size'],
            'status': 'success',
            'description': description,
            'file_id': upload_result['file_id']
        }
        
        logger.info(f"Upload complete: {file.filename}")
        return jsonify(response), 200
    
    except Exception as e:
        logger.error(f"Unexpected error during upload: {str(e)}", exc_info=True)
        return jsonify({'error': 'An unexpected error occurred. Please try again.'}), 500


@app.route('/files', methods=['GET'])
def list_files():
    """List all uploaded files with their metadata"""
    try:
        logger.info("Listing files")
        files = file_uploader.list_files()
        return jsonify({'files': files, 'count': len(files)}), 200
    except FileUploaderError as e:
        logger.error(f"Failed to list files: {str(e)}")
        return jsonify({'error': f'Failed to list files: {str(e)}'}), 502
    except Exception as e:
        logger.error(f"Unexpected error listing files: {str(e)}", exc_info=True)
        return jsonify({'error': 'An unexpected error occurred. Please try again.'}), 500


def allowed_file(filename: str) -> bool:
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(405)
def method_not_allowed(error):
    """Handle 405 errors"""
    return jsonify({'error': 'Method not allowed'}), 405


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    logger.error(f"Internal server error: {str(error)}", exc_info=True)
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    port = Config.PORT
    debug = Config.FLASK_DEBUG
    logger.info(f"Starting File Upload Service on port {port}...")
    app.run(host='0.0.0.0', port=port, debug=debug)
