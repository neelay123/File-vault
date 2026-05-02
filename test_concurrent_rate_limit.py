"""
Test rate limiting with truly concurrent requests
"""
import requests
import threading
import time
import sys
import subprocess

BASE_URL = "http://localhost:8000/api"
USER_ID = "concurrent_test"

def cleanup_database():
    """Clean database before running tests"""
    print("\nCleaning up database...")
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

results = []
lock = threading.Lock()

def make_request(i):
    try:
        response = requests.get(
            f"{BASE_URL}/files/",
            headers={"UserId": USER_ID},
            timeout=5
        )
        with lock:
            results.append({
                'id': i,
                'status': response.status_code,
                'time': time.time()
            })
            print(f"Request {i}: Status {response.status_code}")
            if response.status_code == 429:
                print(f"   RATE LIMITED!")
    except Exception as e:
        with lock:
            results.append({
                'id': i,
                'status': 'error',
                'error': str(e),
                'time': time.time()
            })
            print(f"Request {i}: ERROR - {e}")

# Clean database first
cleanup_database()

print("Testing rate limiting with 5 concurrent requests")
print("Limit: 2 calls per 1 second")
print("Launching threads...")
print()

# Launch 5 threads simultaneously
threads = []
start_time = time.time()

for i in range(5):
    t = threading.Thread(target=make_request, args=(i+1,))
    threads.append(t)
    t.start()

# Wait for all threads
for t in threads:
    t.join()

end_time = time.time()

print(f"\nAll requests completed in {end_time - start_time:.2f} seconds")
print(f"\nResults summary:")
print(f"  Total requests: {len(results)}")
print(f"  Status 200: {sum(1 for r in results if r['status'] == 200)}")
print(f"  Status 429 (rate limited): {sum(1 for r in results if r['status'] == 429)}")

if sum(1 for r in results if r['status'] == 429) > 0:
    print("\n✅ Rate limiting IS working with concurrent requests!")
else:
    print("\n⚠️  Rate limiting may need adjustment for concurrent requests")

