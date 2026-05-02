# Testing Guide - File Vault API

## Overview

Comprehensive testing suite with automatic database cleanup to ensure reliable, repeatable tests.

## Test Files

### 1. **reset_database.py** - Database Cleanup Utility
Resets the database to a clean state before testing.

**What it does:**
- Deletes all database records (Files, FileContent, UserStorageQuota, ApiRateLimit)
- Cleans up uploaded media files
- Reports current state before cleanup
- Safe to run multiple times

**Usage:**
```bash
python reset_database.py
```

**Output:**
```
======================================================================
Database Reset Utility
======================================================================

Current database state:
  Files: 16
  FileContent: 7
  UserStorageQuota: 5
  ApiRateLimit: 46

Deleting all records...
[OK] All database records deleted
[OK] Media files cleaned up

======================================================================
Database is now clean and ready for testing!
======================================================================
```

---

### 2. **test_api.py** - Main API Test Suite
Comprehensive test of all API features with automatic cleanup.

**Tests:**
1. ✅ Rate Limiting (2 calls/second)
2. ✅ File Upload & Deduplication
3. ✅ Storage Statistics
4. ✅ Search & Filtering (filename, type, size, date)
5. ✅ Storage Quota Enforcement
6. ✅ File Deletion & Quota Update
7. ✅ User Isolation

**Features:**
- Automatic database cleanup at start
- Sequential test execution
- Detailed pass/fail reporting
- Tests all query parameters

**Usage:**
```bash
python test_api.py
```

---

### 3. **test_concurrent_rate_limit.py** - Concurrent Rate Limiting Test
Tests rate limiting under concurrent load.

**Tests:**
- Launches 5 simultaneous requests
- Verifies only 2 pass (rate limit: 2/second)
- Confirms HTTP 429 responses

**Features:**
- Automatic database cleanup
- Threading for true concurrency
- Validates rate limit enforcement

**Usage:**
```bash
python test_concurrent_rate_limit.py
```

---

### 4. **test_race_conditions.py** - Race Condition Protection Test
Verifies thread-safety and atomic operations.

**Tests:**
- 10 threads upload identical file simultaneously
- Verifies only 1 FileContent created
- Confirms accurate reference counting
- Validates F() expression protection

**Features:**
- Automatic database cleanup
- Concurrent duplicate uploads
- Reference count verification
- Deduplication under load

**Usage:**
```bash
python test_race_conditions.py
```

---

### 5. **run_all_tests.py** - Master Test Runner
Runs all test suites in sequence with fresh database for each.

**Features:**
- Runs all tests automatically
- Fresh database for each suite
- 3-second pause between suites
- Summary report at end
- Total duration tracking

**Usage:**
```bash
python run_all_tests.py
```

**Output:**
```
================================================================================
  File Vault API - Comprehensive Test Suite
================================================================================

[... runs all tests ...]

================================================================================
  TEST SUITE SUMMARY
================================================================================

✅ PASS  Main API Test Suite
✅ PASS  Concurrent Rate Limiting Test
✅ PASS  Race Condition Protection Test

================================================================================
Total: 3/3 test suites passed
Duration: 95.1 seconds
================================================================================

🎉 All tests passed! API is production-ready!
```

---

## Quick Start

### Run All Tests (Recommended)
```bash
# Start the server first
cd backend
python manage.py runserver

# In another terminal, run all tests
python run_all_tests.py
```

### Run Individual Tests
```bash
# Clean database
python reset_database.py

# Run specific test
python test_api.py
python test_concurrent_rate_limit.py
python test_race_conditions.py
```

---

## Test Strategy

### Database Cleanup Strategy

**Problem Solved:**
- Tests were leaving data in database
- Subsequent runs had stale data
- Unpredictable test results
- Reference counts could be wrong

**Solution:**
1. Each test suite calls `reset_database.py` at start
2. All records deleted in proper order
3. Media files cleaned up
4. Fresh state for every test run

**Benefits:**
- ✅ Repeatable tests
- ✅ Predictable results
- ✅ No data pollution
- ✅ Accurate metrics

### Test Execution Order

```
1. Database Cleanup (automatic)
   ↓
2. Run Test Suite
   ↓
3. Collect Results
   ↓
4. Report Status
```

### Isolation Between Tests

Each test suite:
1. Calls cleanup at start
2. Runs tests with fresh data
3. Tests are independent
4. No interference between suites

---

## Test Coverage

### Features Tested

| Feature | Test File | Status |
|---------|-----------|--------|
| File Upload | test_api.py | ✅ Pass |
| Deduplication | test_api.py, test_race_conditions.py | ✅ Pass |
| Search (filename) | test_api.py | ✅ Pass |
| Filter (type) | test_api.py | ✅ Pass |
| Filter (size) | test_api.py | ✅ Pass |
| Filter (date) | test_api.py | ✅ Pass |
| Combined filters | test_api.py | ✅ Pass |
| Rate Limiting | test_api.py, test_concurrent_rate_limit.py | ✅ Pass |
| Storage Quota | test_api.py | ✅ Pass |
| File Deletion | test_api.py | ✅ Pass |
| User Isolation | test_api.py | ✅ Pass |
| Race Conditions | test_race_conditions.py | ✅ Pass |
| Reference Counting | test_race_conditions.py | ✅ Pass |
| Concurrent Upload | test_race_conditions.py | ✅ Pass |

### Edge Cases Tested

- ✅ Duplicate file uploads (same content, different names)
- ✅ Concurrent uploads of identical content
- ✅ Storage quota exceeded
- ✅ Rate limit exceeded
- ✅ Very small files (<1KB)
- ✅ Multiple filters simultaneously
- ✅ User trying to access another user's files
- ✅ File deletion and quota recalculation

---

## Troubleshooting

### Tests Failing?

**1. Check if server is running**
```bash
# Server should be at http://localhost:8000
curl http://localhost:8000/api/files/ -H "UserId: test"
```

**2. Clean database manually**
```bash
python reset_database.py
```

**3. Check for port conflicts**
```bash
# Make sure port 8000 is free
netstat -an | findstr :8000  # Windows
lsof -i :8000                # Linux/Mac
```

**4. Restart server**
```bash
# Stop server (Ctrl+C)
# Start fresh
cd backend
python manage.py runserver
```

### Rate Limiting Tests Failing?

**Possible causes:**
- Requests not concurrent enough (should use threading)
- Server under heavy load (slower processing)
- Database cleanup didn't run

**Solution:**
```bash
# Clean database and run specific test
python reset_database.py
python test_concurrent_rate_limit.py
```

### Race Condition Tests Failing?

**Possible causes:**
- Not enough concurrent threads
- F() expressions not working
- Transaction isolation issues

**Solution:**
Check the logs for any database errors, ensure SQLite supports the operations.

---

## Test Results Interpretation

### Success Indicators

✅ **All tests pass:**
```
================================================================================
Total: 3/3 test suites passed
================================================================================
```

✅ **Clean database:**
```
[OK] All database records deleted
[OK] Media files cleaned up
```

✅ **Rate limiting works:**
```
Status 200: 2
Status 429 (rate limited): 3
✅ Rate limiting IS working with concurrent requests!
```

✅ **Deduplication works:**
```
Unique physical files: 1
✅ All uploads reference the same physical file!
```

### Failure Indicators

❌ **Test failed:**
```
❌ FAIL: Test name
   Details about failure
```

❌ **Database cleanup failed:**
```
⚠️  Database reset had issues
```

❌ **Server not responding:**
```
ConnectionError: Failed to establish connection
```

---

## Best Practices

### Before Testing
1. ✅ Start fresh Django server
2. ✅ Clean database (automatic in tests)
3. ✅ Check server is responsive

### During Testing
1. ✅ Let tests complete (don't interrupt)
2. ✅ Watch for rate limiting delays
3. ✅ Monitor server logs for errors

### After Testing
1. ✅ Review test summary
2. ✅ Check for any warnings
3. ✅ Clean database if needed (for manual testing)

---

## Continuous Integration

### CI/CD Integration

These tests can be integrated into CI/CD pipelines:

```yaml
# Example GitHub Actions workflow
test:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v2
    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.9'
    - name: Install dependencies
      run: |
        cd backend
        pip install -r requirements.txt
    - name: Run migrations
      run: |
        cd backend
        python manage.py migrate
    - name: Start server
      run: |
        cd backend
        python manage.py runserver &
        sleep 5
    - name: Run tests
      run: python run_all_tests.py
```

---

## Test Maintenance

### Adding New Tests

1. Create new test file or add to existing
2. Include database cleanup at start:
   ```python
   import subprocess
   subprocess.run([sys.executable, 'reset_database.py'])
   ```
3. Add to `run_all_tests.py` if it's a new suite
4. Document in this guide

### Updating Tests

1. Update test logic in respective file
2. Run `python run_all_tests.py` to verify
3. Update documentation if needed

---

## Performance Benchmarks

From test runs:

| Test Suite | Duration | Tests |
|------------|----------|-------|
| Main API | ~40s | 7 tests |
| Concurrent Rate Limit | ~5s | 1 test |
| Race Conditions | ~5s | 1 test |
| **Total** | **~95s** | **9 tests** |

---

## Summary

✅ **Comprehensive test coverage** - All features tested
✅ **Automatic cleanup** - Fresh database for each run
✅ **Repeatable results** - Tests are deterministic
✅ **Production-ready** - All tests passing
✅ **Easy to run** - Single command for all tests
✅ **Well documented** - Clear instructions

**Quick Command:**
```bash
python run_all_tests.py
```

Done! 🎉

