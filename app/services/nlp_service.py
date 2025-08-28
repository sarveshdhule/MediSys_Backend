"""
NLP service for medical entity extraction and text processing.
"""
import spacy
import re
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

from app.utils.exceptions import NLPProcessingError

logger = logging.getLogger(__name__)

@dataclass
class MedicalEntity:
    """Represents an extracted medical entity."""
    text: str
    label: str
    start: int
    end: int
    confidence: float

class NLPService:
    """Medical NLP service for entity extraction and text processing."""
    
    def __init__(self):
        """Initialize NLP service with medical models."""
        try:
            # Try to load medical model, fallback to general English model
            try:
                self.nlp = spacy.load("en_core_med7_lg")
                logger.info("Loaded medical spaCy model")
            except OSError:
                self.nlp = spacy.load("en_core_web_sm")
                logger.warning("Medical model not found, using general English model")
                # Add custom medical patterns
                self._add_medical_patterns()
            
            # Medical dosage patterns
            self.dosage_patterns = [
                r'\d+\s*mg\b',
                r'\d+\s*g\b',
                r'\d+\s*ml\b',
                r'\d+\s*mg/\d+\s*ml\b',
                r'\d+\s*mg/\d+\s*mg\b',
                r'\d+\s*mcg\b',
                r'\d+\s*units?\b',
                r'\d+\s*iu\b',
                r'\d+\s*%\b'
            ]
            
            # Frequency patterns
            self.frequency_patterns = [
                r'once\s+daily\b',
                r'twice\s+daily\b',
                r'three\s+times?\s+daily\b',
                r'four\s+times?\s+daily\b',
                r'\d+\s+times?\s+daily\b',
                r'\d+\s+times?\s+a\s+day\b',
                r'every\s+\d+\s+hours?\b',
                r'every\s+morning\b',
                r'every\s+evening\b',
                r'as\s+needed\b',
                r'prn\b',
                r'bid\b',
                r'tid\b',
                r'qid\b',
                r'qd\b',
                r'od\b',
                r'bd\b'
            ]
            
            # Duration patterns
            self.duration_patterns = [
                r'for\s+\d+\s+days?\b',
                r'for\s+\d+\s+weeks?\b',
                r'for\s+\d+\s+months?\b',
                r'\d+\s+days?\b',
                r'\d+\s+weeks?\b',
                r'\d+\s+months?\b'
            ]
            
            logger.info("NLP service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize NLP service: {str(e)}")
            raise NLPProcessingError(f"NLP initialization failed: {str(e)}")
    
    def extract_medical_entities(self, text: str) -> List[MedicalEntity]:
        """
        Extract medical entities from prescription text.
        
        Args:
            text: Prescription text to analyze
            
        Returns:
            List of extracted medical entities
        """
        try:
            entities = []
            
            # Process text with spaCy
            doc = self.nlp(text)
            
            # Extract named entities
            for ent in doc.ents:
                if ent.label_ in ['DRUG', 'DOSAGE', 'FREQUENCY', 'DURATION', 'MEDICINE']:
                    entities.append(MedicalEntity(
                        text=ent.text,
                        label=ent.label_,
                        start=ent.start_char,
                        end=ent.end_char,
                        confidence=0.8  # Default confidence for spaCy entities
                    ))
            
            # Extract using pattern matching
            pattern_entities = self._extract_with_patterns(text)
            entities.extend(pattern_entities)
            
            # Remove duplicates and overlaps
            entities = self._deduplicate_entities(entities)
            
            logger.info(f"Extracted {len(entities)} medical entities")
            return entities
            
        except Exception as e:
            logger.error(f"Medical entity extraction failed: {str(e)}")
            raise NLPProcessingError(f"Entity extraction failed: {str(e)}")
    
    def extract_medications(self, text: str) -> List[Dict]:
        """
        Extract structured medication information.
        
        Args:
            text: Prescription text
            
        Returns:
            List of medication dictionaries with structured information
        """
        try:
            medications = []
            entities = self.extract_medical_entities(text)
            
            # Group entities by medication
            medication_groups = self._group_entities_by_medication(entities, text)
            
            for group in medication_groups:
                medication = {
                    'name': group.get('drug', ''),
                    'dosage': group.get('dosage', ''),
                    'frequency': group.get('frequency', ''),
                    'duration': group.get('duration', ''),
                    'confidence': self._calculate_group_confidence(group),
                    'raw_text': group.get('raw_text', '')
                }
                medications.append(medication)
            
            logger.info(f"Extracted {len(medications)} structured medications")
            return medications
            
        except Exception as e:
            logger.error(f"Medication extraction failed: {str(e)}")
            raise NLPProcessingError(f"Medication extraction failed: {str(e)}")
    
    def _add_medical_patterns(self):
        """Add custom medical patterns to spaCy pipeline."""
        from spacy.matcher import Matcher
        
        matcher = Matcher(self.nlp.vocab)
        
        # Drug name patterns
        drug_patterns = [
            [{"LOWER": {"REGEX": r"^[a-z]+mycin$"}},],  # Antibiotics ending in -mycin
            [{"LOWER": {"REGEX": r"^[a-z]+cillin$"}},], # Penicillins
            [{"LOWER": {"REGEX": r"^[a-z]+prazole$"}},], # Proton pump inhibitors
        ]
        
        matcher.add("DRUG", drug_patterns)
        
        # Add matcher to pipeline
        self.nlp.add_pipe("entity_ruler", before="ner")
    
    def _extract_with_patterns(self, text: str) -> List[MedicalEntity]:
        """Extract entities using regex patterns."""
        entities = []
        
        # Extract dosages
        for pattern in self.dosage_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append(MedicalEntity(
                    text=match.group(),
                    label='DOSAGE',
                    start=match.start(),
                    end=match.end(),
                    confidence=0.9
                ))
        
        # Extract frequencies
        for pattern in self.frequency_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append(MedicalEntity(
                    text=match.group(),
                    label='FREQUENCY',
                    start=match.start(),
                    end=match.end(),
                    confidence=0.85
                ))
        
        # Extract durations
        for pattern in self.duration_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                entities.append(MedicalEntity(
                    text=match.group(),
                    label='DURATION',
                    start=match.start(),
                    end=match.end(),
                    confidence=0.8
                ))
        
        return entities
    
    def _deduplicate_entities(self, entities: List[MedicalEntity]) -> List[MedicalEntity]:
        """Remove duplicate and overlapping entities."""
        # Sort entities by start position
        entities.sort(key=lambda x: x.start)
        
        deduplicated = []
        for entity in entities:
            # Check for overlap with existing entities
            overlapping = False
            for existing in deduplicated:
                if (entity.start <= existing.end and entity.end >= existing.start):
                    # Keep entity with higher confidence
                    if entity.confidence > existing.confidence:
                        deduplicated.remove(existing)
                    else:
                        overlapping = True
                    break
            
            if not overlapping:
                deduplicated.append(entity)
        
        return deduplicated
    
    def _group_entities_by_medication(self, entities: List[MedicalEntity], text: str) -> List[Dict]:
        """Group entities into medication structures."""
        medications = []
        
        # Simple grouping logic - can be enhanced with more sophisticated NLP
        drug_entities = [e for e in entities if e.label == 'DRUG']
        
        for drug in drug_entities:
            medication_group = {'drug': drug.text}
            
            # Find nearest dosage, frequency, and duration
            drug_position = drug.start
            
            # Find closest entities within reasonable distance
            for entity in entities:
                distance = abs(entity.start - drug_position)
                if distance < 100:  # Within 100 characters
                    if entity.label == 'DOSAGE' and 'dosage' not in medication_group:
                        medication_group['dosage'] = entity.text
                    elif entity.label == 'FREQUENCY' and 'frequency' not in medication_group:
                        medication_group['frequency'] = entity.text
                    elif entity.label == 'DURATION' and 'duration' not in medication_group:
                        medication_group['duration'] = entity.text
            
            # Extract surrounding context
            start_context = max(0, drug.start - 50)
            end_context = min(len(text), drug.end + 50)
            medication_group['raw_text'] = text[start_context:end_context]
            
            medications.append(medication_group)
        
        return medications
    
    def _calculate_group_confidence(self, group: Dict) -> float:
        """Calculate confidence score for medication group."""
        base_confidence = 0.7 if group.get('drug') else 0.3
        
        # Boost confidence based on extracted information
        if group.get('dosage'):
            base_confidence += 0.1
        if group.get('frequency'):
            base_confidence += 0.1
        if group.get('duration'):
            base_confidence += 0.05
        
        return min(base_confidence, 1.0)
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize extracted text."""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters that don't add value
        text = re.sub(r'[^\w\s\-\.\,\:\;\(\)\[\]\/]', '', text)
        
        # Normalize common OCR errors
        text = text.replace('0', 'O')  # Common OCR confusion
        text = text.replace('1', 'I')  # Common OCR confusion
        
        return text.strip()
