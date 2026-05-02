"""
Master test runner - Runs all tests with fresh database for each suite
"""
import subprocess
import sys
import time

def run_test(test_file, description):
    """Run a test file and report results"""
    print("\n" + "="*80)
    print(f"  {description}")
    print("="*80 + "\n")
    
    try:
        result = subprocess.run(
            [sys.executable, test_file],
            timeout=120  # 2 minute timeout per test
        )
        
        if result.returncode == 0:
            print(f"\n✅ {description} completed successfully")
            return True
        else:
            print(f"\n⚠️  {description} completed with errors (exit code: {result.returncode})")
            return False
    except subprocess.TimeoutExpired:
        print(f"\n❌ {description} timed out")
        return False
    except Exception as e:
        print(f"\n❌ {description} failed: {e}")
        return False

def main():
    print("="*80)
    print("  File Vault API - Comprehensive Test Suite")
    print("="*80)
    print("\nThis will run all tests with a fresh database for each suite")
    print("Press Ctrl+C to cancel\n")
    
    time.sleep(2)
    
    tests = [
        ("test_api.py", "Main API Test Suite"),
        ("test_concurrent_rate_limit.py", "Concurrent Rate Limiting Test"),
        ("test_race_conditions.py", "Race Condition Protection Test"),
        ("test_word_search.py", "Word Search/Indexing Feature Test"),
    ]
    
    results = []
    start_time = time.time()
    
    for test_file, description in tests:
        success = run_test(test_file, description)
        results.append((description, success))
        
        # Brief pause between tests
        if test_file != tests[-1][0]:
            print("\nWaiting 3 seconds before next test suite...")
            time.sleep(3)
    
    end_time = time.time()
    duration = end_time - start_time
    
    # Print summary
    print("\n" + "="*80)
    print("  TEST SUITE SUMMARY")
    print("="*80 + "\n")
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for description, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}  {description}")
    
    print(f"\n{'='*80}")
    print(f"Total: {passed}/{total} test suites passed")
    print(f"Duration: {duration:.1f} seconds")
    print(f"{'='*80}\n")
    
    if passed == total:
        print("🎉 All tests passed! API is production-ready!")
        return 0
    else:
        print("⚠️  Some tests failed. Review output above for details.")
        return 1

if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests cancelled by user")
        sys.exit(1)

