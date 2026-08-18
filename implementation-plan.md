# Engineering Roadmap & AI Implementation Guidelines
**Project:** Public Sample Repo - Backblaze B2 AI File Describer  
**Target Audience:** External Developers (Public Backblaze Repository)  
**Standard:** Enterprise-Grade Production Ready  
**Status:** In Development with Implementation Review

---

## Implementation Status Overview

| Component | Status | Notes |
|-----------|--------|-------|
| Flask API Framework | ✅ DONE | Working with all endpoints |
| B2 Integration | ✅ DONE | Functional uploads & listing |
| AI Descriptions | ✅ DONE | Claude 3.5 + OpenAI SDK support |
| Error Handling | ✅ DONE | Comprehensive with custom exceptions |
| Environment Config | 🔄 UPGRADE | Use Pydantic Settings (recommended) |
| File Validation | ✅ PARTIAL | Size & extension checking, needs magic-byte validation |
| Retry Logic | 🔄 UPGRADE | Add exponential backoff with tenacity |
| Streaming/Memory | ⚠️ REVIEW | Currently reads full file, consider streaming for large files |
| Docker Support | ❌ TODO | Add Dockerfile + docker-compose |
| Async Tasks | 🔄 OPTIONAL | Currently synchronous, can add background tasks |
| HTML UI | ✅ DONE | Modern drag-drop interface ready |
| Tests | ✅ DONE | 20+ tests with mocked services |
| Documentation | ✅ DONE | README, QUICKSTART, DEPLOYMENT guides |

---

## 1. Environment & Architecture Blueprint

### Current Implementation
* ✅ Basic environment variable loading via `python-dotenv`
* ✅ Startup validation with missing variable checks
* ⚠️ Using casual `os.getenv()` - works but not strict

### Recommended Upgrade: Strict Environment Validation (Pydantic Settings)
**Priority: HIGH** - Essential for public sample repo to demonstrate best practices

```bash
pip install pydantic-settings
```

Upgrade `config.py` to use Pydantic BaseSettings:
* Automatic type validation (strings → int for PORT)
* Runtime validation on startup (raises error if required vars missing)
* Clear documentation of required vs optional variables
* Better IDE support and type hints

**Required variables to validate:**
* `BACKBLAZE_APP_KEY_ID` & `BACKBLAZE_APP_KEY` (required)
* `BACKBLAZE_BUCKET_NAME` (required)
* `OPENAI_API_KEY` OR `ANTHROPIC_API_KEY` (at least one required)
* `MAX_FILE_SIZE` (with default)
* `FLASK_ENV` & `FLASK_DEBUG` (with defaults)

**Why this matters:** External developers see validation patterns; they understand what's truly required vs optional.

### Memory-Efficient I/O (Streaming)
**Current Status:** ✅ Partial - File size validated but not streamed
**Priority: MEDIUM** - Can be optimized later

**Current Code:**
```python
file_content = file.read()  # Entire file loaded into memory
```

**For sample repo at MVP:** This is acceptable for learning
**For production with large files:** Implement chunked upload
* Use `file.stream` chunks via werkzeug
* Stream directly to B2 without loading full file into RAM
* Keeps memory flat under high traffic

---

## 2. API Design & Developer Experience (DX)

### Framework Selection
* Implement the service using **FastAPI** to benefit from native asynchronous hooks and automated OpenAPI documentation (`/docs`).

### Asynchronous Execution (Decoupled Background Tasks)
* **Anti-Pattern to Avoid:** Do not block the primary HTTP response waiting for the AI model to respond.
* **Target Flow:**
  1. Receive the file stream.
  2. Upload the file directly to Backblaze B2.
  3. Immediately trigger a non-blocking `BackgroundTasks` (FastAPI native) to handle the AI processing.
  4. Return a `202 Accepted` or `200 OK` status with `status: "processing"`.
  5. The background worker calls the AI API and asynchronously updates the B2 object metadata once complete.

---

## 3. Resilience, Fault Tolerance & Security

### Advanced Error Paths & Partial Failures
* The failure of an external AI API must **never** cause the core upload transaction to crash.
* If the AI service times out, rate limits, or errors out:
  * Catch the exception gracefully.
  * Update the B2 object metadata to `ai_status: "failed"` and `description: "Generation failed"`.
  * Log the accurate stack trace internally via standard `logging`, but return a clean JSON contract to the client.

### Resilient API Clients via Exponential Backoff
* Wrap all calls to external LLM clients (OpenAI and Anthropic) using a retry utility like `tenacity`.
* Configure it to handle transient network errors and rate limits (`429`) with **Exponential Backoff and Jitter** (e.g., retry 3 times with progressive delays).

### Secure Payload Verification
* Implement a maximum file size constraint (e.g., 50MB) to prevent Denial of Service (DoS) exploits through massive file uploads.
* Perform runtime magic-byte inspection (using a library like `python-magic`) to determine the *true* MIME type of images, ignoring potentially manipulated client-side content headers.

---

## 4. Containerization & Deployment Portability

### Docker Ecosystem
* Provide a multi-stage `Dockerfile` leveraging a secure, slim base image (e.g., `python:3.11-slim`).
* Include a `docker-compose.yml` that maps volume configurations and hooks into `.env.example` so an external developer can run the application with a single command: `docker compose up --build`.
