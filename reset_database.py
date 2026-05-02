"""
Reset the database to a clean state for testing
"""
import os
import django
import sys

# Setup Django
sys.path.insert(0, 'backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

# Import Django models (path is added to sys.path above)
from files.models import File, FileContent, UserStorageQuota, ApiRateLimit, WordIndex, FileWordIndex  # type: ignore
import shutil

print("="*70)
print("Database Reset Utility")
print("="*70)

# Get counts before deletion
file_count = File.objects.count()
content_count = FileContent.objects.count()
quota_count = UserStorageQuota.objects.count()
rate_limit_count = ApiRateLimit.objects.count()
word_index_count = WordIndex.objects.count()
file_word_index_count = FileWordIndex.objects.count()

print(f"\nCurrent database state:")
print(f"  Files: {file_count}")
print(f"  FileContent: {content_count}")
print(f"  UserStorageQuota: {quota_count}")
print(f"  ApiRateLimit: {rate_limit_count}")
print(f"  WordIndex: {word_index_count}")
print(f"  FileWordIndex: {file_word_index_count}")

all_empty = (file_count == 0 and content_count == 0 and quota_count == 0 and 
             rate_limit_count == 0 and word_index_count == 0 and file_word_index_count == 0)

if all_empty:
    print("\n[OK] Database is already clean!")
else:
    print(f"\nDeleting all records...")
    
    # Delete in proper order to respect foreign keys
    FileWordIndex.objects.all().delete()
    WordIndex.objects.all().delete()
    File.objects.all().delete()
    FileContent.objects.all().delete()
    UserStorageQuota.objects.all().delete()
    ApiRateLimit.objects.all().delete()
    
    print("[OK] All database records deleted")
    
    # Clean up media files
    media_dir = 'backend/media/file_contents'
    if os.path.exists(media_dir):
        try:
            shutil.rmtree(media_dir)
            os.makedirs(media_dir, exist_ok=True)
            print("[OK] Media files cleaned up")
        except Exception as e:
            print(f"[WARN] Warning: Could not clean media files: {e}")

print("\n" + "="*70)
print("Database is now clean and ready for testing!")
print("="*70 + "\n")

