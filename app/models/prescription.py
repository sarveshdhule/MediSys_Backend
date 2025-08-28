"""
Prescription model for MediSys application.
"""
from datetime import datetime
from app import db

class Prescription(db.Model):
    """Prescription model for storing OCR results and validation."""
    
    __tablename__ = 'prescriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    ocr_confidence = db.Column(db.Float, default=0.0)
    processing_status = db.Column(db.Enum('pending', 'processing', 'completed', 'failed', 
                                        name='processing_status'), default='pending')
    validation_status = db.Column(db.Enum('not_validated', 'validated', 'needs_review', 
                                        name='validation_status'), default='not_validated')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    medications = db.relationship('ExtractedMedication', backref='prescription', 
                                lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        """Convert prescription to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'original_filename': self.original_filename,
            'extracted_text': self.extracted_text,
            'ocr_confidence': self.ocr_confidence,
            'processing_status': self.processing_status,
            'validation_status': self.validation_status,
            'medications': [med.to_dict() for med in self.medications],
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class ExtractedMedication(db.Model):
    """Extracted medication information from prescriptions."""
    
    __tablename__ = 'extracted_medications'
    
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.Integer, db.ForeignKey('prescriptions.id'), nullable=False)
    medication_name = db.Column(db.String(200), nullable=False)
    dosage = db.Column(db.String(100), nullable=True)
    frequency = db.Column(db.String(100), nullable=True)
    duration = db.Column(db.String(100), nullable=True)
    confidence_score = db.Column(db.Float, default=0.0)
    validation_status = db.Column(db.Enum('valid', 'invalid', 'uncertain', 
                                        name='med_validation_status'), default='uncertain')
    matched_drug_id = db.Column(db.Integer, db.ForeignKey('drugs.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        """Convert extracted medication to dictionary."""
        return {
            'id': self.id,
            'medication_name': self.medication_name,
            'dosage': self.dosage,
            'frequency': self.frequency,
            'duration': self.duration,
            'confidence_score': self.confidence_score,
            'validation_status': self.validation_status,
            'matched_drug_id': self.matched_drug_id,
            'created_at': self.created_at.isoformat()
        }
