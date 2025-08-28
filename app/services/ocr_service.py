"""
OCR service for prescription text extraction.
"""
import cv2
import numpy as np
import easyocr
import pytesseract
from PIL import Image
from typing import Dict, List, Tuple, Optional
import logging
from difflib import SequenceMatcher

from app.services.preprocessing import ImagePreprocessor
from app.utils.exceptions import OCRProcessingError

logger = logging.getLogger(__name__)

class OCRService:
    """Hybrid OCR service using EasyOCR and Tesseract."""
    
    def __init__(self):
        """Initialize OCR readers."""
        try:
            self.easyocr_reader = easyocr.Reader(['en'], gpu=False)
            self.preprocessor = ImagePreprocessor()
            logger.info("OCR service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize OCR service: {str(e)}")
            raise OCRProcessingError(f"OCR initialization failed: {str(e)}")
    
    def extract_text(self, image_path: str) -> Dict:
        """
        Extract text from image using hybrid OCR approach.
        
        Args:
            image_path: Path to the prescription image
            
        Returns:
            Dictionary containing extracted text and confidence scores
        """
        try:
            # Preprocess image
            processed_image = self.preprocessor.enhance_image(image_path)
            
            # Extract text using both OCR engines
            easyocr_result = self._extract_with_easyocr(processed_image)
            tesseract_result = self._extract_with_tesseract(processed_image)
            
            # Combine and reconcile results
            final_result = self._reconcile_ocr_results(easyocr_result, tesseract_result)
            
            logger.info(f"OCR extraction completed for {image_path}")
            return final_result
            
        except Exception as e:
            logger.error(f"OCR extraction failed for {image_path}: {str(e)}")
            raise OCRProcessingError(f"Text extraction failed: {str(e)}")
    
    def _extract_with_easyocr(self, image: np.ndarray) -> Dict:
        """Extract text using EasyOCR."""
        try:
            results = self.easyocr_reader.readtext(image)
            
            extracted_text = []
            total_confidence = 0
            
            for (bbox, text, confidence) in results:
                if confidence > 0.3:  # Filter low-confidence results
                    extracted_text.append(text)
                    total_confidence += confidence
            
            final_text = ' '.join(extracted_text)
            avg_confidence = total_confidence / len(results) if results else 0
            
            return {
                'text': final_text,
                'confidence': avg_confidence,
                'method': 'easyocr',
                'word_count': len(extracted_text)
            }
            
        except Exception as e:
            logger.error(f"EasyOCR extraction failed: {str(e)}")
            return {'text': '', 'confidence': 0, 'method': 'easyocr', 'word_count': 0}
    
    def _extract_with_tesseract(self, image: np.ndarray) -> Dict:
        """Extract text using Tesseract OCR."""
        try:
            # Convert numpy array to PIL Image for Tesseract
            pil_image = Image.fromarray(image)
            
            # Extract text with confidence data
            data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)
            
            extracted_words = []
            confidences = []
            
            for i, word in enumerate(data['text']):
                if int(data['conf'][i]) > 30:  # Filter low-confidence words
                    cleaned_word = word.strip()
                    if cleaned_word:
                        extracted_words.append(cleaned_word)
                        confidences.append(int(data['conf'][i]))
            
            final_text = ' '.join(extracted_words)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            return {
                'text': final_text,
                'confidence': avg_confidence / 100,  # Normalize to 0-1
                'method': 'tesseract',
                'word_count': len(extracted_words)
            }
            
        except Exception as e:
            logger.error(f"Tesseract extraction failed: {str(e)}")
            return {'text': '', 'confidence': 0, 'method': 'tesseract', 'word_count': 0}
    
    def _reconcile_ocr_results(self, easyocr_result: Dict, tesseract_result: Dict) -> Dict:
        """
        Reconcile results from both OCR engines.
        
        Args:
            easyocr_result: Results from EasyOCR
            tesseract_result: Results from Tesseract
            
        Returns:
            Combined and reconciled OCR results
        """
        easyocr_text = easyocr_result['text']
        tesseract_text = tesseract_result['text']
        
        # Calculate similarity between results
        similarity = SequenceMatcher(None, easyocr_text, tesseract_text).ratio()
        
        if similarity > 0.8:
            # High similarity - choose result with higher confidence
            if easyocr_result['confidence'] >= tesseract_result['confidence']:
                final_result = easyocr_result.copy()
            else:
                final_result = tesseract_result.copy()
            
            final_result['reconciliation_method'] = 'high_similarity'
            final_result['similarity_score'] = similarity
            
        elif easyocr_result['confidence'] > 0.7 or tesseract_result['confidence'] > 0.7:
            # Moderate similarity - choose higher confidence result
            if easyocr_result['confidence'] >= tesseract_result['confidence']:
                final_result = easyocr_result.copy()
            else:
                final_result = tesseract_result.copy()
            
            final_result['reconciliation_method'] = 'confidence_based'
            final_result['similarity_score'] = similarity
            
        else:
            # Low similarity and confidence - combine results
            combined_text = f"{easyocr_text}\n---\n{tesseract_text}"
            avg_confidence = (easyocr_result['confidence'] + tesseract_result['confidence']) / 2
            
            final_result = {
                'text': combined_text,
                'confidence': avg_confidence,
                'method': 'hybrid',
                'word_count': easyocr_result['word_count'] + tesseract_result['word_count'],
                'reconciliation_method': 'combined',
                'similarity_score': similarity
            }
        
        # Add individual results for reference
        final_result['easyocr_result'] = easyocr_result
        final_result['tesseract_result'] = tesseract_result
        
        return final_result
