# File Upload Service with AI Descriptions

A Python Flask service that uploads files to Backblaze B2 and automatically generates AI-powered descriptions/captions for the uploaded files.

## Features

- **File Upload to Backblaze B2** - Securely upload files to your B2 bucket
- **AI-Powered Descriptions** - Automatically generate captions for images and summaries for text files using OpenAI/Claude
- **Metadata Attachment** - Store AI descriptions as metadata with uploaded files
- **Comprehensive Error Handling** - Detailed error messages for debugging and monitoring
- **Request Validation** - File size limits, extension whitelist, and content validation
- **Production-Ready Logging** - Structured logging for monitoring and debugging

## Requirements

- Python 3.8+
- Backblaze B2 account with API credentials
- OpenAI API key (or compatible AI service)

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd interview.tuesday
```

### 2. Create Virtual Environment (Recommended)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example environment file and add your credentials:

```bash
cp .env.example .env
```

Edit `.env` and add your actual credentials:

```env
# Backblaze B2 Configuration
BACKBLAZE_APP_KEY_ID=your_actual_key_id
BACKBLAZE_APP_KEY=your_actual_app_key
BACKBLAZE_BUCKET_NAME=your_bucket_name

# AI Service Configuration
OPENAI_API_KEY=your_openai_api_key

# Flask Configuration
FLASK_ENV=development
FLASK_DEBUG=True
PORT=5000
```

**⚠️ Important**: Never commit `.env` to version control. The `.gitignore` file already excludes it.

## Running the Service

### Development Server

```bash
python app.py
```

The service will start on `http://localhost:5000`

### Production Deployment

For production, use a proper WSGI server:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## API Endpoints

### Health Check

```bash
GET /health
```

Returns service status.

**Response:**
```json
{
  "status": "ok",
  "service": "file-upload-service"
}
```

### Upload File

```bash
POST /upload
Content-Type: multipart/form-data

file: <binary file data>
```

Uploads a file to B2 and generates an AI description.

**Success Response (200):**
```json
{
  "file_name": "document.txt",
  "size": 1024,
  "status": "success",
  "description": "A detailed document about [topic]...",
  "file_id": "4a48fe8875c6214145260818"
}
```

**Error Responses:**
- `400` - Missing file, empty file, disallowed extension, or file too large
- `502` - B2 authentication failed or AI service unavailable
- `500` - Unexpected server error

### List Files

```bash
GET /files
```

Returns all files uploaded to the B2 bucket with their metadata.

**Response:**
```json
{
  "files": [
    {
      "file_id": "4a48fe8875c6214145260818",
      "file_name": "document.txt",
      "size": 1024,
      "upload_timestamp": 1693526400000
    }
  ],
  "count": 1
}
```

## Usage Examples

### Using curl

```bash
# Upload a text file
curl -X POST http://localhost:5000/upload \
  -F "file=@document.txt"

# Upload an image
curl -X POST http://localhost:5000/upload \
  -F "file=@photo.jpg"

# List all files
curl -X GET http://localhost:5000/files

# Health check
curl -X GET http://localhost:5000/health
```

### Using Python

```python
import requests

# Upload a file
with open('document.txt', 'rb') as f:
    files = {'file': f}
    response = requests.post('http://localhost:5000/upload', files=files)
    print(response.json())

# List files
response = requests.get('http://localhost:5000/files')
print(response.json())
```

### Using JavaScript/fetch

```javascript
// Upload a file
const formData = new FormData();
const fileInput = document.getElementById('file-input');
formData.append('file', fileInput.files[0]);

const response = await fetch('http://localhost:5000/upload', {
  method: 'POST',
  body: formData
});

const data = await response.json();
console.log(data);
```

## Configuration

### File Constraints

Edit `config.py` to modify upload restrictions:

```python
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx'}
```

### AI Model Selection

The service currently uses Claude 3.5 Sonnet. To change the model, edit `services/ai_describer.py`:

```python
response = self.client.messages.create(
    model='claude-3-5-sonnet-20241022',  # Change this
    max_tokens=256,
    messages=[...]
)
```

## Error Handling

The service provides detailed error messages for all failure scenarios:

### Missing Credentials

```
{
  "error": "Missing required environment variables: OPENAI_API_KEY"
}
```

**Solution**: Ensure all required environment variables are set in `.env`

### B2 Authentication Failure

```
{
  "error": "B2 authentication failed: Invalid application key"
}
```

**Solution**: Verify your B2 credentials are correct and the app key is still valid

### File Too Large

```
{
  "error": "File too large. Maximum size is 50.0MB"
}
```

**Solution**: Upload a smaller file or modify `MAX_FILE_SIZE` in `config.py`

### AI Service Unavailable

```
{
  "error": "Failed to connect to AI service",
  "upload_status": "partial - file uploaded but description failed"
}
```

**Solution**: Check your OpenAI API key and rate limits

### Rate Limiting

```
{
  "error": "Service is temporarily unavailable due to rate limiting"
}
```

**Solution**: Wait a moment and retry, or upgrade your OpenAI plan

## Testing

### Run Unit Tests

```bash
pytest tests/ -v
```

### Run Specific Test Class

```bash
pytest tests/test_app.py::TestFlaskApp -v
```

### Test with Coverage

```bash
pytest tests/ --cov=. --cov-report=html
```

### Manual Testing

See [MANUAL_TESTING.ps1](./MANUAL_TESTING.ps1) for Windows PowerShell examples.

For bash/Linux, see [manual_test.sh](./manual_test.sh).

## Logging

The service logs all operations and errors to stdout/stderr. Logs include:

- Service startup and initialization
- File upload attempts and results
- AI description generation
- All errors and exceptions with stack traces

Example log output:

```
2024-08-18 10:30:45,123 - root - INFO - Starting File Upload Service on port 5000...
2024-08-18 10:30:46,456 - root - INFO - Successfully authenticated with Backblaze B2
2024-08-18 10:30:47,789 - root - INFO - Connected to bucket: my-bucket
2024-08-18 10:31:00,123 - root - INFO - Processing upload: document.txt (1024 bytes)
2024-08-18 10:31:01,456 - root - INFO - Successfully uploaded to B2: document.txt (ID: 4a48fe)
2024-08-18 10:31:02,789 - root - INFO - Sending text file 'document.txt' to OpenAI for summary
2024-08-18 10:31:05,123 - root - INFO - Successfully generated text summary for 'document.txt'
```

## Project Structure

```
interview.tuesday/
├── app.py                      # Main Flask application
├── config.py                   # Configuration management
├── requirements.txt            # Python dependencies
├── .env.example               # Environment variables template
├── .gitignore                 # Git ignore patterns
├── services/
│   ├── __init__.py
│   ├── file_uploader.py       # Backblaze B2 integration
│   └── ai_describer.py        # AI description generation
├── tests/
│   ├── __init__.py
│   └── test_app.py            # Comprehensive test suite
├── README.md                  # This file
├── MANUAL_TESTING.ps1         # Windows manual testing guide
└── manual_test.sh             # Linux/bash manual testing guide
```

## Troubleshooting

### "ModuleNotFoundError: No module named 'b2sdk'"

```bash
pip install -r requirements.txt
```

### "Failed to initialize B2 connection"

1. Check your `BACKBLAZE_APP_KEY_ID` and `BACKBLAZE_APP_KEY` are correct
2. Verify the app key is still active in your B2 console
3. Ensure the bucket name is correct

### "Failed to connect to AI service"

1. Check your `OPENAI_API_KEY` is valid
2. Verify you have credits available on your OpenAI account
3. Check your network connection

### "Service is temporarily unavailable due to rate limiting"

- The OpenAI API has rate-limited your requests
- Wait a few moments before retrying
- Consider upgrading your OpenAI API plan for higher limits

### Port Already in Use

Change the port in `.env`:

```env
PORT=5001
```

Then start the service:

```bash
python app.py
```

## Development

### Adding New Features

1. Create a new branch: `git checkout -b feature/new-feature`
2. Implement your feature with tests
3. Run the test suite: `pytest tests/ -v`
4. Commit your changes: `git commit -am "Add new feature"`
5. Push to your branch: `git push origin feature/new-feature`
6. Submit a pull request

### Code Style

This project follows PEP 8. To check your code:

```bash
pip install flake8
flake8 .
```

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]

## Support

For issues, questions, or suggestions, please open an issue on GitHub.

## Roadmap

- [ ] HTML upload interface
- [ ] Batch upload support
- [ ] File versioning
- [ ] S3 backend support
- [ ] Webhook notifications
- [ ] Custom AI model selection
- [ ] Rate limiting per API key
