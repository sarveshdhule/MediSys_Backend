"""
MediSys Flask Application Factory.
"""
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_migrate import Migrate
from prometheus_client import make_wsgi_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware

from app.config import Config
from app.utils.logging_config import setup_logging
from app.utils.exceptions import setup_error_handlers

# Initialize extensions
db = SQLAlchemy()
jwt = JWTManager()
migrate = Migrate()

def create_app(config_class=Config):
    """Application factory pattern."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    CORS(app)
    
    # Setup logging
    setup_logging(app)
    
    # Setup error handlers
    setup_error_handlers(app)
    
    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.prescription import prescription_bp
    from app.routes.drug_info import drug_info_bp
    from app.routes.symptom_checker import symptom_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(prescription_bp, url_prefix='/api/prescription')
    app.register_blueprint(drug_info_bp, url_prefix='/api/drugs')
    app.register_blueprint(symptom_bp, url_prefix='/api/symptoms')
    
    # Add Prometheus metrics endpoint
    app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {
        '/metrics': make_wsgi_app()
    })
    
    # Create tables
    with app.app_context():
        db.create_all()
    
    return app
