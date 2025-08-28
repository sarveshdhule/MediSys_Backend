"""
Image preprocessing service for OCR enhancement.
"""
import cv2
import numpy as np
from PIL import Image, ImageEnhance
import logging
from typing import Tuple, Optional

from app.utils.exceptions import PreprocessingError

logger = logging.getLogger(__name__)

class ImagePreprocessor:
    """Image preprocessing for OCR optimization."""
    
    def __init__(self):
        """Initialize preprocessor with default parameters."""
        self.target_dpi = 300
        self.min_width = 1000
        self.min_height = 1000
    
    def enhance_image(self, image_path: str) -> np.ndarray:
        """
        Apply comprehensive image enhancement for OCR.
        
        Args:
            image_path: Path to input image
            
        Returns:
            Enhanced image as numpy array
        """
        try:
            # Load image
            image = cv2.imread(image_path)
            if image is None:
                raise PreprocessingError(f"Could not load image: {image_path}")
            
            # Apply enhancement pipeline
            enhanced = self._resize_image(image)
            enhanced = self._convert_to_grayscale(enhanced)
            enhanced = self._deskew_image(enhanced)
            enhanced = self._denoise_image(enhanced)
            enhanced = self._enhance_contrast(enhanced)
            enhanced = self._apply_threshold(enhanced)
            enhanced = self._morphological_operations(enhanced)
            
            logger.info(f"Image preprocessing completed for {image_path}")
            return enhanced
            
        except Exception as e:
            logger.error(f"Image preprocessing failed: {str(e)}")
            raise PreprocessingError(f"Preprocessing failed: {str(e)}")
    
    def _resize_image(self, image: np.ndarray) -> np.ndarray:
        """Resize image to optimal dimensions for OCR."""
        height, width = image.shape[:2]
        
        # Calculate scaling factor
        if width < self.min_width or height < self.min_height:
            scale_factor = max(self.min_width / width, self.min_height / height)
            new_width = int(width * scale_factor)
            new_height = int(height * scale_factor)
            
            # Use INTER_CUBIC for upscaling
            image = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
        
        return image
    
    def _convert_to_grayscale(self, image: np.ndarray) -> np.ndarray:
        """Convert image to grayscale if needed."""
        if len(image.shape) == 3:
            return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        return image
    
    def _deskew_image(self, image: np.ndarray) -> np.ndarray:
        """Correct image skew using Hough line transform."""
        try:
            # Edge detection
            edges = cv2.Canny(image, 50, 150, apertureSize=3)
            
            # Hough line detection
            lines = cv2.HoughLines(edges, 1, np.pi/180, threshold=100)
            
            if lines is not None:
                angles = []
                for rho, theta in lines[:, 0]:
                    angle = theta * 180 / np.pi - 90
                    if abs(angle) < 45:  # Only consider reasonable angles
                        angles.append(angle)
                
                if angles:
                    # Calculate median angle for robust estimation
                    median_angle = np.median(angles)
                    
                    # Rotate image to correct skew
                    if abs(median_angle) > 0.5:  # Only rotate if significant skew
                        center = tuple(np.array(image.shape[1::-1]) / 2)
                        rotation_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
                        image = cv2.warpAffine(image, rotation_matrix, image.shape[1::-1],
                                             flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            
            return image
            
        except Exception as e:
            logger.warning(f"Deskewing failed, using original image: {str(e)}")
            return image
    
    def _denoise_image(self, image: np.ndarray) -> np.ndarray:
        """Apply noise reduction filters."""
        # Gaussian blur for noise reduction
        denoised = cv2.GaussianBlur(image, (3, 3), 0)
        
        # Non-local means denoising for better results
        denoised = cv2.fastNlMeansDenoising(denoised, None, 10, 7, 21)
        
        return denoised
    
    def _enhance_contrast(self, image: np.ndarray) -> np.ndarray:
        """Enhance image contrast using CLAHE."""
        # Adaptive histogram equalization
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(image)
        
        return enhanced
    
    def _apply_threshold(self, image: np.ndarray) -> np.ndarray:
        """Apply adaptive thresholding for better text separation."""
        # Otsu's thresholding
        _, binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Adaptive threshold as backup
        adaptive = cv2.adaptiveThreshold(image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY, 11, 2)
        
        # Combine both methods
        combined = cv2.bitwise_and(binary, adaptive)
        
        return combined
    
    def _morphological_operations(self, image: np.ndarray) -> np.ndarray:
        """Apply morphological operations to clean up the image."""
        # Define kernels
        kernel_small = np.ones((2, 2), np.uint8)
        kernel_medium = np.ones((3, 3), np.uint8)
        
        # Remove small noise
        cleaned = cv2.morphologyEx(image, cv2.MORPH_OPEN, kernel_small)
        
        # Close gaps in characters
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel_medium)
        
        return cleaned
    
    def validate_image(self, image_path: str) -> Tuple[bool, str]:
        """
        Validate image for OCR processing.
        
        Args:
            image_path: Path to image file
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Check if file exists and is readable
            image = cv2.imread(image_path)
            if image is None:
                return False, "Could not read image file"
            
            # Check image dimensions
            height, width = image.shape[:2]
            if width < 100 or height < 100:
                return False, "Image dimensions too small for OCR"
            
            # Check if image is mostly blank
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
            non_white_pixels = np.sum(gray < 240)
            total_pixels = gray.shape[0] * gray.shape[1]
            
            if non_white_pixels / total_pixels < 0.01:
                return False, "Image appears to be mostly blank"
            
            return True, "Image validation successful"
            
        except Exception as e:
            return False, f"Image validation failed: {str(e)}"
