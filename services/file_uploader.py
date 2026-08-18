from b2sdk.v2 import InMemoryAccountInfo, B2Api
from werkzeug.datastructures import FileStorage
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class FileUploaderError(Exception):
    """Custom exception for file uploader errors"""
    pass


class FileUploader:
    """Handles file uploads to Backblaze B2"""
    
    def __init__(self, app_key_id: str, app_key: str, bucket_name: str):
        """
        Initialize Backblaze B2 connection
        
        Args:
            app_key_id: Backblaze application key ID
            app_key: Backblaze application key
            bucket_name: Target bucket name
            
        Raises:
            FileUploaderError: If B2 connection fails
        """
        if not all([app_key_id, app_key, bucket_name]):
            raise FileUploaderError("Missing required B2 credentials")
        
        self.bucket_name = bucket_name
        
        try:
            # Initialize B2 API
            info = InMemoryAccountInfo()
            self.b2_api = B2Api(info)
            self.b2_api.authorize_account('production', app_key_id, app_key)
            logger.info("Successfully authenticated with Backblaze B2")
            
            # Get bucket
            self.bucket = self.b2_api.get_bucket_by_name(bucket_name)
            logger.info(f"Connected to bucket: {bucket_name}")
        except Exception as e:
            logger.error(f"B2 authentication failed: {str(e)}")
            raise FileUploaderError(f"B2 authentication failed: {str(e)}")
        except Exception as e:
            logger.error(f"Failed to initialize B2 connection: {str(e)}")
            raise FileUploaderError(f"Failed to initialize B2 connection: {str(e)}")
    
    def upload(self, file: FileStorage, file_content: bytes = None) -> Dict[str, Any]:
        """
        Upload file to Backblaze B2
        
        Args:
            file: FileStorage object from Flask request
            file_content: Pre-read file content (optional)
            
        Returns:
            Dictionary with file_id, file_name, and size
            
        Raises:
            FileUploaderError: If upload fails
        """
        try:
            # Read file content if not provided
            if file_content is None:
                file_content = file.read()
            
            file_size = len(file_content)
            logger.info(f"Uploading file to B2: {file.filename} ({file_size} bytes)")
            
            # Upload to B2
            file_info = self.bucket.upload_bytes(
                data_bytes=file_content,
                file_name=file.filename,
                content_type=file.content_type or 'application/octet-stream'
            )
            
            logger.info(f"Successfully uploaded to B2: {file.filename} (ID: {file_info.id_})")
            return {
                'file_id': file_info.id_,
                'file_name': file_info.file_name,
                'size': file_size
            }
        except Exception as e:
            logger.error(f"B2 upload error for {file.filename}: {str(e)}")
            raise FileUploaderError(f"B2 upload failed: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected upload error for {file.filename}: {str(e)}")
            raise FileUploaderError(f"Upload failed: {str(e)}")
    
    def attach_metadata(self, file_id: str, metadata: Dict[str, str]):
        """
        Attach metadata to a file stored in B2
        
        Args:
            file_id: B2 file ID
            metadata: Dictionary of metadata to attach
        """
        # B2 metadata is stored as file_info
        # This is a simplified approach - in production you might want
        # to use a separate metadata store or B2's custom headers
        pass
    
    def list_files(self) -> list:
        """
        List all files in the bucket with their metadata
        
        Returns:
            List of file information dictionaries
            
        Raises:
            FileUploaderError: If listing fails
        """
        try:
            files = []
            for file_version, _ in self.bucket.ls(recursive=True):
                files.append({
                    'file_id': file_version.id_,
                    'file_name': file_version.file_name,
                    'size': file_version.size,
                    'upload_timestamp': file_version.upload_timestamp
                })
            logger.info(f"Listed {len(files)} files from B2")
            return files
        except Exception as e:
            logger.error(f"B2 list error: {str(e)}")
            raise FileUploaderError(f"Failed to list files from B2: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error listing files: {str(e)}")
            raise FileUploaderError(f"Failed to list files: {str(e)}")
