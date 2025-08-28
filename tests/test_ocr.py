"""
Tests for OCR service.
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
import tempfile
import os

from app.services.ocr_service import OCRService
from app.utils.exceptions import OCRProcessingError

class TestOCRService:
    """Test cases for OCR service."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.ocr_service = OCRService()
    
    @patch('app.services.ocr_service.easyocr.Reader')
    def test_ocr_service_initialization(self, mock_reader):
        """Test OCR service initialization."""
        mock_reader.return_value = Mock()
        service = OCRService()
        assert service is not None
        mock_reader.assert_called_once_with(['en'], gpu=False)
    
    def test_extract_text_with_valid_image(self):
        """Test text extraction with valid image."""
        # Create a temporary test image
        test_image = np.ones((100, 100, 3), dtype=np.uint8) * 255
        
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp_file:
            import cv2
            cv2.imwrite(tmp_file.name, test_image)
            
            # Mock OCR methods
            with patch.object(self.ocr_service, '_extract_with_easyocr') as mock_easy, \
                 patch.object(self.ocr_service, '_extract_with_tesseract') as mock_tess, \
                 patch.object(self.ocr_service.preprocessor, 'enhance_image') as mock_preprocess:
                
                mock_preprocess.return_value = test_image
                mock_easy.return_value = {'text': 'Test text', 'confidence': 0.9, 'method': 'easyocr',
