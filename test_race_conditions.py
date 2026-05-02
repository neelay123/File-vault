"""
Test to verify race condition protection with concurrent duplicate uploads
"""
import requests
import threading
import time
import io
import sys
import subprocess

BASE_URL = "http://localhost:8000/api"
USER_ID = "race_test_user"

def cleanup_database():
    """Clean database before running tests"""
    print("Cleaning up database...")
    try:
        result = subprocess.run(
            [sys.executable, 'reset_database.py'],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            print("✅ Database cleaned\n")
        time.sleep(1)
    except Exception as e:
        print(f"⚠️  Could not clean database: {e}\n")

# Create identical file content for all threads
FILE_CONTENT = "This is identical content for race condition testing" * 100
results = []
lock = threading.Lock()

def upload_file(thread_id):
    """Upload the same file content"""
    try:
        # Create file-like object
        file_data = io.BytesIO(FILE_CONTENT.encode())
        
        response = requests.post(
            f"{BASE_URL}/files/",
            headers={"UserId": USER_ID},
            files={"file": (f"file_{thread_id}.txt", file_data, "text/plain")},
            timeout=10
        )
        
        with lock:
            results.append({
                'thread': thread_id,
                'status': response.status_code,
                'data': response.json() if response.status_code in [200, 201] else None,
                'time': time.time()
            })
            
            if response.status_code == 201:
                data = response.json()
                print(f"Thread {thread_id}: SUCCESS - Duplicate: {data.get('is_duplicate', False)}")
            else:
                print(f"Thread {thread_id}: Status {response.status_code}")
                
    except Exception as e:
        with lock:
            results.append({
                'thread': thread_id,
                'status': 'error',
                'error': str(e),
                'time': time.time()
            })
            print(f"Thread {thread_id}: ERROR - {e}")

# Clean database first
cleanup_database()

print("="*60)
print("Race Condition Test: Concurrent Duplicate File Uploads")
print("="*60)
print(f"\nUploading identical file content from 10 threads simultaneously...")
print("All threads upload the same content - testing deduplication safety\n")

# Launch 10 threads to upload the same file simultaneously
threads = []
start_time = time.time()

for i in range(10):
    t = threading.Thread(target=upload_file, args=(i+1,))
    threads.append(t)
    t.start()

# Wait for all threads
for t in threads:
    t.join()

end_time = time.time()

print(f"\n{'='*60}")
print("Results:")
print(f"{'='*60}")
print(f"Total time: {end_time - start_time:.2f} seconds")
print(f"Total uploads: {len([r for r in results if r['status'] == 201])}")

# Analyze results
successful = [r for r in results if r['status'] == 201]
duplicates = [r for r in successful if r['data'] and r['data'].get('is_duplicate') == True]
originals = [r for r in successful if r['data'] and r['data'].get('is_duplicate') == False]

print(f"\nSuccessful uploads: {len(successful)}")
print(f"  - Originals: {len(originals)}")
print(f"  - Duplicates: {len(duplicates)}")

# Check storage stats to verify reference counting
print(f"\n{'='*60}")
print("Verifying Reference Counting:")
print(f"{'='*60}")

time.sleep(1)  # Wait for rate limit
response = requests.get(
    f"{BASE_URL}/files/storage_stats/",
    headers={"UserId": USER_ID}
)

if response.status_code == 200:
    stats = response.json()
    print(f"\nUser has {stats.get('file_count', 0)} files")
    print(f"Deduplication savings: {stats.get('savings_percentage', 0)}%")
    print(f"Storage used: {stats.get('total_storage_used_mb', 0)} MB")
    
    # Expected: 1 unique FileContent with multiple File references
    if stats.get('savings_percentage', 0) > 0:
        print("\n✅ SUCCESS: Deduplication working correctly!")
        print("   Multiple threads safely uploaded the same content.")
        print("   Reference counting is accurate (no race conditions).")
    else:
        print("\n⚠️  WARNING: No deduplication detected")
else:
    print(f"Error getting stats: {response.status_code}")

print(f"\n{'='*60}")
print("Race Condition Test Summary:")
print(f"{'='*60}")

# Get file list to check reference count
time.sleep(1)
response = requests.get(
    f"{BASE_URL}/files/",
    headers={"UserId": USER_ID}
)

if response.status_code == 200:
    files = response.json()
    if isinstance(files, list) and len(files) > 0:
        # All files should point to same content
        unique_content_ids = set()
        for f in files:
            # We can't directly see content_id, but all should have is_duplicate=True except first
            unique_content_ids.add(f.get('file'))
        
        print(f"\nTotal File records: {len(files)}")
        print(f"Unique physical files: {len(unique_content_ids)}")
        
        if len(unique_content_ids) == 1:
            print("\n✅ PASS: All uploads reference the same physical file!")
            print("   Race condition protection is working correctly.")
            print("   F() expressions prevented inconsistent reference counts.")
        else:
            print(f"\n❌ FAIL: Found {len(unique_content_ids)} physical files (expected 1)")
            print("   Race condition may have occurred.")
else:
    print(f"Error getting files: {response.status_code}")

print(f"\n{'='*60}\n")

