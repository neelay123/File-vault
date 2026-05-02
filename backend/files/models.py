from django.db import models
from django.db.models import Sum, F
from django.utils import timezone
from datetime import timedelta
import uuid
import os


def file_content_upload_path(instance, filename):
    """Generate file path for FileContent"""
    ext = filename.split('.')[-1] if '.' in filename else 'bin'
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join('file_contents', filename)


class FileContent(models.Model):
    """
    Stores unique file content based on SHA-256 hash.
    Enables deduplication - multiple File records can reference the same FileContent.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # SHA-256 hash for deduplication
    content_hash = models.CharField(max_length=64, unique=True, db_index=True)
    
    # Physical file storage
    physical_file = models.FileField(upload_to=file_content_upload_path)
    
    # File properties
    size = models.BigIntegerField()
    mime_type = models.CharField(max_length=255)
    
    # Reference tracking for cleanup
    reference_count = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['content_hash']),
            models.Index(fields=['mime_type']),
            models.Index(fields=['size']),
        ]
    
    def __str__(self):
        return f"{self.content_hash[:8]}... ({self.size} bytes, refs: {self.reference_count})"
    
    def increment_reference(self):
        """
        Increment reference count atomically using F() expression.
        Prevents race conditions during concurrent uploads.
        """
        FileContent.objects.filter(pk=self.pk).update(reference_count=F('reference_count') + 1)
        # Refresh from DB to get updated value
        self.refresh_from_db(fields=['reference_count'])
    
    def decrement_reference(self):
        """
        Decrement reference count atomically and delete if no more references.
        Uses F() expression to prevent race conditions.
        """
        # Atomically decrement the count
        FileContent.objects.filter(pk=self.pk).update(reference_count=F('reference_count') - 1)
        # Refresh to get the new value
        self.refresh_from_db(fields=['reference_count'])
        
        if self.reference_count <= 0:
            # No more references, delete physical file
            if self.physical_file:
                self.physical_file.delete(save=False)
            self.delete()


class File(models.Model):
    """
    Represents a user's file record.
    Multiple users can have files pointing to the same FileContent (deduplication).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Reference to actual content (many-to-one)
    content = models.ForeignKey(
        FileContent,
        on_delete=models.PROTECT,
        related_name='files'
    )
    
    # User identification (from UserId header)
    user_id = models.CharField(max_length=255, db_index=True)
    
    # User's original filename
    original_filename = models.CharField(max_length=255)
    
    # Upload timestamp
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # Soft delete support
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['user_id', '-uploaded_at']),
            models.Index(fields=['user_id', 'is_deleted']),
            models.Index(fields=['original_filename']),
            models.Index(fields=['uploaded_at']),
        ]
    
    @property
    def file_type(self):
        """Access mime_type through content"""
        return self.content.mime_type
    
    @property
    def size(self):
        """Access size through content"""
        return self.content.size
    
    @property
    def file(self):
        """Access physical file through content"""
        return self.content.physical_file
    
    def __str__(self):
        return f"{self.user_id}: {self.original_filename}"
    
    def delete(self, *args, **kwargs):
        """Override delete to handle soft delete and reference counting"""
        if not self.is_deleted:
            self.is_deleted = True
            self.deleted_at = timezone.now()
            self.save(update_fields=['is_deleted', 'deleted_at'])
            
            # Decrement reference count on FileContent
            try:
                if self.content:
                    self.content.decrement_reference()
            except Exception as e:
                # Log the error but don't fail the delete operation
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Error decrementing reference count for file {self.id}: {e}")
            
            # Cleanup word indices for this file
            self._cleanup_word_indices()
    
    def _cleanup_word_indices(self):
        """Remove word index entries for this file and update word counts"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Get all word links for this file
            word_links = self.word_links.select_related('word_index').all()
            
            # Decrement file_count for each word
            for link in word_links:
                try:
                    link.word_index.decrement_file_count()
                except Exception as e:
                    logger.error(f"Error decrementing word count for {link.word_index.word}: {e}")
            
            # Delete all word links for this file
            self.word_links.all().delete()
            
            # Cleanup orphaned WordIndex entries (file_count <= 0)
            WordIndex.cleanup_orphaned()
            
        except Exception as e:
            logger.error(f"Error cleaning up word indices for file {self.id}: {e}")
    
    def hard_delete(self):
        """Actually delete the record from database"""
        super().delete()


class UserStorageQuota(models.Model):
    """
    Tracks storage usage and limits per user.
    """
    user_id = models.CharField(max_length=255, unique=True, primary_key=True)
    
    # Current storage used (sum of unique FileContent sizes)
    total_storage_bytes = models.BigIntegerField(default=0)
    
    # Configurable limit (default 10MB)
    storage_limit_bytes = models.BigIntegerField(default=10 * 1024 * 1024)
    
    # Number of active files
    file_count = models.IntegerField(default=0)
    
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user_id']),
        ]
    
    def has_quota_for(self, file_size):
        """Check if user has enough quota for a file of given size"""
        return (self.total_storage_bytes + file_size) <= self.storage_limit_bytes
    
    def remaining_quota(self):
        """Return remaining storage in bytes"""
        return max(0, self.storage_limit_bytes - self.total_storage_bytes)
    
    def recalculate_storage(self):
        """Recalculate actual storage used by this user"""
        unique_content_ids = File.objects.filter(
            user_id=self.user_id,
            is_deleted=False
        ).values_list('content_id', flat=True).distinct()
        
        total = FileContent.objects.filter(
            id__in=unique_content_ids
        ).aggregate(total=Sum('size'))['total'] or 0
        
        file_count = File.objects.filter(
            user_id=self.user_id,
            is_deleted=False
        ).count()
        
        self.total_storage_bytes = total
        self.file_count = file_count
        self.save()
        
        return total
    
    def __str__(self):
        used_mb = self.total_storage_bytes / (1024 * 1024)
        limit_mb = self.storage_limit_bytes / (1024 * 1024)
        return f"{self.user_id}: {used_mb:.2f}MB / {limit_mb:.2f}MB"


class ApiRateLimit(models.Model):
    """
    Database-backed rate limiting.
    Note: Redis is recommended for production use.
    """
    user_id = models.CharField(max_length=255, db_index=True)
    endpoint = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user_id', 'timestamp']),
        ]
    
    @classmethod
    def check_rate_limit(cls, user_id, limit=2, period_seconds=1):
        """
        Check if user has exceeded rate limit.
        Returns (allowed: bool, remaining: int, retry_after: float)
        """
        cutoff = timezone.now() - timedelta(seconds=period_seconds)
        
        # Count recent calls
        recent_calls = cls.objects.filter(
            user_id=user_id,
            timestamp__gte=cutoff
        ).count()
        
        allowed = recent_calls < limit
        remaining = max(0, limit - recent_calls)
        retry_after = 0.0
        
        if not allowed:
            # Calculate retry_after
            oldest_call = cls.objects.filter(
                user_id=user_id,
                timestamp__gte=cutoff
            ).order_by('timestamp').first()
            
            if oldest_call:
                retry_after = period_seconds - (timezone.now() - oldest_call.timestamp).total_seconds()
                retry_after = max(0.0, retry_after)
        
        return allowed, remaining, retry_after
    
    @classmethod
    def record_call(cls, user_id, endpoint='/api/files/'):
        """Record an API call"""
        cls.objects.create(user_id=user_id, endpoint=endpoint)
    
    @classmethod
    def cleanup_old_records(cls, days=1):
        """Clean up old rate limit records"""
        cutoff = timezone.now() - timedelta(days=days)
        cls.objects.filter(timestamp__lt=cutoff).delete()
    
    def __str__(self):
        return f"{self.user_id} - {self.endpoint} at {self.timestamp}"


class WordIndex(models.Model):
    """
    Central registry of unique words across all files.
    Acts as the "key" in the word -> files mapping (inverted index).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # The word (lowercase, normalized) - UNIQUE
    word = models.CharField(max_length=255, unique=True, db_index=True)
    
    # Cached count of files containing this word (for quick stats)
    file_count = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['word']),
            models.Index(fields=['file_count']),
        ]
    
    def __str__(self):
        return f"{self.word} ({self.file_count} files)"
    
    def increment_file_count(self):
        """Atomically increment file count using F() expression"""
        WordIndex.objects.filter(pk=self.pk).update(file_count=F('file_count') + 1)
        self.refresh_from_db(fields=['file_count'])
    
    def decrement_file_count(self):
        """Atomically decrement file count using F() expression"""
        WordIndex.objects.filter(pk=self.pk).update(file_count=F('file_count') - 1)
        self.refresh_from_db(fields=['file_count'])
    
    @classmethod
    def cleanup_orphaned(cls):
        """Remove WordIndex entries with no file references"""
        cls.objects.filter(file_count__lte=0).delete()


class FileWordIndex(models.Model):
    """
    Links words to files (many-to-many relationship).
    Enables word-based file lookup (inverted index).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Reference to the word
    word_index = models.ForeignKey(
        WordIndex,
        on_delete=models.CASCADE,
        related_name='file_links'
    )
    
    # Reference to the file
    file = models.ForeignKey(
        File,
        on_delete=models.CASCADE,
        related_name='word_links'
    )
    
    # How many times the word appears in this file
    occurrence_count = models.IntegerField(default=1)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        # Prevent duplicate word-file pairs
        unique_together = ['word_index', 'file']
        indexes = [
            models.Index(fields=['word_index', 'file']),
            models.Index(fields=['file']),
        ]
    
    def __str__(self):
        return f"{self.word_index.word} -> {self.file.original_filename}"
