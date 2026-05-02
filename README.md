# Abnormal File Vault

A Django-based file management application designed for efficient file handling and storage.

## 🚀 Technology Stack

### Backend
- Django 4.x (Python web framework)
- Django REST Framework (API development)
- SQLite (Development database)
- Gunicorn (WSGI HTTP Server)
- WhiteNoise (Static file serving)

### Infrastructure
- Docker and Docker Compose
- Local file storage with volume mounting

## 📋 Prerequisites

Before you begin, ensure you have installed:
- Docker (20.10.x or higher) and Docker Compose (2.x or higher)
- Python (3.9 or higher) - for local development

## 🛠️ Installation & Setup

### Using Docker (Recommended)

```bash
docker-compose up --build
```

### Local Development Setup

#### Backend Setup
1. **Create and activate virtual environment**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Create necessary directories**
   ```bash
   mkdir -p media staticfiles data
   ```

4. **Run migrations**
   ```bash
   python manage.py migrate
   ```

5. **Start the development server**
   ```bash
   python manage.py runserver
   ```

## 🌐 Accessing the Application

- Backend API: http://localhost:8000/api

## 📝 API Documentation

### File Management Endpoints

#### List Files
- **GET** `/api/files/`
- Returns a list of all uploaded files
- Response includes file metadata (name, size, type, upload date)

#### Upload File
- **POST** `/api/files/`
- Upload a new file
- Request: Multipart form data with 'file' field
- Returns: File metadata including ID and upload status

#### Get File Details
- **GET** `/api/files/<file_id>/`
- Retrieve details of a specific file
- Returns: Complete file metadata

#### Delete File
- **DELETE** `/api/files/<file_id>/`
- Remove a file from the system
- Returns: 204 No Content on success

#### Download File
- Access file directly through the file URL provided in metadata

## 🗄️ Project Structure

```
file-hub/
├── backend/                # Django backend
│   ├── files/             # Main application
│   │   ├── models.py      # Data models
│   │   ├── views.py       # API views
│   │   ├── urls.py        # URL routing
│   │   └── serializers.py # Data serialization
│   ├── core/              # Project settings
│   └── requirements.txt   # Python dependencies
└── docker-compose.yml    # Docker composition
```

## 🔧 Development Features

- Hot reloading for backend development
- Django Debug Toolbar for debugging
- SQLite for easy development

## 🐛 Troubleshooting

1. **Port Conflicts**
   ```bash
   # If port 8000 is in use, modify docker-compose.yml or use:
   python manage.py runserver 8001
   ```

2. **File Upload Issues**
   - Maximum file size: 10MB
   - Ensure proper permissions on media directory
   - Check network tab for detailed error messages

3. **Database Issues**
   ```bash
   # Reset database
   rm backend/data/db.sqlite3
   python manage.py migrate
   ```

# Project Submission Instructions

## Preparing Your Submission

1. Before creating your submission zip file, ensure:
   - All features are implemented and working as expected
   - All tests are passing
   - The application runs successfully locally
   - Remove any unnecessary files or dependencies
   - Clean up any debug/console logs

2. Create the submission zip file:
   ```bash
   # Activate your backend virtual environment first
   cd backend
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   
   # Run the submission script from the project root
   cd ..
   python create_submission_zip.py
   ```

   The script will:
   - Create a zip file named `username_YYYYMMDD.zip` (e.g., `johndoe_20240224.zip`)
   - Respect .gitignore rules to exclude unnecessary files
   - Preserve file timestamps
   - Show you a list of included files and total size
   - Warn you if the zip is unusually large

3. Verify your submission zip file:
   - Extract the zip file to a new directory
   - Ensure all necessary files are included
   - Verify that no unnecessary files (like __pycache__, etc.) are included
   - Test the application from the extracted files to ensure everything works

## Video Documentation Requirement

**Video Guidance** - Record a screen share demonstrating:
- How you leveraged Gen AI to help build the features
- Your prompting techniques and strategies
- Any challenges you faced and how you overcame them
- Your thought process in using AI effectively

**IMPORTANT**: Please do not provide a demo of the application functionality. Focus only on your Gen AI usage and approach.

## Submission Process

1. Submit your project through this Google Form:
   [Project Submission Form](https://forms.gle/nr6DZAX3nv6r7bru9)

2. The form will require:
   - Your project zip file (named `username_YYYYMMDD.zip`)
   - Your video documentation
   - Any additional notes or comments about your implementation

Make sure to test the zip file and video before submitting to ensure they are complete and working as expected.

---

## Setting Up After Receiving the Submission

If you've received or downloaded the submission zip file, follow these steps to set up and run the project:

### 1. Extract the Zip File

```bash
# Extract the submission zip
unzip username_YYYYMMDD.zip
cd dplat-file-vault-coding-challenge
```

### 2. Set Up Python Virtual Environment

```bash
# Create virtual environment (from project root)
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate
```

### 3. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 4. Create Required Directories

```bash
# Still in backend directory
# On Windows:
New-Item -ItemType Directory -Force -Path media,staticfiles,data

# On macOS/Linux:
mkdir -p media staticfiles data
```

### 5. Create Environment File (Optional)

Create a `.env` file in the backend directory if you want to customize settings:

```bash

DEBUG=True
SECRET_KEY=your-secret-key
ALLOWED_HOSTS=localhost,127.0.0.1

```


### 6. Run Database Migrations

```bash
# Still in backend directory
python manage.py migrate
```

### 7. Start the Server

```bash
# From backend directory
python manage.py runserver
```

The server will start at `http://localhost:8000`

### 8. Run Tests (Optional)

```bash
# From project root (go back one directory)
cd ..

# Run all tests
python run_all_tests.py

# Or run individual test files
python test_api.py
python test_concurrent_rate_limit.py
python test_race_conditions.py
```

### 9. Verify Installation

Test the API with a simple request:

```bash
# In a new terminal
curl http://localhost:8000/api/files/ -H "UserId: test"
```

You should receive an empty array `[]` response.

### Troubleshooting Setup Issues

**Issue: "ModuleNotFoundError" for Django or other packages**
```bash
# Solution: Reinstall all dependencies
pip install --ignore-installed -r requirements.txt
```

**Issue: "No module named 'asgiref.sync'" or similar**
```bash
# Solution: Reinstall the specific package
pip install --ignore-installed asgiref certifi charset-normalizer
```

**Issue: Database errors**
```bash
# Solution: Reset and remigrate the database
rm data/db.sqlite3  # or delete the file manually
python manage.py migrate
```

**Issue: Port 8000 already in use**
```bash
# Solution: Use a different port
python manage.py runserver 8001
```

### Quick Start Commands Summary

```bash
# Complete setup from scratch (Windows)
unzip username_YYYYMMDD.zip
cd dplat-file-vault-coding-challenge
python -m venv venv
venv\Scripts\activate
cd backend
pip install -r requirements.txt
mkdir media, staticfiles, data
python manage.py migrate
python manage.py runserver

# In another terminal - run tests
cd dplat-file-vault-coding-challenge
venv\Scripts\activate
python run_all_tests.py
```

```bash
# Complete setup from scratch (macOS/Linux)
unzip username_YYYYMMDD.zip
cd dplat-file-vault-coding-challenge
python -m venv venv
source venv/bin/activate
cd backend
pip install -r requirements.txt
mkdir -p media staticfiles data
python manage.py migrate
python manage.py runserver

# In another terminal - run tests
cd dplat-file-vault-coding-challenge
source venv/bin/activate
python run_all_tests.py
```

### What's Included in the Submission

- ✅ Complete Django backend with REST API
- ✅ Database schema and migrations
- ✅ Test suite (3 comprehensive test files)
- ✅ Documentation (API.md, IMPLEMENTATION.md, TESTING.md, TECHNICAL_NOTES.md)
- ✅ Utility scripts (reset_database.py, run_all_tests.py)
- ✅ Configuration files (.gitignore, requirements.txt)

### Expected Test Results

When you run `python run_all_tests.py`, you should see:

```
✅ PASS  Main API Test Suite
✅ PASS  Concurrent Rate Limiting Test
✅ PASS  Race Condition Protection Test

Total: 3/3 test suites passed
🎉 All tests passed! API is production-ready!
```

