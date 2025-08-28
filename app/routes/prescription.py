"""
Prescription routes for MediSys API.
"""
import os
import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
import logging

from app import db
from app.models.prescription import Prescription, ExtractedMedication
from app.models.user import User
from app.services.ocr_service import OCRService
from app.services.nlp_service import NLPService
from app.services.validation_service import ValidationService
from app.utils.exceptions import OCRProcessingError, NLPProcessingError, ValidationError
from app.utils.security import allowed_file, secure_file_upload

logger = logging.getLogger(__name__)
prescription_bp = Blueprint('prescription', __name__)

# Initialize services
ocr_service = OCRService()
nlp_service = NLPService()
validation_service = ValidationService()

@prescription_bp.route('/upload', methods=['POST'])
@jwt_required()
def upload_prescription():
    """
    Upload and process a prescription image.
    
    Returns:
        JSON response with processing results
    """
    try:
        user_id = get_jwt_identity()
        
        # Check if file is in request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Validate file
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400
        
        # Secure file upload
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        
        upload_folder = current_app.config['UPLOAD_FOLDER']
        os.makedirs(upload_folder, exist_ok=True)
        
        file_path = os.path.join(upload_folder, unique_filename)
        file.save(file_path)
        
        # Create prescription record
        prescription = Prescription(
            user_id=user_id,
            original_filename=filename,
            file_path=file_path,
            processing_status='pending'
        )
        
        db.session.add(prescription)
        db.session.commit()
        
        # Start processing (in a real system, this would be asynchronous)
        try:
            prescription.processing_status = 'processing'
            db.session.commit()
            
            # OCR processing
            ocr_result = ocr_service.extract_text(file_path)
            prescription.extracted_text = ocr_result['text']
            prescription.ocr_confidence = ocr_result['confidence']
            
            # NLP processing
            medications = nlp_service.extract_medications(ocr_result['text'])
            
            # Validation
            validated_medications = validation_service.validate_prescription(medications)
            
            # Save extracted medications
            for med_data in validated_medications:
                medication = ExtractedMedication(
                    prescription_id=prescription.id,
                    medication_name=med_data['name'],
                    dosage=med_data.get('dosage', ''),
                    frequency=med_data.get('frequency', ''),
                    duration=med_data.get('duration', ''),
                    confidence_score=med_data.get('confidence', 0.0),
                    validation_status='valid' if med_data.get('is_validated') else 'uncertain',
                    matched_drug_id=med_data.get('matched_drug_id')
                )
                db.session.add(medication)
            
            prescription.processing_status = 'completed'
            prescription.validation_status = 'validated' if all(
                med.get('is_validated') for med in validated_medications
            ) else 'needs_review'
            
            db.session.commit()
            
            logger.info(f"Successfully processed prescription {prescription.id}")
            
            return jsonify({
                'message': 'Prescription processed successfully',
                'prescription_id': prescription.id,
                'processing_result': {
                    'ocr_result': ocr_result,
                    'medications': validated_medications,
                    'status': prescription.processing_status,
                    'validation_status': prescription.validation_status
                }
            }), 200
            
        except (OCRProcessingError, NLPProcessingError, ValidationError) as e:
            prescription.processing_status = 'failed'
            db.session.commit()
            logger.error(f"Processing failed for prescription {prescription.id}: {str(e)}")
            return jsonify({'error': f'Processing failed: {str(e)}'}), 500
        
    except Exception as e:
        logger.error(f"Prescription upload failed: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@prescription_bp.route('/history', methods=['GET'])
@jwt_required()
def get_prescription_history():
    """
    Get user's prescription history.
    
    Returns:
        JSON response with prescription list
    """
    try:
        user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        
        # Query prescriptions with pagination
        prescriptions = Prescription.query.filter_by(user_id=user_id)\
            .order_by(Prescription.created_at.desc())\
            .paginate(page=page, per_page=per_page, error_out=False)
        
        prescription_list = []
        for prescription in prescriptions.items:
            prescription_data = prescription.to_dict()
            prescription_list.append(prescription_data)
        
        return jsonify({
            'prescriptions': prescription_list,
            'pagination': {
                'page': prescriptions.page,
                'pages': prescriptions.pages,
                'per_page': prescriptions.per_page,
                'total': prescriptions.total,
                'has_next': prescriptions.has_next,
                'has_prev': prescriptions.has_prev
            }
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to retrieve prescription history: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@prescription_bp.route('/<int:prescription_id>', methods=['GET'])
@jwt_required()
def get_prescription(prescription_id):
    """
    Get specific prescription details.
    
    Args:
        prescription_id: ID of the prescription
        
    Returns:
        JSON response with prescription details
    """
    try:
        user_id = get_jwt_identity()
        
        prescription = Prescription.query.filter_by(
            id=prescription_id, 
            user_id=user_id
        ).first()
        
        if not prescription:
            return jsonify({'error': 'Prescription not found'}), 404
        
        return jsonify({
            'prescription': prescription.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to retrieve prescription {prescription_id}: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

@prescription_bp.route('/<int:prescription_id>/reprocess', methods=['POST'])
@jwt_required()
def reprocess_prescription(prescription_id):
    """
    Reprocess a prescription with updated algorithms.
    
    Args:
        prescription_id: ID of the prescription to reprocess
        
    Returns:
        JSON response with reprocessing results
    """
    try:
        user_id = get_jwt_identity()
        
        prescription = Prescription.query.filter_by(
            id=prescription_id, 
            user_id=user_id
        ).first()
        
        if not prescription:
            return jsonify({'error': 'Prescription not found'}), 404
        
        if not os.path.exists(prescription.file_path):
            return jsonify({'error': 'Original file no longer available'}), 400
        
        # Clear existing medications
        ExtractedMedication.query.filter_by(prescription_id=prescription.id).delete()
        
        # Reprocess
        prescription.processing_status = 'processing'
        db.session.commit()
        
        try:
            # OCR processing
            ocr_result = ocr_service.extract_text(prescription.file_path)
            prescription.extracted_text = ocr_result['text']
            prescription.ocr_confidence = ocr_result['confidence']
            
            # NLP processing
            medications = nlp_service.extract_medications(ocr_result['text'])
            
            # Validation
            validated_medications = validation_service.validate_prescription(medications)
            
            # Save extracted medications
            for med_data in validated_medications:
                medication = ExtractedMedication(
                    prescription_id=prescription.id,
                    medication_name=med_data['name'],
                    dosage=med_data.get('dosage', ''),
                    frequency=med_data.get('frequency', ''),
                    duration=med_data.get('duration', ''),
                    confidence_score=med_data.get('confidence', 0.0),
                    validation_status='valid' if med_data.get('is_validated') else 'uncertain',
                    matched_drug_id=med_data.get('matched_drug_id')
                )
                db.session.add(medication)
            
            prescription.processing_status = 'completed'
            prescription.validation_status = 'validated' if all(
                med.get('is_validated') for med in validated_medications
            ) else 'needs_review'
            
            db.session.commit()
            
            logger.info(f"Successfully reprocessed prescription {prescription.id}")
            
            return jsonify({
                'message': 'Prescription reprocessed successfully',
                'prescription': prescription.to_dict()
            }), 200
            
        except Exception as e:
            prescription.processing_status = 'failed'
            db.session.commit()
            raise e
        
    except Exception as e:
        logger.error(f"Prescription reprocessing failed: {str(e)}")
        return jsonify({'error': 'Reprocessing failed'}), 500

@prescription_bp.route('/<int:prescription_id>/export', methods=['GET'])
@jwt_required()
def export_prescription(prescription_id):
    """
    Export prescription data in specified format.
    
    Args:
        prescription_id: ID of the prescription to export
        
    Returns:
        Exported prescription data
    """
    try:
        user_id = get_jwt_identity()
        export_format = request.args.get('format', 'json').lower()
        
        prescription = Prescription.query.filter_by(
            id=prescription_id, 
            user_id=user_id
        ).first()
        
        if not prescription:
            return jsonify({'error': 'Prescription not found'}), 404
        
        prescription_data = prescription.to_dict()
        
        if export_format == 'json':
            return jsonify(prescription_data), 200
        
        elif export_format == 'csv':
            import csv
            import io
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write headers
            writer.writerow(['Medication', 'Dosage', 'Frequency', 'Duration', 'Confidence'])
            
            # Write medication data
            for med in prescription_data['medications']:
                writer.writerow([
                    med['medication_name'],
                    med['dosage'],
                    med['frequency'],
                    med['duration'],
                    med['confidence_score']
                ])
            
            csv_data = output.getvalue()
            output.close()
            
            from flask import Response
            return Response(
                csv_data,
                mimetype='text/csv',
                headers={'Content-Disposition': f'attachment; filename=prescription_{prescription_id}.csv'}
            )
        
        else:
            return jsonify({'error': 'Unsupported export format'}), 400
        
    except Exception as e:
        logger.error(f"Prescription export failed: {str(e)}")
        return jsonify({'error': 'Export failed'}), 500
