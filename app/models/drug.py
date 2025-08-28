"""
Drug information model for MediSys application.
"""
from datetime import datetime
from app import db

class Drug(db.Model):
    """Drug information database model."""
    
    __tablename__ = 'drugs'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    generic_name = db.Column(db.String(200), nullable=True)
    brand_names = db.Column(db.Text, nullable=True)  # JSON array of brand names
    drug_class = db.Column(db.String(100), nullable=True)
    indication = db.Column(db.Text, nullable=True)
    dosage_forms = db.Column(db.Text, nullable=True)  # JSON array
    side_effects = db.Column(db.Text, nullable=True)
    contraindications = db.Column(db.Text, nullable=True)
    interactions = db.Column(db.Text, nullable=True)
    pregnancy_category = db.Column(db.String(10), nullable=True)
    price_range = db.Column(db.String(50), nullable=True)
    availability = db.Column(db.Enum('available', 'limited', 'unavailable', 
                                   name='drug_availability'), default='available')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    alternatives = db.relationship('DrugAlternative', foreign_keys='DrugAlternative.drug_id',
                                 backref='original_drug', lazy=True)
    
    def to_dict(self):
        """Convert drug to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'name': self.name,
            'generic_name': self.generic_name,
            'brand_names': self.brand_names,
            'drug_class': self.drug_class,
            'indication': self.indication,
            'dosage_forms': self.dosage_forms,
            'side_effects': self.side_effects,
            'contraindications': self.contraindications,
            'interactions': self.interactions,
            'pregnancy_category': self.pregnancy_category,
            'price_range': self.price_range,
            'availability': self.availability,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class DrugAlternative(db.Model):
    """Drug alternatives mapping."""
    
    __tablename__ = 'drug_alternatives'
    
    id = db.Column(db.Integer, primary_key=True)
    drug_id = db.Column(db.Integer, db.ForeignKey('drugs.id'), nullable=False)
    alternative_drug_id = db.Column(db.Integer, db.ForeignKey('drugs.id'), nullable=False)
    similarity_score = db.Column(db.Float, default=0.0)
    alternative_type = db.Column(db.Enum('generic', 'therapeutic', 'cost_effective', 
                                       name='alternative_type'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    alternative_drug = db.relationship('Drug', foreign_keys=[alternative_drug_id])
    
    def to_dict(self):
        """Convert drug alternative to dictionary."""
        return {
            'id': self.id,
            'drug_id': self.drug_id,
            'alternative_drug_id': self.alternative_drug_id,
            'alternative_drug': self.alternative_drug.to_dict() if self.alternative_drug else None,
            'similarity_score': self.similarity_score,
            'alternative_type': self.alternative_type,
            'created_at': self.created_at.isoformat()
        }
