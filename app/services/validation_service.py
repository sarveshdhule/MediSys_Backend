"""
Validation service for prescription data validation and drug matching.
"""
import logging
from typing import List, Dict, Tuple, Optional
from rapidfuzz import fuzz, process
from dataclasses import dataclass

from app.models.drug import Drug
from app import db
from app.utils.exceptions import ValidationError

logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    """Represents validation result for a medication."""
    is_valid: bool
    confidence: float
    matched_drug_id: Optional[int]
    matched_drug_name: str
    suggestions: List[str]
    warnings: List[str]

class ValidationService:
    """Service for validating extracted prescription data."""
    
    def __init__(self):
        """Initialize validation service."""
        self.min_confidence_threshold = 75
        self.suggestion_threshold = 60
        self._load_drug_database()
        logger.info("Validation service initialized")
    
    def _load_drug_database(self):
        """Load drug names from database for validation."""
        try:
            drugs = Drug.query.all()
            self.drug_names = []
            self.drug_mapping = {}
            
            for drug in drugs:
                self.drug_names.append(drug.name)
                self.drug_mapping[drug.name.lower()] = drug.id
                
                # Add generic name if available
                if drug.generic_name:
                    self.drug_names.append(drug.generic_name)
                    self.drug_mapping[drug.generic_name.lower()] = drug.id
                
                # Add brand names if available
                if drug.brand_names:
                    import json
                    try:
                        brand_names = json.loads(drug.brand_names)
                        for brand in brand_names:
                            self.drug_names.append(brand)
                            self.drug_mapping[brand.lower()] = drug.id
                    except json.JSONDecodeError:
                        pass
            
            logger.info(f"Loaded {len(self.drug_names)} drug names for validation")
            
        except Exception as e:
            logger.error(f"Failed to load drug database: {str(e)}")
            # Initialize with empty lists as fallback
            self.drug_names = []
            self.drug_mapping = {}
    
    def validate_medication(self, medication_name: str) -> ValidationResult:
        """
        Validate a single medication name against drug database.
        
        Args:
            medication_name: Name of medication to validate
            
        Returns:
            ValidationResult with validation details
        """
        try:
            if not medication_name or not medication_name.strip():
                return ValidationResult(
                    is_valid=False,
                    confidence=0.0,
                    matched_drug_id=None,
                    matched_drug_name="",
                    suggestions=[],
                    warnings=["Empty medication name"]
                )
            
            cleaned_name = self._clean_medication_name(medication_name)
            
            # Exact match check
            if cleaned_name.lower() in self.drug_mapping:
                return ValidationResult(
                    is_valid=True,
                    confidence=100.0,
                    matched_drug_id=self.drug_mapping[cleaned_name.lower()],
                    matched_drug_name=cleaned_name,
                    suggestions=[],
                    warnings=[]
                )
            
            # Fuzzy matching
            if self.drug_names:
                match_result = process.extractOne(
                    cleaned_name,
                    self.drug_names,
                    scorer=fuzz.token_sort_ratio
                )
                
                if match_result:
                    best_match, confidence, _ = match_result
                    
                    # Get suggestions for uncertain matches
                    suggestions = []
                    if confidence < self.min_confidence_threshold:
                        suggestion_results = process.extract(
                            cleaned_name,
                            self.drug_names,
                            scorer=fuzz.partial_ratio,
                            limit=3
                        )
                        suggestions = [result[0] for result in suggestion_results 
                                     if result[1] >= self.suggestion_threshold]
                    
                    # Generate warnings
                    warnings = []
                    if confidence < self.min_confidence_threshold:
                        warnings.append(f"Low confidence match: {confidence}%")
                    if confidence < 50:
                        warnings.append("Medication name may be incorrect")
                    
                    return ValidationResult(
                        is_valid=confidence >= self.min_confidence_threshold,
                        confidence=float(confidence),
                        matched_drug_id=self.drug_mapping.get(best_match.lower()),
                        matched_drug_name=best_match,
                        suggestions=suggestions,
                        warnings=warnings
                    )
            
            # No match found
            return ValidationResult(
                is_valid=False,
                confidence=0.0,
                matched_drug_id=None,
                matched_drug_name="",
                suggestions=[],
                warnings=["Medication not found in database"]
            )
            
        except Exception as e:
            logger.error(f"Medication validation failed for '{medication_name}': {str(e)}")
            raise ValidationError(f"Validation failed: {str(e)}")
    
    def validate_prescription(self, medications: List[Dict]) -> List[Dict]:
        """
        Validate a complete prescription with multiple medications.
        
        Args:
            medications: List of medication dictionaries
            
        Returns:
            List of medications with validation results
        """
        try:
            validated_medications = []
            
            for medication in medications:
                med_name = medication.get('name', '')
                validation_result = self.validate_medication(med_name)
                
                # Add validation information to medication
                validated_med = medication.copy()
                validated_med.update({
                    'validation_result': validation_result.__dict__,
                    'is_validated': validation_result.is_valid,
                    'validation_confidence': validation_result.confidence,
                    'matched_drug_id': validation_result.matched_drug_id,
                    'warnings': validation_result.warnings,
                    'suggestions': validation_result.suggestions
                })
                
                validated_medications.append(validated_med)
            
            # Check for drug interactions
            validated_medications = self._check_drug_interactions(validated_medications)
            
            logger.info(f"Validated prescription with {len(validated_medications)} medications")
            return validated_medications
            
        except Exception as e:
            logger.error(f"Prescription validation failed: {str(e)}")
            raise ValidationError(f"Prescription validation failed: {str(e)}")
    
    def _clean_medication_name(self, name: str) -> str:
        """Clean and normalize medication name."""
        import re
        
        # Remove extra whitespace
        name = re.sub(r'\s+', ' ', name.strip())
        
        # Remove dosage information from name
        name = re.sub(r'\d+\s*(mg|g|ml|mcg|units?|iu|%)\b', '', name, flags=re.IGNORECASE)
        
        # Remove common prefixes/suffixes
        name = re.sub(r'\b(tab|tablet|cap|capsule|syrup|injection)\b', '', name, flags=re.IGNORECASE)
        
        # Remove special characters
        name = re.sub(r'[^\w\s-]', '', name)
        
        return name.strip()
    
    def _check_drug_interactions(self, medications: List[Dict]) -> List[Dict]:
        """
        Check for potential drug interactions.
        
        Args:
            medications: List of validated medications
            
        Returns:
            Medications with interaction warnings
        """
        try:
            # Get validated drug IDs
            drug_ids = [med.get('matched_drug_id') for med in medications 
                       if med.get('matched_drug_id')]
            
            if len(drug_ids) < 2:
                return medications  # No interactions possible with less than 2 drugs
            
            # Query for drug interactions (simplified)
            interaction_warnings = []
            
            # This is a simplified implementation
            # In a real system, you would have a comprehensive drug interaction database
            known_interactions = {
                # Example interactions (drug_id pairs)
                # (1, 2): "May increase risk of bleeding",
                # (3, 4): "May reduce effectiveness of both medications"
            }
            
            for i, drug_id1 in enumerate(drug_ids):
                for drug_id2 in drug_ids[i+1:]:
                    if drug_id1 and drug_id2:
                        interaction_key = tuple(sorted([drug_id1, drug_id2]))
                        if interaction_key in known_interactions:
                            interaction_warnings.append({
                                'drug_ids': interaction_key,
                                'warning': known_interactions[interaction_key],
                                'severity': 'moderate'  # Could be 'mild', 'moderate', 'severe'
                            })
            
            # Add interaction warnings to medications
            for medication in medications:
                medication['interaction_warnings'] = []
                drug_id = medication.get('matched_drug_id')
                if drug_id:
                    for warning in interaction_warnings:
                        if drug_id in warning['drug_ids']:
                            medication['interaction_warnings'].append(warning)
            
            if interaction_warnings:
                logger.warning(f"Found {len(interaction_warnings)} potential drug interactions")
            
            return medications
            
        except Exception as e:
            logger.error(f"Drug interaction check failed: {str(e)}")
            # Return medications without interaction data if check fails
            return medications
    
    def validate_dosage(self, dosage: str, medication_name: str) -> Dict:
        """
        Validate dosage information.
        
        Args:
            dosage: Dosage string to validate
            medication_name: Associated medication name
            
        Returns:
            Dictionary with validation results
        """
        try:
            import re
            
            warnings = []
            is_valid = True
            
            if not dosage or not dosage.strip():
                return {
                    'is_valid': False,
                    'warnings': ['No dosage information provided'],
                    'normalized_dosage': ''
                }
            
            # Extract numeric value and unit
            dosage_pattern = r'(\d+(?:\.\d+)?)\s*(mg|g|ml|mcg|units?|iu|%)'
            match = re.search(dosage_pattern, dosage.lower())
            
            if not match:
                warnings.append('Could not parse dosage format')
                is_valid = False
            else:
                value, unit = match.groups()
                value = float(value)
                
                # Basic dosage validation rules
                if unit in ['mg', 'mcg'] and value > 10000:
                    warnings.append('Unusually high dosage - please verify')
                elif unit == 'g' and value > 10:
                    warnings.append('High dosage in grams - please verify')
                elif value <= 0:
                    warnings.append('Invalid dosage value')
                    is_valid = False
            
            return {
                'is_valid': is_valid,
                'warnings': warnings,
                'normalized_dosage': dosage.strip()
            }
            
        except Exception as e:
            logger.error(f"Dosage validation failed: {str(e)}")
            return {
                'is_valid': False,
                'warnings': [f'Dosage validation error: {str(e)}'],
                'normalized_dosage': dosage
            }
