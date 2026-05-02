from rest_framework import serializers
from .models import File, FileContent, UserStorageQuota, WordIndex, FileWordIndex


class FileContentSerializer(serializers.ModelSerializer):
    """Serializer for FileContent model"""
    class Meta:
        model = FileContent
        fields = ['id', 'content_hash', 'size', 'mime_type', 'reference_count', 'created_at']
        read_only_fields = ['id', 'content_hash', 'size', 'mime_type', 'reference_count', 'created_at']


class FileSerializer(serializers.ModelSerializer):
    """Serializer for File model with deduplication support"""
    file_type = serializers.CharField(source='content.mime_type', read_only=True)
    size = serializers.IntegerField(source='content.size', read_only=True)
    file = serializers.FileField(source='content.physical_file', read_only=True)
    file_hash = serializers.CharField(source='content.content_hash', read_only=True)
    reference_count = serializers.IntegerField(source='content.reference_count', read_only=True)
    is_duplicate = serializers.SerializerMethodField()
    is_reference = serializers.SerializerMethodField()
    original_file = serializers.SerializerMethodField()
    
    class Meta:
        model = File
        fields = [
            'id', 
            'file', 
            'original_filename', 
            'file_type', 
            'size', 
            'uploaded_at',
            'user_id',
            'file_hash',
            'reference_count',
            'is_duplicate',
            'is_reference',
            'original_file'
        ]
        read_only_fields = [
            'id', 
            'uploaded_at', 
            'user_id', 
            'file', 
            'file_type', 
            'size',
            'file_hash',
            'reference_count',
            'is_duplicate',
            'is_reference',
            'original_file'
        ]
    
    def get_is_duplicate(self, obj):
        """Check if this file's content was already uploaded before"""
        if obj.content:
            return obj.content.reference_count > 1
        return False
    
    def get_is_reference(self, obj):
        """
        Boolean indicating if this is a reference to another file.
        True if this file references content that was uploaded by someone else first.
        """
        if not obj.content:
            return False
        
        # Check if there's an earlier File that references the same content
        earlier_file = File.objects.filter(
            content=obj.content,
            uploaded_at__lt=obj.uploaded_at,
            is_deleted=False
        ).first()
        
        return earlier_file is not None
    
    def get_original_file(self, obj):
        """
        UUID of original file if this is a duplicate.
        Returns the ID of the first file that uploaded this content.
        """
        if not obj.content:
            return None
        
        # Find the earliest file with this content
        original_file = File.objects.filter(
            content=obj.content,
            is_deleted=False
        ).order_by('uploaded_at').first()
        
        # If this file IS the original, return None
        if original_file and original_file.id == obj.id:
            return None
        
        # Otherwise return the original file's ID
        return str(original_file.id) if original_file else None


class UserStorageQuotaSerializer(serializers.ModelSerializer):
    """Serializer for UserStorageQuota"""
    used_mb = serializers.SerializerMethodField()
    limit_mb = serializers.SerializerMethodField()
    remaining_mb = serializers.SerializerMethodField()
    percentage_used = serializers.SerializerMethodField()
    
    class Meta:
        model = UserStorageQuota
        fields = [
            'user_id',
            'total_storage_bytes',
            'used_mb',
            'storage_limit_bytes',
            'limit_mb',
            'remaining_mb',
            'percentage_used',
            'file_count',
            'last_updated'
        ]
        read_only_fields = ['user_id', 'last_updated']
    
    def get_used_mb(self, obj):
        return round(obj.total_storage_bytes / (1024 * 1024), 2)
    
    def get_limit_mb(self, obj):
        return round(obj.storage_limit_bytes / (1024 * 1024), 2)
    
    def get_remaining_mb(self, obj):
        return round(obj.remaining_quota() / (1024 * 1024), 2)
    
    def get_percentage_used(self, obj):
        if obj.storage_limit_bytes > 0:
            return round((obj.total_storage_bytes / obj.storage_limit_bytes) * 100, 2)
        return 0.0


class WordIndexSerializer(serializers.ModelSerializer):
    """Serializer for WordIndex model"""
    class Meta:
        model = WordIndex
        fields = ['id', 'word', 'file_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'word', 'file_count', 'created_at', 'updated_at']


class FileWordIndexSerializer(serializers.ModelSerializer):
    """Serializer for FileWordIndex model"""
    word = serializers.CharField(source='word_index.word', read_only=True)
    file_id = serializers.UUIDField(source='file.id', read_only=True)
    filename = serializers.CharField(source='file.original_filename', read_only=True)
    
    class Meta:
        model = FileWordIndex
        fields = ['id', 'word', 'file_id', 'filename', 'occurrence_count', 'created_at']
        read_only_fields = ['id', 'word', 'file_id', 'filename', 'occurrence_count', 'created_at']


class WordSearchResultSerializer(serializers.Serializer):
    """Serializer for word search results"""
    word = serializers.CharField()
    file_count = serializers.IntegerField()
    files = serializers.ListField(child=serializers.DictField())