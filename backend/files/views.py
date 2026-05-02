from django.shortcuts import render
from django.db import transaction
from django.db.models import Sum, Count
from django.conf import settings
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from dateutil import parser as date_parser
import hashlib
import tempfile
import os
import re
import string
import logging

from .models import File, FileContent, UserStorageQuota, WordIndex, FileWordIndex
from .serializers import FileSerializer, UserStorageQuotaSerializer

logger = logging.getLogger(__name__)

# Configuration for word indexing
MAX_INDEXABLE_FILE_SIZE = 5 * 1024 * 1024  # 5MB
MAX_WORDS_PER_FILE = 10000
MIN_WORD_LENGTH = 2
MAX_WORD_LENGTH = 100

# MIME types that can be indexed for text content
INDEXABLE_MIME_TYPES = {
    'text/plain',
    'text/html',
    'text/css',
    'text/javascript',
    'text/markdown',
    'text/csv',
    'text/xml',
    'application/json',
    'application/xml',
    'application/javascript',
    'application/x-python',
    'application/x-python-code',
}

# Common stop words to skip indexing
STOP_WORDS = {
    'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
    'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
    'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
    'from', 'as', 'into', 'through', 'during', 'before', 'after', 'above',
    'below', 'between', 'under', 'again', 'further', 'then', 'once',
    'here', 'there', 'when', 'where', 'why', 'how', 'all', 'each', 'few',
    'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only',
    'own', 'same', 'so', 'than', 'too', 'very', 'just', 'and', 'but',
    'if', 'or', 'because', 'until', 'while', 'this', 'that', 'these',
    'those', 'it', 'its', 'i', 'me', 'my', 'myself', 'we', 'our', 'ours',
    'ourselves', 'you', 'your', 'yours', 'yourself', 'yourselves', 'he',
    'him', 'his', 'himself', 'she', 'her', 'hers', 'herself', 'they',
    'them', 'their', 'theirs', 'themselves', 'what', 'which', 'who',
    'whom', 'am', 'any', 'both', 'down', 'up', 'out', 'off', 'over',
    'own', 're', 's', 't', 'd', 'll', 'm', 'o', 've', 'y', 'ain', 'aren',
    'couldn', 'didn', 'doesn', 'hadn', 'hasn', 'haven', 'isn', 'ma',
    'mightn', 'mustn', 'needn', 'shan', 'shouldn', 'wasn', 'weren',
    'won', 'wouldn'
}


class FileViewSet(viewsets.ModelViewSet):
    serializer_class = FileSerializer

    def get_queryset(self):
        """
        Get queryset filtered by user_id and search/filter parameters.
        """
        user_id = getattr(self.request, 'user_id', None)
        if not user_id:
            return File.objects.none()
        
        # Base queryset - only non-deleted files for this user
        queryset = File.objects.filter(
            user_id=user_id,
            is_deleted=False
        ).select_related('content')
        
        # Apply search and filters
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(original_filename__icontains=search)
        
        file_type = self.request.query_params.get('file_type', None)
        if file_type:
            queryset = queryset.filter(content__mime_type=file_type)
        
        min_size = self.request.query_params.get('min_size', None)
        if min_size:
            try:
                queryset = queryset.filter(content__size__gte=int(min_size))
            except ValueError:
                pass
        
        max_size = self.request.query_params.get('max_size', None)
        if max_size:
            try:
                queryset = queryset.filter(content__size__lte=int(max_size))
            except ValueError:
                pass
        
        start_date = self.request.query_params.get('start_date', None)
        if start_date:
            try:
                start_dt = date_parser.isoparse(start_date)
                queryset = queryset.filter(uploaded_at__gte=start_dt)
            except (ValueError, TypeError):
                pass
        
        end_date = self.request.query_params.get('end_date', None)
        if end_date:
            try:
                end_dt = date_parser.isoparse(end_date)
                queryset = queryset.filter(uploaded_at__lte=end_dt)
            except (ValueError, TypeError):
                pass
        
        return queryset

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """
        Upload a file with deduplication and quota checking.
        Uses transaction.atomic to ensure data consistency.
        """
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response(
                {'error': 'No file provided'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return Response(
                {'error': 'UserId header is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Calculate file hash for deduplication
        content_hash = self._calculate_file_hash(file_obj)
        file_size = file_obj.size
        mime_type = file_obj.content_type or 'application/octet-stream'
        
        # Get or create user quota (with select_for_update to lock the row)
        user_quota, created = UserStorageQuota.objects.select_for_update().get_or_create(
            user_id=user_id,
            defaults={
                'storage_limit_bytes': settings.STORAGE_QUOTA_PER_USER_BYTES
            }
        )
        
        # Check if adding this file would exceed quota
        # For deduplication: only count if this is a NEW unique file
        file_content_exists = FileContent.objects.filter(content_hash=content_hash).exists()
        
        if not file_content_exists:
            # New unique file - check quota
            if not user_quota.has_quota_for(file_size):
                return Response(
                    {
                        'error': 'Storage Quota Exceeded',
                        'details': {
                            'used_mb': round(user_quota.total_storage_bytes / (1024 * 1024), 2),
                            'limit_mb': round(user_quota.storage_limit_bytes / (1024 * 1024), 2),
                            'remaining_mb': round(user_quota.remaining_quota() / (1024 * 1024), 2),
                            'file_size_mb': round(file_size / (1024 * 1024), 2)
                        }
                    },
                    status=429
                )
        
        # Get or create FileContent (deduplication happens here)
        file_content, is_duplicate = self._get_or_create_file_content(
            content_hash, 
            file_obj, 
            file_size, 
            mime_type
        )
        
        # Create File record
        file_record = File.objects.create(
            content=file_content,
            user_id=user_id,
            original_filename=file_obj.name
        )
        
        # Increment reference count (atomic operation with F() expression)
        file_content.increment_reference()
        
        # Recalculate user quota
        user_quota.recalculate_storage()
        
        # Serialize and return response
        serializer = self.get_serializer(file_record)
        response_data = serializer.data
        response_data['message'] = 'File uploaded successfully'
        response_data['is_duplicate'] = is_duplicate
        
        if is_duplicate:
            response_data['message'] = 'File uploaded successfully (duplicate detected, storage saved)'
        
        # Index words from the file content (for text-based files)
        words_indexed = self._index_file_words(file_record, file_obj, mime_type)
        if words_indexed > 0:
            response_data['words_indexed'] = words_indexed
        
        return Response(response_data, status=status.HTTP_201_CREATED)
    
    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """
        Soft delete a file and update quota.
        Uses transaction.atomic to ensure consistency during deletion.
        """
        try:
            instance = self.get_object()
            user_id = getattr(request, 'user_id', None)
            
            # Verify ownership
            if instance.user_id != user_id:
                return Response(
                    {'error': 'You do not have permission to delete this file'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Check if already deleted
            if instance.is_deleted:
                return Response(
                    {'error': 'File already deleted'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Soft delete (will handle reference counting atomically)
            instance.delete()
            
            # Recalculate quota
            try:
                user_quota = UserStorageQuota.objects.select_for_update().get(user_id=user_id)
                user_quota.recalculate_storage()
            except UserStorageQuota.DoesNotExist:
                pass
            
            return Response(status=status.HTTP_204_NO_CONTENT)
            
        except Exception as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error deleting file: {e}", exc_info=True)
            
            return Response(
                {'error': 'Internal server error during file deletion', 'details': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def file_types(self, request):
        """
        Get list of unique file types (MIME types) for the user.
        Returns a simple array of MIME type strings.
        """
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return Response(
                {'error': 'UserId header is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get unique file types for this user's files
        file_types = File.objects.filter(
            user_id=user_id,
            is_deleted=False
        ).values_list('content__mime_type', flat=True).distinct().order_by('content__mime_type')
        
        # Return as simple array per API contract
        return Response(list(file_types))
    
    @action(detail=False, methods=['get'])
    def storage_stats(self, request):
        """
        Get storage statistics including deduplication savings.
        """
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return Response(
                {'error': 'UserId header is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get or create user quota
        user_quota, created = UserStorageQuota.objects.get_or_create(
            user_id=user_id,
            defaults={
                'storage_limit_bytes': settings.STORAGE_QUOTA_PER_USER_BYTES
            }
        )
        
        # Recalculate to ensure accuracy
        user_quota.recalculate_storage()
        
        # Calculate user's total uploaded size (including duplicates)
        user_files = File.objects.filter(user_id=user_id, is_deleted=False)
        total_uploaded = user_files.aggregate(
            total=Sum('content__size')
        )['total'] or 0
        
        # Calculate global deduplication stats
        global_stats = self._get_global_deduplication_stats()
        
        # Helper function to format file size with appropriate unit
        def format_size(bytes_value):
            """Format bytes into appropriate unit (bytes, KB, MB, GB)"""
            if bytes_value < 1024:
                return {'bytes': bytes_value, 'formatted': f"{bytes_value} B", 'unit': 'bytes'}
            elif bytes_value < 1024 * 1024:
                kb = round(bytes_value / 1024, 2)
                return {'bytes': bytes_value, 'kb': kb, 'formatted': f"{kb} KB", 'unit': 'KB'}
            elif bytes_value < 1024 * 1024 * 1024:
                mb = round(bytes_value / (1024 * 1024), 2)
                return {'bytes': bytes_value, 'mb': mb, 'formatted': f"{mb} MB", 'unit': 'MB'}
            else:
                gb = round(bytes_value / (1024 * 1024 * 1024), 2)
                return {'bytes': bytes_value, 'gb': gb, 'formatted': f"{gb} GB", 'unit': 'GB'}
        
        # API Contract format
        savings = total_uploaded - user_quota.total_storage_bytes
        savings_percentage = round((savings / total_uploaded * 100), 2) if total_uploaded > 0 else 0.0
        
        return Response({
            'user_id': user_id,
            'total_storage_used': user_quota.total_storage_bytes,
            'original_storage_used': total_uploaded,
            'storage_savings': savings,
            'savings_percentage': savings_percentage,
            # Additional fields for enhanced functionality
            'total_storage_used_mb': round(user_quota.total_storage_bytes / (1024 * 1024), 2),
            'original_storage_used_mb': round(total_uploaded / (1024 * 1024), 2),
            'storage_savings_mb': round(savings / (1024 * 1024), 2),
            'file_count': user_quota.file_count,
            'storage_limit_bytes': user_quota.storage_limit_bytes,
            'storage_limit_mb': round(user_quota.storage_limit_bytes / (1024 * 1024), 2),
            'remaining_bytes': user_quota.remaining_quota(),
            'remaining_mb': round(user_quota.remaining_quota() / (1024 * 1024), 2)
        })
    
    def _calculate_file_hash(self, file_obj):
        """Calculate SHA-256 hash of file content"""
        hash_algo = hashlib.sha256()
        
        # Reset file pointer
        file_obj.seek(0)
        
        # Read file in chunks
        for chunk in file_obj.chunks():
            hash_algo.update(chunk)
        
        # Reset file pointer for later use
        file_obj.seek(0)
        
        return hash_algo.hexdigest()
    
    def _get_or_create_file_content(self, content_hash, file_obj, file_size, mime_type):
        """
        Get existing FileContent or create new one.
        Returns (FileContent, is_duplicate)
        Uses get_or_create with proper locking to prevent race conditions.
        """
        # Use get_or_create which is atomic at the database level
        file_content, created = FileContent.objects.get_or_create(
            content_hash=content_hash,
            defaults={
                'physical_file': file_obj,
                'size': file_size,
                'mime_type': mime_type
            }
        )
        
        # If not created, it's a duplicate
        is_duplicate = not created
        
        return file_content, is_duplicate
    
    def _get_global_deduplication_stats(self):
        """Calculate global deduplication statistics"""
        # Helper function to format file size
        def format_size(bytes_value):
            """Format bytes into appropriate unit"""
            if bytes_value < 1024:
                return f"{bytes_value} B"
            elif bytes_value < 1024 * 1024:
                return f"{round(bytes_value / 1024, 2)} KB"
            elif bytes_value < 1024 * 1024 * 1024:
                return f"{round(bytes_value / (1024 * 1024), 2)} MB"
            else:
                return f"{round(bytes_value / (1024 * 1024 * 1024), 2)} GB"
        
        # Total files
        total_files = File.objects.filter(is_deleted=False).count()
        
        # Unique file contents
        unique_files = FileContent.objects.count()
        
        # Total uploaded size (with duplicates)
        total_uploaded = File.objects.filter(
            is_deleted=False
        ).aggregate(
            total=Sum('content__size')
        )['total'] or 0
        
        # Unique storage size
        unique_storage = FileContent.objects.aggregate(
            total=Sum('size')
        )['total'] or 0
        
        savings = total_uploaded - unique_storage
        savings_percentage = (savings / total_uploaded * 100) if total_uploaded > 0 else 0
        
        return {
            'total_files': total_files,
            'unique_files': unique_files,
            'duplicate_files': total_files - unique_files,
            'total_uploaded_size_bytes': total_uploaded,
            'total_uploaded_size_mb': round(total_uploaded / (1024 * 1024), 2),
            'total_uploaded_size_kb': round(total_uploaded / 1024, 2),
            'total_uploaded_formatted': format_size(total_uploaded),
            'unique_storage_size_bytes': unique_storage,
            'unique_storage_size_mb': round(unique_storage / (1024 * 1024), 2),
            'unique_storage_size_kb': round(unique_storage / 1024, 2),
            'unique_storage_formatted': format_size(unique_storage),
            'storage_saved_bytes': savings,
            'storage_saved_mb': round(savings / (1024 * 1024), 2),
            'storage_saved_kb': round(savings / 1024, 2),
            'storage_saved_formatted': format_size(savings),
            'savings_percentage': round(savings_percentage, 2)
        }
    
    def _is_indexable_file(self, mime_type, file_size):
        """
        Check if a file should be indexed for word search.
        Only text-based files under the size limit are indexed.
        """
        # Check size limit
        if file_size > MAX_INDEXABLE_FILE_SIZE:
            return False
        
        # Check MIME type
        if mime_type in INDEXABLE_MIME_TYPES:
            return True
        
        # Also allow text/* types not explicitly listed
        if mime_type.startswith('text/'):
            return True
        
        return False
    
    def _normalize_word(self, word):
        """
        Normalize a word for indexing.
        Returns None if word should be skipped.
        """
        # Lowercase
        word = word.lower()
        
        # Remove leading/trailing punctuation
        word = word.strip(string.punctuation)
        
        # Skip if too short or too long
        if len(word) < MIN_WORD_LENGTH or len(word) > MAX_WORD_LENGTH:
            return None
        
        # Skip stop words
        if word in STOP_WORDS:
            return None
        
        # Skip pure numbers (but allow alphanumeric like "python3")
        if word.isdigit():
            return None
        
        return word
    
    def _extract_words(self, content):
        """
        Extract and normalize words from text content.
        Returns a dictionary of {word: occurrence_count}.
        """
        # Use regex to find words (including Unicode)
        raw_words = re.findall(r'\b[\w]+\b', content, re.UNICODE)
        
        word_counts = {}
        for raw_word in raw_words:
            normalized = self._normalize_word(raw_word)
            if normalized:
                word_counts[normalized] = word_counts.get(normalized, 0) + 1
                
                # Limit total unique words per file
                if len(word_counts) >= MAX_WORDS_PER_FILE:
                    break
        
        return word_counts
    
    def _index_file_words(self, file_record, file_obj, mime_type):
        """
        Extract words from file content and create word index entries.
        Returns the number of words indexed.
        """
        file_size = file_obj.size
        
        # Check if file is indexable
        if not self._is_indexable_file(mime_type, file_size):
            return 0
        
        try:
            # Reset file pointer and read content
            file_obj.seek(0)
            content = file_obj.read()
            
            # Decode if bytes
            if isinstance(content, bytes):
                try:
                    content = content.decode('utf-8')
                except UnicodeDecodeError:
                    try:
                        content = content.decode('latin-1')
                    except UnicodeDecodeError:
                        logger.warning(f"Could not decode file {file_record.id} for word indexing")
                        return 0
            
            # Extract words
            word_counts = self._extract_words(content)
            
            if not word_counts:
                return 0
            
            # Create word index entries
            words_indexed = 0
            for word, count in word_counts.items():
                try:
                    # Get or create WordIndex (atomic)
                    word_index, created = WordIndex.objects.get_or_create(
                        word=word,
                        defaults={'file_count': 0}
                    )
                    
                    # Create FileWordIndex entry
                    FileWordIndex.objects.create(
                        word_index=word_index,
                        file=file_record,
                        occurrence_count=count
                    )
                    
                    # Increment file count (atomic)
                    word_index.increment_file_count()
                    words_indexed += 1
                    
                except Exception as e:
                    # Log but continue with other words
                    logger.warning(f"Error indexing word '{word}' for file {file_record.id}: {e}")
                    continue
            
            logger.info(f"Indexed {words_indexed} words for file {file_record.id}")
            return words_indexed
            
        except Exception as e:
            logger.error(f"Error indexing file {file_record.id}: {e}")
            return 0
    
    @action(detail=False, methods=['get'])
    def search_by_word(self, request):
        """
        Search for files containing a specific word.
        
        Query Parameters:
            - word: The word to search for (required)
        
        Returns:
            - word: The searched word
            - file_count: Number of files containing the word
            - files: List of files with metadata
        """
        user_id = getattr(request, 'user_id', None)
        if not user_id:
            return Response(
                {'error': 'UserId header is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get search word from query params
        search_word = request.query_params.get('word', '').strip()
        if not search_word:
            return Response(
                {'error': 'Query parameter "word" is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Normalize the search word
        normalized_word = self._normalize_word(search_word)
        if not normalized_word:
            # If word is a stop word or too short, still try exact match
            normalized_word = search_word.lower().strip(string.punctuation)
        
        # Find the word in the index
        try:
            word_index = WordIndex.objects.get(word=normalized_word)
        except WordIndex.DoesNotExist:
            return Response({
                'word': normalized_word,
                'file_count': 0,
                'files': []
            })
        
        # Get files for this user that contain the word
        file_word_links = FileWordIndex.objects.filter(
            word_index=word_index,
            file__user_id=user_id,
            file__is_deleted=False
        ).select_related('file', 'file__content').order_by('-file__uploaded_at')
        
        # Build response
        files_data = []
        for link in file_word_links:
            file_obj = link.file
            files_data.append({
                'id': str(file_obj.id),
                'original_filename': file_obj.original_filename,
                'file_type': file_obj.content.mime_type,
                'size': file_obj.content.size,
                'uploaded_at': file_obj.uploaded_at.isoformat(),
                'occurrence_count': link.occurrence_count
            })
        
        return Response({
            'word': normalized_word,
            'file_count': len(files_data),
            'files': files_data
        })
