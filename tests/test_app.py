import pytest
import os
import sys
from io import BytesIO
from unittest.mock import Mock, patch, MagicMock
from flask import Flask

# Import the app and services
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from config import Config
from services.file_uploader import FileUploader, FileUploaderError
from services.ai_describer import AIDescriber, AIDescriberError


@pytest.fixture
def client():
    """Create a test client for the Flask app"""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def sample_text_file():
    """Create a sample text file for testing"""
    return BytesIO(b"This is a sample text file for testing purposes.")


@pytest.fixture
def sample_image_file():
    """Create a sample image file stub for testing"""
    # A minimal JPEG header
    jpeg_header = bytes([
        0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46,
        0x49, 0x46, 0x00, 0x01, 0x01, 0x00, 0x00, 0x01
    ]) + b"Sample image data"
    return BytesIO(jpeg_header)


class TestFlaskApp:
    """Test Flask application endpoints"""
    
    def test_health_check(self, client):
        """Test the health check endpoint"""
        response = client.get('/health')
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'ok'
        assert data['service'] == 'file-upload-service'
    
    def test_upload_no_file(self, client):
        """Test upload endpoint with no file provided"""
        response = client.post('/upload')
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
    
    def test_upload_empty_filename(self, client):
        """Test upload endpoint with empty filename"""
        response = client.post('/upload', data={'file': (BytesIO(), '')})
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
    
    def test_upload_empty_file(self, client):
        """Test upload endpoint with empty file content"""
        response = client.post('/upload', data={'file': (BytesIO(), 'empty.txt')})
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'empty' in data['error'].lower()
    
    def test_upload_oversized_file(self, client):
        """Test upload endpoint with file exceeding size limit"""
        # Create a file larger than MAX_FILE_SIZE
        large_file = BytesIO(b'x' * (Config.MAX_FILE_SIZE + 1))
        response = client.post('/upload', data={'file': (large_file, 'large.txt')})
        assert response.status_code == 413
        data = response.get_json()
        assert 'error' in data
        assert 'too large' in data['error'].lower()
    
    def test_upload_disallowed_extension(self, client):
        """Test upload endpoint with disallowed file extension"""
        response = client.post('/upload', data={
            'file': (BytesIO(b'content'), 'test.exe')
        })
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'not allowed' in data['error'].lower()
    
    def test_404_not_found(self, client):
        """Test 404 error handling"""
        response = client.get('/nonexistent')
        assert response.status_code == 404
        data = response.get_json()
        assert 'error' in data
    
    def test_405_method_not_allowed(self, client):
        """Test 405 error handling"""
        response = client.post('/health')  # GET only endpoint
        assert response.status_code == 405
        data = response.get_json()
        assert 'error' in data
    
    @patch('services.file_uploader.FileUploader.upload')
    @patch('services.ai_describer.AIDescriber.generate_description')
    def test_upload_success_mock(self, mock_describe, mock_upload, client):
        """Test successful upload with mocked services"""
        # Mock the upload service
        mock_upload.return_value = {
            'file_id': 'test_file_id_123',
            'file_name': 'test.txt',
            'size': 100
        }
        
        # Mock the AI describer
        mock_describe.return_value = "This is a test file description."
        
        response = client.post('/upload', data={
            'file': (BytesIO(b'Test content'), 'test.txt')
        })
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert data['file_name'] == 'test.txt'
        assert data['size'] == 100
        assert 'description' in data
        assert 'file_id' in data
    
    @patch('services.file_uploader.FileUploader.list_files')
    def test_list_files_success(self, mock_list, client):
        """Test list files endpoint"""
        mock_list.return_value = [
            {'file_id': '1', 'file_name': 'file1.txt', 'size': 100},
            {'file_id': '2', 'file_name': 'file2.txt', 'size': 200}
        ]
        
        response = client.get('/files')
        assert response.status_code == 200
        data = response.get_json()
        assert 'files' in data
        assert 'count' in data
        assert data['count'] == 2


class TestFileUploader:
    """Test FileUploader service"""
    
    def test_file_uploader_missing_credentials(self):
        """Test FileUploader initialization with missing credentials"""
        with pytest.raises(FileUploaderError):
            FileUploader('', '', '')
    
    def test_file_uploader_init_error_handling(self):
        """Test FileUploader initialization error handling"""
        with patch('services.file_uploader.B2Api') as mock_b2:
            mock_b2.side_effect = Exception("B2 connection failed")
            with pytest.raises(FileUploaderError):
                FileUploader('key_id', 'key', 'bucket')
    
    @patch('services.file_uploader.B2Api')
    def test_upload_success(self, mock_b2_api):
        """Test successful file upload"""
        # Setup mocks
        mock_bucket = MagicMock()
        mock_file_info = MagicMock()
        mock_file_info.id_ = 'file_id_123'
        mock_file_info.file_name = 'test.txt'
        mock_file_info.size = 100
        mock_bucket.upload_bytes.return_value = mock_file_info
        
        mock_api_instance = MagicMock()
        mock_api_instance.get_bucket_by_name.return_value = mock_bucket
        mock_b2_api.return_value = mock_api_instance
        
        uploader = FileUploader('key_id', 'key', 'bucket')
        
        mock_file = Mock()
        mock_file.filename = 'test.txt'
        mock_file.content_type = 'text/plain'
        
        result = uploader.upload(mock_file, b'test content')
        
        assert result['file_id'] == 'file_id_123'
        assert result['file_name'] == 'test.txt'


class TestAIDescriber:
    """Test AIDescriber service"""
    
    def test_ai_describer_missing_api_key(self):
        """Test AIDescriber initialization with missing API key"""
        with pytest.raises(AIDescriberError):
            AIDescriber('')
    
    def test_generate_description_empty_content(self):
        """Test description generation with empty file content"""
        with patch('services.ai_describer.OpenAI'):
            describer = AIDescriber('test_key')
            with pytest.raises(AIDescriberError):
                describer.generate_description(b'', 'test.txt', 'text/plain')
    
    @patch('services.ai_describer.OpenAI')
    def test_generate_description_text_file(self, mock_openai):
        """Test description generation for text file"""
        # Setup mock
        mock_client = MagicMock()
        mock_openai.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="Sample text summary")]
        mock_client.messages.create.return_value = mock_response
        
        describer = AIDescriber('test_key')
        result = describer.generate_description(b'Sample text content', 'test.txt', 'text/plain')
        
        assert result == "Sample text summary"
        mock_client.messages.create.assert_called_once()
    
    @patch('services.ai_describer.OpenAI')
    def test_generate_description_image_file(self, mock_openai):
        """Test description generation for image file"""
        # Setup mock
        mock_client = MagicMock()
        mock_openai.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="A beautiful landscape photo")]
        mock_client.messages.create.return_value = mock_response
        
        describer = AIDescriber('test_key')
        result = describer.generate_description(b'fake_image_data', 'photo.jpg', 'image/jpeg')
        
        assert result == "A beautiful landscape photo"
        mock_client.messages.create.assert_called_once()


class TestConfig:
    """Test configuration loading"""
    
    def test_config_attributes_exist(self):
        """Test that all required config attributes exist"""
        required_attrs = [
            'BACKBLAZE_APP_KEY_ID',
            'BACKBLAZE_APP_KEY',
            'BACKBLAZE_BUCKET_NAME',
            'OPENAI_API_KEY',
            'MAX_FILE_SIZE',
            'ALLOWED_EXTENSIONS'
        ]
        
        for attr in required_attrs:
            assert hasattr(Config, attr)
    
    def test_max_file_size_is_positive(self):
        """Test that MAX_FILE_SIZE is a positive number"""
        assert Config.MAX_FILE_SIZE > 0
    
    def test_allowed_extensions_is_set(self):
        """Test that ALLOWED_EXTENSIONS is not empty"""
        assert len(Config.ALLOWED_EXTENSIONS) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
