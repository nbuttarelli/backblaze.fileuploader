# Deployment Guide

This guide covers deploying the File Upload Service to production environments.

## Pre-Deployment Checklist

- [ ] All environment variables are configured in `.env`
- [ ] B2 bucket exists and credentials are valid
- [ ] OpenAI API key is valid and has available credits
- [ ] All tests pass: `pytest tests/ -v`
- [ ] `.env` file is NOT committed to version control
- [ ] Requirements are up to date: `pip freeze > requirements.txt`

## Environment Variables

### Required Variables

All these variables must be set before deployment:

```env
BACKBLAZE_APP_KEY_ID=your_app_key_id
BACKBLAZE_APP_KEY=your_app_key
BACKBLAZE_BUCKET_NAME=your_bucket_name
OPENAI_API_KEY=your_openai_key
```

### Optional Variables

```env
FLASK_ENV=production        # Set to 'production' for deployment
FLASK_DEBUG=False           # Always False in production
PORT=5000                   # Port to run on
```

## Local Testing Before Deployment

```bash
# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Start development server
python app.py

# Test endpoints
curl http://localhost:5000/health
```

## Deployment Methods

### Option 1: Direct Server (Ubuntu/Debian)

```bash
# SSH into your server
ssh user@your-server.com

# Clone the repository
git clone <repository-url>
cd interview.tuesday

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env file with your credentials
nano .env

# Test the setup
pytest tests/ -v

# Install and start with Gunicorn
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app &
```

### Option 2: Docker Deployment

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV FLASK_APP=app.py
ENV FLASK_ENV=production
ENV FLASK_DEBUG=False

EXPOSE 5000

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

Build and run:

```bash
# Build the image
docker build -t file-upload-service:latest .

# Run the container
docker run -d \
  -p 5000:5000 \
  -e BACKBLAZE_APP_KEY_ID=your_key \
  -e BACKBLAZE_APP_KEY=your_key \
  -e BACKBLAZE_BUCKET_NAME=your_bucket \
  -e OPENAI_API_KEY=your_key \
  -e FLASK_ENV=production \
  file-upload-service:latest
```

### Option 3: Heroku Deployment

```bash
# Login to Heroku
heroku login

# Create a new app
heroku create your-app-name

# Set environment variables
heroku config:set BACKBLAZE_APP_KEY_ID=your_key
heroku config:set BACKBLAZE_APP_KEY=your_key
heroku config:set BACKBLAZE_BUCKET_NAME=your_bucket
heroku config:set OPENAI_API_KEY=your_key
heroku config:set FLASK_ENV=production

# Create Procfile
echo "web: gunicorn app:app" > Procfile

# Deploy
git push heroku main
```

### Option 4: AWS EC2

```bash
# Launch EC2 instance (Ubuntu 22.04)
# SSH into instance

# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install -y python3-pip python3-venv

# Clone repository
git clone <repository-url>
cd interview.tuesday

# Setup virtual environment
python3 -m venv venv
source venv/bin/activate

# Install requirements
pip install -r requirements.txt

# Setup environment
cp .env.example .env
nano .env  # Add your credentials

# Install systemd service
sudo tee /etc/systemd/system/file-upload-service.service > /dev/null <<EOF
[Unit]
Description=File Upload Service
After=network.target

[Service]
Type=notify
User=ubuntu
WorkingDirectory=/home/ubuntu/interview.tuesday
Environment="PATH=/home/ubuntu/interview.tuesday/venv/bin"
Environment="FLASK_ENV=production"
EnvironmentFile=/home/ubuntu/interview.tuesday/.env
ExecStart=/home/ubuntu/interview.tuesday/venv/bin/gunicorn -w 4 app:app

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable file-upload-service
sudo systemctl start file-upload-service

# Check status
sudo systemctl status file-upload-service
```

## Production Best Practices

### 1. Use a Production WSGI Server

Never use Flask's development server in production. Use Gunicorn, uWSGI, or similar:

```bash
pip install gunicorn
gunicorn -w 4 -b 127.0.0.1:5000 app:app
```

### 2. Use a Reverse Proxy

Setup Nginx as a reverse proxy:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 3. Enable HTTPS

```bash
# Using Let's Encrypt with Certbot
sudo apt install certbot python3-certbot-nginx
sudo certbot certonly --nginx -d your-domain.com
```

Then update Nginx:

```nginx
server {
    listen 443 ssl;
    server_name your-domain.com;
    
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:5000;
        # ... proxy headers ...
    }
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

### 4. Rate Limiting

Add rate limiting to prevent abuse:

```bash
pip install Flask-Limiter
```

Then in `app.py`:

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

@app.route('/upload', methods=['POST'])
@limiter.limit("10 per minute")
def upload_file():
    # ... upload logic ...
```

### 5. Monitoring and Logging

Setup logging aggregation:

```bash
pip install python-json-logger
```

Update logging configuration to output JSON:

```python
import json
import logging
from pythonjsonlogger import jsonlogger

logHandler = logging.StreamHandler()
formatter = jsonlogger.JsonFormatter()
logHandler.setFormatter(formatter)
logger = logging.getLogger(__name__)
logger.addHandler(logHandler)
```

### 6. Health Checks

Implement health checks for load balancers:

```bash
# Kubernetes example
livenessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 10
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 5
  periodSeconds: 5
```

### 7. Environment Variable Security

Never commit `.env` file. Use secure secret management:

- **AWS**: AWS Secrets Manager or Parameter Store
- **Kubernetes**: Secrets
- **Heroku**: Config Vars
- **Docker**: Docker Secrets or .env files mounted as volumes

### 8. Backup Strategy

Implement backups for uploaded files:

```bash
# Regular B2 bucket backups
b2 sync b2://your-bucket-name /local/backup/path
```

## Troubleshooting Production Issues

### Service Won't Start

```bash
# Check logs
journalctl -u file-upload-service -n 50
# or
tail -f /var/log/application.log
```

### 502 Bad Gateway

- Check if Gunicorn is running: `ps aux | grep gunicorn`
- Check if port is accessible: `curl http://127.0.0.1:5000/health`
- Check Nginx logs: `tail -f /var/log/nginx/error.log`

### High Memory Usage

- Reduce worker processes: `-w 2` instead of `-w 4`
- Increase Gunicorn worker timeout: `--timeout 60`

### Slow Uploads

- Increase file size limits in config.py
- Check OpenAI API rate limits
- Consider async processing with Celery

## Monitoring

### Key Metrics to Monitor

- Request latency (p50, p95, p99)
- Error rate (4xx, 5xx responses)
- File upload size and count
- OpenAI API response times
- B2 API response times
- Memory and CPU usage

### Setup Monitoring

```bash
pip install prometheus-client
```

Then add metrics endpoints:

```python
from prometheus_client import Counter, Histogram

upload_counter = Counter('uploads_total', 'Total uploads')
upload_duration = Histogram('upload_seconds', 'Upload duration')

@app.route('/upload', methods=['POST'])
def upload_file():
    with upload_duration.time():
        # ... upload logic ...
        upload_counter.inc()
```

## Rollback Procedure

If deployment fails:

```bash
# Systemd
sudo systemctl restart file-upload-service

# Docker
docker restart <container-id>

# Heroku
heroku releases
heroku rollback v<previous-version>
```

## Support

For deployment issues, check:

1. Logs from your deployment platform
2. Verify all environment variables are set
3. Test B2 credentials independently
4. Test OpenAI API key independently
5. Check network connectivity between services
