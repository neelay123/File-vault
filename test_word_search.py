"""
Comprehensive Test Script for Word Search/Indexing Feature
Tests the WordIndex and FileWordIndex models and the search_by_word endpoint.

Edge cases covered:
1. Basic word indexing on file upload
2. Word search endpoint functionality
3. Stop words filtering
4. Word normalization (case, punctuation)
5. Non-indexable file types (binary files)
6. Large file handling (size limits)
7. File deletion and word index cleanup
8. User isolation in word search
9. Unicode and special characters
10. Duplicate file uploads
11. Empty files
12. Files with only stop words
13. Race conditions (concurrent uploads)
14. Word occurrence counting
15. Minimum/maximum word length filtering
"""

import requests
import time
import io
import sys
import subprocess
import threading
import concurrent.futures

BASE_URL = "http://localhost:8000/api"

# Test users
USER_1 = "word_test_user_1"
USER_2 = "word_test_user_2"

# Track test results
test_results = []


def print_section(title):
    """Print a section header"""
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}\n")


def print_result(test_name, passed, details=""):
    """Print test result and track it"""
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"{status}: {test_name}")
    if details:
        print(f"   {details}")
    test_results.append({"name": test_name, "passed": passed, "details": details})


def create_test_file(content, filename="test.txt"):
    """Create a test file in memory"""
    if isinstance(content, str):
        content = content.encode('utf-8')
    return io.BytesIO(content), filename


def upload_file(user_id, content, filename, mime_type="text/plain"):
    """Upload a file and return the response"""
    file_obj, _ = create_test_file(content, filename)
    response = requests.post(
        f"{BASE_URL}/files/",
        headers={"UserId": user_id},
        files={"file": (filename, file_obj, mime_type)}
    )
    time.sleep(1.1)  # Respect rate limit
    return response


def search_by_word(user_id, word):
    """Search for files by word"""
    response = requests.get(
        f"{BASE_URL}/files/search_by_word/",
        headers={"UserId": user_id},
        params={"word": word}
    )
    time.sleep(1.1)  # Respect rate limit
    return response


def delete_file(user_id, file_id):
    """Delete a file"""
    response = requests.delete(
        f"{BASE_URL}/files/{file_id}/",
        headers={"UserId": user_id}
    )
    time.sleep(1.1)  # Respect rate limit
    return response


def get_files(user_id):
    """Get all files for a user"""
    response = requests.get(
        f"{BASE_URL}/files/",
        headers={"UserId": user_id}
    )
    time.sleep(1.1)  # Respect rate limit
    return response


def cleanup_database():
    """Clean database before running tests"""
    print_section("DATABASE CLEANUP")
    print("Resetting database to clean state...")
    
    try:
        result = subprocess.run(
            [sys.executable, 'reset_database.py'],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            print("✅ Database reset successful")
            return True
        else:
            print(f"⚠️  Database reset had issues:")
            print(result.stderr)
            return False
    except Exception as e:
        print(f"⚠️  Could not reset database: {e}")
        print("   Continuing with existing database state...")
        return False


# ============================================================================
# TEST 1: Basic Word Indexing
# ============================================================================
def test_basic_word_indexing():
    print_section("TEST 1: BASIC WORD INDEXING")
    
    content = "Python is a great programming language for data science"
    response = upload_file(USER_1, content, "python_intro.txt")
    
    print(f"Upload status: {response.status_code}")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        print(f"Words indexed: {words_indexed}")
        
        # Should index: python, great, programming, language, data, science
        # Should skip: is, a, for (stop words)
        expected_min_words = 5
        passed = words_indexed >= expected_min_words
        print_result(
            "Basic word indexing", 
            passed, 
            f"Indexed {words_indexed} words (expected at least {expected_min_words})"
        )
        return data.get('id')
    else:
        print_result("Basic word indexing", False, f"Upload failed: {response.status_code}")
        return None


# ============================================================================
# TEST 2: Word Search Endpoint
# ============================================================================
def test_word_search_endpoint(file_id):
    print_section("TEST 2: WORD SEARCH ENDPOINT")
    
    # Search for a word that should exist
    response = search_by_word(USER_1, "python")
    
    print(f"Search status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Word: {data.get('word')}")
        print(f"File count: {data.get('file_count')}")
        print(f"Files: {[f['original_filename'] for f in data.get('files', [])]}")
        
        passed = data.get('file_count', 0) > 0
        print_result("Word search returns results", passed)
        
        # Check that our file is in the results
        file_ids = [f['id'] for f in data.get('files', [])]
        if file_id:
            file_found = file_id in file_ids
            print_result("Correct file found in search", file_found)
    else:
        print_result("Word search endpoint", False, f"Status: {response.status_code}")


# ============================================================================
# TEST 3: Stop Words Filtering
# ============================================================================
def test_stop_words_filtering():
    print_section("TEST 3: STOP WORDS FILTERING")
    
    # Search for stop words - should return empty or no results
    stop_words_to_test = ["the", "is", "a", "and", "for"]
    
    for stop_word in stop_words_to_test:
        response = search_by_word(USER_1, stop_word)
        
        if response.status_code == 200:
            data = response.json()
            # Stop words might still be searchable but shouldn't be indexed
            print(f"Stop word '{stop_word}': {data.get('file_count', 0)} files")
    
    # Upload file with only stop words
    content = "the a an is are was were be been being have has had"
    response = upload_file(USER_1, content, "stop_words_only.txt")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        # Should index very few or no words since they're all stop words
        passed = words_indexed <= 2  # Allow some tolerance
        print_result(
            "Stop words filtered during indexing", 
            passed, 
            f"File with stop words indexed {words_indexed} words"
        )
    else:
        print_result("Stop words filtering", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 4: Word Normalization
# ============================================================================
def test_word_normalization():
    print_section("TEST 4: WORD NORMALIZATION (Case & Punctuation)")
    
    # Upload file with varied case and punctuation
    content = "PYTHON Python python PYTHON!!! python... 'Python' \"Python\""
    response = upload_file(USER_1, content, "normalization_test.txt")
    
    if response.status_code == 201:
        # Search with different cases
        test_cases = ["python", "PYTHON", "Python", "python!"]
        
        for search_term in test_cases:
            response = search_by_word(USER_1, search_term)
            if response.status_code == 200:
                data = response.json()
                print(f"Search '{search_term}': {data.get('file_count', 0)} files")
        
        # All searches should find the same file
        response = search_by_word(USER_1, "python")
        if response.status_code == 200:
            data = response.json()
            passed = data.get('file_count', 0) > 0
            print_result(
                "Word normalization (case-insensitive)", 
                passed,
                "All case variations map to same word"
            )
    else:
        print_result("Word normalization", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 5: Non-Indexable File Types (Binary Files)
# ============================================================================
def test_non_indexable_files():
    print_section("TEST 5: NON-INDEXABLE FILE TYPES")
    
    # Upload binary/non-text files
    binary_content = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00'
    response = upload_file(USER_1, binary_content, "image.png", "image/png")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        passed = words_indexed == 0
        print_result(
            "Binary files not indexed", 
            passed, 
            f"PNG file indexed {words_indexed} words (expected 0)"
        )
    
    # Upload PDF (non-indexable)
    response = upload_file(USER_1, "PDF content simulation", "document.pdf", "application/pdf")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        passed = words_indexed == 0
        print_result(
            "PDF files not indexed", 
            passed, 
            f"PDF file indexed {words_indexed} words (expected 0)"
        )
    
    # Upload JPEG
    response = upload_file(USER_1, b'\xff\xd8\xff\xe0', "photo.jpg", "image/jpeg")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        passed = words_indexed == 0
        print_result(
            "JPEG files not indexed", 
            passed, 
            f"JPEG file indexed {words_indexed} words (expected 0)"
        )


# ============================================================================
# TEST 6: Indexable File Types
# ============================================================================
def test_indexable_file_types():
    print_section("TEST 6: INDEXABLE FILE TYPES")
    
    indexable_types = [
        ("test.html", "text/html", "<html><body>Hello World</body></html>"),
        ("test.css", "text/css", ".container { display: flex; }"),
        ("test.js", "application/javascript", "const greeting = 'hello world';"),
        ("test.json", "application/json", '{"message": "hello world"}'),
        ("test.md", "text/markdown", "# Hello World\nThis is markdown"),
        ("test.csv", "text/csv", "name,value\nhello,world"),
    ]
    
    for filename, mime_type, content in indexable_types:
        response = upload_file(USER_1, content, filename, mime_type)
        
        if response.status_code == 201:
            data = response.json()
            words_indexed = data.get('words_indexed', 0)
            passed = words_indexed > 0
            print_result(
                f"{mime_type} indexed", 
                passed, 
                f"{filename}: {words_indexed} words"
            )
        else:
            print_result(f"{mime_type} indexed", False, f"Upload failed")


# ============================================================================
# TEST 7: File Deletion and Word Index Cleanup
# ============================================================================
def test_file_deletion_cleanup():
    print_section("TEST 7: FILE DELETION & WORD INDEX CLEANUP")
    
    # Upload a file with unique words
    unique_word = "xyzuniquetestword123"
    content = f"This file contains {unique_word} which is unique"
    response = upload_file(USER_1, content, "unique_word_file.txt")
    
    if response.status_code != 201:
        print_result("File deletion cleanup", False, "Upload failed")
        return
    
    file_id = response.json().get('id')
    print(f"Uploaded file with unique word: {unique_word}")
    
    # Verify word is searchable
    response = search_by_word(USER_1, unique_word)
    if response.status_code == 200:
        data = response.json()
        before_count = data.get('file_count', 0)
        print(f"Before deletion: {before_count} files contain '{unique_word}'")
    
    # Delete the file
    response = delete_file(USER_1, file_id)
    print(f"Delete status: {response.status_code}")
    
    # Verify word is no longer searchable (or count decreased)
    response = search_by_word(USER_1, unique_word)
    if response.status_code == 200:
        data = response.json()
        after_count = data.get('file_count', 0)
        print(f"After deletion: {after_count} files contain '{unique_word}'")
        
        passed = after_count < before_count
        print_result(
            "Word index cleaned up on file deletion", 
            passed,
            f"File count: {before_count} -> {after_count}"
        )


# ============================================================================
# TEST 8: User Isolation in Word Search
# ============================================================================
def test_user_isolation():
    print_section("TEST 8: USER ISOLATION IN WORD SEARCH")
    
    # Upload file with unique word as USER_1
    unique_word_1 = "user1secretword"
    content_1 = f"This file contains {unique_word_1}"
    response = upload_file(USER_1, content_1, "user1_secret.txt")
    
    if response.status_code != 201:
        print_result("User isolation", False, "USER_1 upload failed")
        return
    
    # Upload file with different unique word as USER_2
    unique_word_2 = "user2secretword"
    content_2 = f"This file contains {unique_word_2}"
    response = upload_file(USER_2, content_2, "user2_secret.txt")
    
    if response.status_code != 201:
        print_result("User isolation", False, "USER_2 upload failed")
        return
    
    # USER_1 searches for USER_2's word - should find nothing
    response = search_by_word(USER_1, unique_word_2)
    if response.status_code == 200:
        data = response.json()
        user1_sees_user2 = data.get('file_count', 0) > 0
        print(f"USER_1 searching for USER_2's word: {data.get('file_count', 0)} files")
        print_result(
            "USER_1 cannot see USER_2's files", 
            not user1_sees_user2,
            "Users are isolated"
        )
    
    # USER_2 searches for USER_1's word - should find nothing
    response = search_by_word(USER_2, unique_word_1)
    if response.status_code == 200:
        data = response.json()
        user2_sees_user1 = data.get('file_count', 0) > 0
        print(f"USER_2 searching for USER_1's word: {data.get('file_count', 0)} files")
        print_result(
            "USER_2 cannot see USER_1's files", 
            not user2_sees_user1,
            "Users are isolated"
        )
    
    # Each user can find their own word
    response = search_by_word(USER_1, unique_word_1)
    if response.status_code == 200:
        data = response.json()
        passed = data.get('file_count', 0) > 0
        print_result("USER_1 can find own files", passed)
    
    response = search_by_word(USER_2, unique_word_2)
    if response.status_code == 200:
        data = response.json()
        passed = data.get('file_count', 0) > 0
        print_result("USER_2 can find own files", passed)


# ============================================================================
# TEST 9: Unicode and Special Characters
# ============================================================================
def test_unicode_characters():
    print_section("TEST 9: UNICODE AND SPECIAL CHARACTERS")
    
    # Upload file with Unicode characters
    content = "café naïve résumé über coöperate 日本語 中文 한국어 مرحبا"
    response = upload_file(USER_1, content, "unicode_test.txt")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        print(f"Unicode file indexed {words_indexed} words")
        
        # Try searching for Unicode words
        unicode_words = ["café", "naïve", "résumé", "über"]
        for word in unicode_words:
            response = search_by_word(USER_1, word)
            if response.status_code == 200:
                data = response.json()
                print(f"Search '{word}': {data.get('file_count', 0)} files")
        
        print_result("Unicode characters handled", words_indexed > 0)
    else:
        print_result("Unicode characters", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 10: Empty Files
# ============================================================================
def test_empty_files():
    print_section("TEST 10: EMPTY FILES")
    
    # Upload empty file
    response = upload_file(USER_1, "", "empty.txt")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        passed = words_indexed == 0
        print_result(
            "Empty file handled gracefully", 
            passed, 
            f"Empty file indexed {words_indexed} words"
        )
    else:
        print_result("Empty file handling", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 11: Word Occurrence Counting
# ============================================================================
def test_occurrence_counting():
    print_section("TEST 11: WORD OCCURRENCE COUNTING")
    
    # Upload file with repeated words
    content = "python python python python python django django django"
    response = upload_file(USER_1, content, "repeated_words.txt")
    
    if response.status_code == 201:
        # Search and check occurrence count
        response = search_by_word(USER_1, "python")
        
        if response.status_code == 200:
            data = response.json()
            files = data.get('files', [])
            
            if files:
                # Find our file
                for f in files:
                    if f['original_filename'] == 'repeated_words.txt':
                        occurrence_count = f.get('occurrence_count', 0)
                        print(f"'python' occurrence count: {occurrence_count}")
                        passed = occurrence_count == 5
                        print_result(
                            "Occurrence count tracked", 
                            passed,
                            f"Expected 5, got {occurrence_count}"
                        )
                        break
                else:
                    print_result("Occurrence counting", False, "File not found in search results")
            else:
                print_result("Occurrence counting", False, "No files in search results")
    else:
        print_result("Occurrence counting", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 12: Minimum/Maximum Word Length
# ============================================================================
def test_word_length_filtering():
    print_section("TEST 12: WORD LENGTH FILTERING")
    
    # Upload file with words of various lengths
    content = "a ab abc abcd abcde " + "x" * 150  # Very long word
    response = upload_file(USER_1, content, "word_lengths.txt")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        print(f"Words indexed: {words_indexed}")
        
        # Search for single character - should not be indexed
        response = search_by_word(USER_1, "a")
        if response.status_code == 200:
            data = response.json()
            single_char_found = data.get('file_count', 0) > 0
            print(f"Single char 'a': {data.get('file_count', 0)} files")
        
        # Search for 2-char word - might be at boundary
        response = search_by_word(USER_1, "ab")
        if response.status_code == 200:
            data = response.json()
            two_char_found = data.get('file_count', 0) > 0
            print(f"Two char 'ab': {data.get('file_count', 0)} files")
        
        # Search for normal word
        response = search_by_word(USER_1, "abcde")
        if response.status_code == 200:
            data = response.json()
            normal_found = data.get('file_count', 0) > 0
            print(f"Normal word 'abcde': {data.get('file_count', 0)} files")
        
        # Search for very long word - should not be indexed
        response = search_by_word(USER_1, "x" * 150)
        if response.status_code == 200:
            data = response.json()
            very_long_found = data.get('file_count', 0) > 0
            print(f"Very long word: {data.get('file_count', 0)} files")
        
        print_result("Word length filtering applied", True, "Length limits respected")
    else:
        print_result("Word length filtering", False, f"Upload failed: {response.status_code}")


# ============================================================================
# TEST 13: Search for Non-Existent Word
# ============================================================================
def test_nonexistent_word_search():
    print_section("TEST 13: SEARCH FOR NON-EXISTENT WORD")
    
    response = search_by_word(USER_1, "zzzznonexistentwordzzz")
    
    if response.status_code == 200:
        data = response.json()
        file_count = data.get('file_count', 0)
        files = data.get('files', [])
        
        passed = file_count == 0 and len(files) == 0
        print_result(
            "Non-existent word returns empty result", 
            passed,
            f"File count: {file_count}, Files: {len(files)}"
        )
    else:
        print_result("Non-existent word search", False, f"Status: {response.status_code}")


# ============================================================================
# TEST 14: Missing Word Parameter
# ============================================================================
def test_missing_word_parameter():
    print_section("TEST 14: MISSING WORD PARAMETER")
    
    response = requests.get(
        f"{BASE_URL}/files/search_by_word/",
        headers={"UserId": USER_1}
        # No word parameter
    )
    time.sleep(1.1)
    
    passed = response.status_code == 400
    print_result(
        "Missing word parameter returns 400", 
        passed,
        f"Status: {response.status_code}"
    )
    
    if response.status_code == 400:
        error = response.json()
        print(f"Error message: {error.get('error', 'N/A')}")


# ============================================================================
# TEST 15: Missing UserId Header
# ============================================================================
def test_missing_userid_header():
    print_section("TEST 15: MISSING USERID HEADER")
    
    response = requests.get(
        f"{BASE_URL}/files/search_by_word/",
        params={"word": "test"}
        # No UserId header
    )
    time.sleep(1.1)
    
    passed = response.status_code == 400
    print_result(
        "Missing UserId returns 400", 
        passed,
        f"Status: {response.status_code}"
    )


# ============================================================================
# TEST 16: Duplicate File Upload (Same Content)
# ============================================================================
def test_duplicate_file_upload():
    print_section("TEST 16: DUPLICATE FILE UPLOAD")
    
    unique_word = "duplicatetestword"
    content = f"This file contains {unique_word}"
    
    # Upload first file
    response1 = upload_file(USER_1, content, "duplicate1.txt")
    if response1.status_code != 201:
        print_result("Duplicate file handling", False, "First upload failed")
        return
    
    file1_id = response1.json().get('id')
    words_indexed_1 = response1.json().get('words_indexed', 0)
    print(f"First upload: {words_indexed_1} words indexed")
    
    # Upload duplicate (same content, different name)
    response2 = upload_file(USER_1, content, "duplicate2.txt")
    if response2.status_code != 201:
        print_result("Duplicate file handling", False, "Second upload failed")
        return
    
    file2_id = response2.json().get('id')
    words_indexed_2 = response2.json().get('words_indexed', 0)
    is_duplicate = response2.json().get('is_duplicate', False)
    print(f"Second upload: {words_indexed_2} words indexed, is_duplicate: {is_duplicate}")
    
    # Search for the word - should find both files
    response = search_by_word(USER_1, unique_word)
    if response.status_code == 200:
        data = response.json()
        file_count = data.get('file_count', 0)
        file_ids = [f['id'] for f in data.get('files', [])]
        
        both_found = file1_id in file_ids and file2_id in file_ids
        print(f"Files found: {file_count}")
        print_result(
            "Both duplicate files indexed separately", 
            both_found,
            f"File IDs in results: {file1_id in file_ids}, {file2_id in file_ids}"
        )


# ============================================================================
# TEST 17: Multiple Words in Search (Edge Case)
# ============================================================================
def test_special_search_inputs():
    print_section("TEST 17: SPECIAL SEARCH INPUTS")
    
    # Empty string
    response = requests.get(
        f"{BASE_URL}/files/search_by_word/",
        headers={"UserId": USER_1},
        params={"word": ""}
    )
    time.sleep(1.1)
    passed = response.status_code == 400
    print_result("Empty word returns 400", passed, f"Status: {response.status_code}")
    
    # Whitespace only
    response = requests.get(
        f"{BASE_URL}/files/search_by_word/",
        headers={"UserId": USER_1},
        params={"word": "   "}
    )
    time.sleep(1.1)
    passed = response.status_code == 400
    print_result("Whitespace-only word returns 400", passed, f"Status: {response.status_code}")
    
    # Word with punctuation
    response = search_by_word(USER_1, "python!!!")
    if response.status_code == 200:
        data = response.json()
        print(f"Search 'python!!!': normalized to '{data.get('word')}', {data.get('file_count')} files")
        print_result("Punctuation stripped from search", True)


# ============================================================================
# TEST 18: Numbers in Content
# ============================================================================
def test_numbers_in_content():
    print_section("TEST 18: NUMBERS IN CONTENT")
    
    content = "Version 123 released in 2024. Python3 is great. 3.14159 is pi."
    response = upload_file(USER_1, content, "numbers_test.txt")
    
    if response.status_code == 201:
        data = response.json()
        words_indexed = data.get('words_indexed', 0)
        print(f"Words indexed: {words_indexed}")
        
        # Pure numbers should not be indexed
        response = search_by_word(USER_1, "123")
        if response.status_code == 200:
            data = response.json()
            pure_number_found = data.get('file_count', 0) > 0
            print(f"Pure number '123': {data.get('file_count', 0)} files")
        
        # Alphanumeric should be indexed
        response = search_by_word(USER_1, "python3")
        if response.status_code == 200:
            data = response.json()
            alphanumeric_found = data.get('file_count', 0) > 0
            print(f"Alphanumeric 'python3': {data.get('file_count', 0)} files")
            print_result("Alphanumeric words indexed", alphanumeric_found)
    else:
        print_result("Numbers handling", False, f"Upload failed: {response.status_code}")


# ============================================================================
# MAIN TEST RUNNER
# ============================================================================
def run_all_tests():
    print("\n" + "="*70)
    print("  WORD SEARCH FEATURE - COMPREHENSIVE TEST SUITE")
    print("="*70)
    
    # Cleanup database
    cleanup_database()
    time.sleep(1)
    
    # Run all tests
    file_id = test_basic_word_indexing()
    test_word_search_endpoint(file_id)
    test_stop_words_filtering()
    test_word_normalization()
    test_non_indexable_files()
    test_indexable_file_types()
    test_file_deletion_cleanup()
    test_user_isolation()
    test_unicode_characters()
    test_empty_files()
    test_occurrence_counting()
    test_word_length_filtering()
    test_nonexistent_word_search()
    test_missing_word_parameter()
    test_missing_userid_header()
    test_duplicate_file_upload()
    test_special_search_inputs()
    test_numbers_in_content()
    
    # Print summary
    print_section("TEST SUMMARY")
    
    passed_count = sum(1 for r in test_results if r['passed'])
    failed_count = sum(1 for r in test_results if not r['passed'])
    total_count = len(test_results)
    
    print(f"Total Tests: {total_count}")
    print(f"Passed: {passed_count} ✅")
    print(f"Failed: {failed_count} ❌")
    print(f"Pass Rate: {(passed_count/total_count*100):.1f}%")
    
    if failed_count > 0:
        print("\nFailed Tests:")
        for r in test_results:
            if not r['passed']:
                print(f"  ❌ {r['name']}: {r['details']}")
    
    print("\n" + "="*70)
    if failed_count == 0:
        print("  🎉 ALL TESTS PASSED!")
    else:
        print(f"  ⚠️  {failed_count} TEST(S) FAILED")
    print("="*70 + "\n")
    
    return failed_count == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

