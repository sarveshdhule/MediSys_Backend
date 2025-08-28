"""
Security utilities for MediSys application.
"""
import re
import os
import hashlib
from typing import Dict, List
from werkzeug.utils import secure_filename
import logging

logger = logging.getLogger(__name__)

# Allowed file extensions for uploads
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff', 'pdf'}

# Maximum file size (16MB)
MAX_FILE_SIZE = 16 * 1024 * 1024

def validate_email(email: str) -> bool:
    """
    Validate email format.
    
    Args:
        email: Email address to validate
        
    Returns:
        True if email is valid, False otherwise
    """
    if not email or not isinstance(email, str):
        return False
    
    # Basic email regex pattern
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(pattern, email):
        return False
    
    # Check for reasonable length
    if len(email) > 254:
        return False
    
    return True

def validate_password(password: str) -> Dict:
    """
    Validate password strength.
    
    Args:
        password: Password to validate
        
    Returns:
        Dictionary with validation results
    """
    errors = []
    
    if not password or not isinstance(password, str):
        return {'is_valid': False, 'errors': ['Password is required']}
    
    # Minimum length
    if len(password) < 8:
        errors.append('Password must be at least 8 characters long')
    
    # Maximum length
    if len(password) > 128:
        errors.append('Password must be less than 128 characters')
    
    # Contains uppercase letter
    if not re.search(r'[A-Z]', password):
        errors.append('Password must contain at least one uppercase letter')
    
    # Contains lowercase letter
    if not re.search(r'[a-z]', password):
        errors.append('Password must contain at least one lowercase letter')
    
    # Contains digit
    if not re.search(r'\d', password):
        errors.append('Password must contain at least one digit')
    
    # Contains special character
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append('Password must contain at least one special character')
    
    # Check for common passwords
    common_passwords = [
        'password', '12345678', 'qwerty', 'abc123', 'password123',
        'admin', 'letmein', 'welcome', 'monkey', '1234567890'
    ]
    
    if password.lower() in common_passwords:
        errors.append('Password is too common')
    
    return {
        'is_valid': len(errors) == 0,
        'errors': errors
    }

def allowed_file(filename: str) -> bool:
    """
    Check if file extension is allowed.
    
    Args:
        filename: Name of the file
        
    Returns:
        True if file extension is allowed, False otherwise
    """
    if not filename:
        return False
    
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def secure_file_upload(file, upload_folder: str) -> Dict:
    """
    Securely handle file upload.
    
    Args:
        file: Uploaded file object
        upload_folder: Directory to save the file
        
    Returns:
        Dictionary with upload results
    """
    try:
        # Validate file
        if not file or not file.filename:
            return {'success': False, 'error': 'No file provided'}
        
        if not allowed_file(file.filename):
            return {'success': False, 'error': 'File type not allowed'}
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > MAX_FILE_SIZE:
            return {'success': False, 'error': 'File size too large'}
        
        if file_size == 0:
            return {'success': False, 'error': 'File is empty'}
        
        # Generate secure filename
        filename = secure_filename(file.filename)
        
        # Add timestamp to prevent conflicts
        import time
        timestamp = str(int(time.time()))
        name, ext = os.path.splitext(filename)
        secure_name = f"{name}_{timestamp}{ext}"
        
        # Ensure upload directory exists
        os.makedirs(upload_folder, exist_ok=True)
        
        file_path = os.path.join(upload_folder, secure_name)
        
        # Save file
        file.save(file_path)
        
        # Calculate file hash for integrity
        file_hash = calculate_file_hash(file_path)
        
        return {
            'success': True,
            'filename': secure_name,
            'file_path': file_path,
            'file_size': file_size,
            'file_hash': file_hash
        }
        
    except Exception as e:
        logger.error(f"File upload failed: {str(e)}")
        return {'success': False, 'error': f'Upload failed: {str(e)}'}

def calculate_file_hash(file_path: str) -> str:
    """
    Calculate SHA-256 hash of a file.
    
    Args:
        file_path: Path to the file
        
    Returns:
        Hexadecimal hash string
    """
    try:
        hash_sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    except Exception as e:
        logger.error(f"Hash calculation failed: {str(e)}")
        return ""

def sanitize_input(input_string: str, max_length: int = 1000) -> str:
    """
    Sanitize user input to prevent XSS and other attacks.
    
    Args:
        input_string: String to sanitize
        max_length: Maximum allowed length
        
    Returns:
        Sanitized string
    """
    if not input_string or not isinstance(input_string, str):
        return ""
    
    # Truncate to max length
    sanitized = input_string[:max_length]
    
    # Remove null bytes
    sanitized = sanitized.replace('\x00', '')
    
    # Remove or escape dangerous characters
    dangerous_chars = ['<', '>', '"', "'", '&']
    for char in dangerous_chars:
        if char == '<':
            sanitized = sanitized.replace(char, '&lt;')
        elif char == '>':
            sanitized = sanitized.replace(char, '&gt;')
        elif char == '"':
            sanitized = sanitized.replace(char, '&quot;')
        elif char == "'":
            sanitized = sanitized.replace(char, '&#x27;')
        elif char == '&':
            sanitized = sanitized.replace(char, '&amp;')
    
    return sanitized.strip()

def check_rate_limit(user_id: int, action: str, limit: int = 10, window: int = 3600) -> bool:
    """
    Simple rate limiting check.
    
    Args:
        user_id: ID of the user
        action: Action being performed
        limit: Maximum number of actions allowed
        window: Time window in seconds
        
    Returns:
        True if action is allowed, False if rate limited
    """
    # This is a simplified implementation
    # In production, use Redis for distributed rate limiting
    import time
    from collections import defaultdict
    
    # In-memory storage (not suitable for production)
    if not hasattr(check_rate_limit, 'storage'):
        check_rate_limit.storage = defaultdict(list)
    
    key = f"{user_id}:{action}"
    current_time = time.time()
    
    # Clean old entries
    check_rate_limit.storage[key] = [
        timestamp for timestamp in check_rate_limit.storage[key]
        if current_time - timestamp < window
    ]
    
    # Check if limit exceeded
    if len(check_rate_limit.storage[key]) >= limit:
        return False
    
    # Record current action
    check_rate_limit.storage[key].append(current_time)
    return True

def generate_api_key() -> str:
    """
    Generate a secure API key.
    
    Returns:
        32-character hexadecimal API key
    """
    import secrets
    return secrets.token_hex(16)

def mask_sensitive_data(data: str, mask_char: str = '*', visible_chars: int = 4) -> str:
    """
    Mask sensitive data for logging.
    
    Args:
        data: Sensitive data to mask
        mask_char: Character to use for masking
        visible_chars: Number of characters to leave visible at the end
        
    Returns:
        Masked string
    """
    if not data or len(data) <= visible_chars:
        return mask_char * len(data) if data else ""
    
    masked_length = len(data) - visible_chars
    return mask_char * masked_length + data[-visible_chars:]
