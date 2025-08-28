#!/usr/bin/env python
"""
MediSys Flask Application Management Script
"""
import os
import sys
from datetime import datetime
import click
from flask import Flask
from flask.cli import with_appcontext
from flask_migrate import Migrate, MigrateCommand, init, migrate, upgrade, downgrade
from app import create_app, db
from app.models import User, Prescription, Medication, DrugInfo

# Create Flask app instance
app = create_app()
migrate = Migrate(app, db)

@app.cli.command()
def init_db():
    """Initialize the database."""
    try:
        db.create_all()
        click.echo('Database initialized successfully!')
    except Exception as e:
        click.echo(f'Error initializing database: {str(e)}', err=True)

@app.cli.command()
def drop_db():
    """Drop all database tables."""
    if click.confirm('Are you sure you want to drop all database tables?'):
        try:
            db.drop_all()
            click.echo('Database tables dropped successfully!')
        except Exception as e:
            click.echo(f'Error dropping database: {str(e)}', err=True)

@app.cli.command()
def reset_db():
    """Reset the database."""
    if click.confirm('Are you sure you want to reset the database? This will delete all data.'):
        try:
            db.drop_all()
            db.create_all()
            click.echo('Database reset successfully!')
        except Exception as e:
            click.echo(f'Error resetting database: {str(e)}', err=True)

@app.cli.command()
@click.option('--count', default=10, help='Number of sample records to create')
def seed_data(count):
    """Seed the database with sample data."""
    try:
        from werkzeug.security import generate_password_hash
        import random
        
        # Create sample users
        users_data = [
            {
                'first_name': 'John',
                'last_name': 'Doe',
                'email': 'john.doe@example.com',
                'password': generate_password_hash('password123'),
                'role': 'patient'
            },
            {
                'first_name': 'Dr. Jane',
                'last_name': 'Smith',
                'email': 'jane.smith@example.com',
                'password': generate_password_hash('password123'),
                'role': 'doctor'
            },
            {
                'first_name': 'Mike',
                'last_name': 'Johnson',
                'email': 'mike.johnson@example.com',
                'password': generate_password_hash('password123'),
                'role': 'pharmacist'
            }
        ]
        
        # Create users
        for user_data in users_data:
            existing_user = User.query.filter_by(email=user_data['email']).first()
            if not existing_user:
                user = User(**user_data)
                db.session.add(user)
        
        # Create sample drug info
        drugs_data = [
            {
                'name': 'Amoxicillin',
                'generic_name': 'Amoxicillin',
                'brand_names': 'Amoxil,Trimox',
                'drug_class': 'Antibiotic',
                'indication': 'Bacterial infections',
                'dosage_forms': 'Capsule,Tablet,Suspension',
                'side_effects': 'Nausea,Diarrhea,Headache',
                'contraindications': 'Penicillin allergy',
                'interactions': 'Warfarin,Methotrexate'
            },
            {
                'name': 'Ibuprofen',
                'generic_name': 'Ibuprofen',
                'brand_names': 'Advil,Motrin',
                'drug_class': 'NSAID',
                'indication': 'Pain relief, inflammation',
                'dosage_forms': 'Tablet,Capsule,Gel',
                'side_effects': 'Stomach upset,Dizziness',
                'contraindications': 'Peptic ulcer,Kidney disease',
                'interactions': 'Aspirin,ACE inhibitors'
            },
            {
                'name': 'Metformin',
                'generic_name': 'Metformin HCl',
                'brand_names': 'Glucophage',
                'drug_class': 'Antidiabetic',
                'indication': 'Type 2 diabetes',
                'dosage_forms': 'Tablet,Extended Release',
                'side_effects': 'Nausea,Diarrhea,Metallic taste',
                'contraindications': 'Kidney disease,Liver disease',
                'interactions': 'Alcohol,Contrast dye'
            }
        ]
        
        for drug_data in drugs_data:
            existing_drug = DrugInfo.query.filter_by(name=drug_data['name']).first()
            if not existing_drug:
                drug = DrugInfo(**drug_data)
                db.session.add(drug)
        
        db.session.commit()
        click.echo(f'Database seeded with sample data successfully!')
        
    except Exception as e:
        db.session.rollback()
        click.echo(f'Error seeding database: {str(e)}', err=True)

@app.cli.command()
def create_admin():
    """Create an admin user."""
    email = click.prompt('Admin email')
    password = click.prompt('Admin password', hide_input=True, confirmation_prompt=True)
    first_name = click.prompt('First name')
    last_name = click.prompt('Last name')
    
    try:
        from werkzeug.security import generate_password_hash
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            click.echo('User with this email already exists!', err=True)
            return
        
        admin_user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=generate_password_hash(password),
            role='doctor',
            is_admin=True
        )
        
        db.session.add(admin_user)
        db.session.commit()
        
        click.echo(f'Admin user {email} created successfully!')
        
    except Exception as e:
        db.session.rollback()
        click.echo(f'Error creating admin user: {str(e)}', err=True)

@app.cli.command()
@click.argument('email')
def delete_user(email):
    """Delete a user by email."""
    try:
        user = User.query.filter_by(email=email).first()
        if not user:
            click.echo('User not found!', err=True)
            return
        
        if click.confirm(f'Are you sure you want to delete user {email}?'):
            db.session.delete(user)
            db.session.commit()
            click.echo(f'User {email} deleted successfully!')
        
    except Exception as e:
        db.session.rollback()
        click.echo(f'Error deleting user: {str(e)}', err=True)

@app.cli.command()
def list_users():
    """List all users."""
    try:
        users = User.query.all()
        if not users:
            click.echo('No users found.')
            return
        
        click.echo('\nUsers:')
        click.echo('-' * 80)
        for user in users:
            click.echo(f'ID: {user.id:<4} | Email: {user.email:<25} | Name: {user.first_name} {user.last_name:<15} | Role: {user.role}')
        
    except Exception as e:
        click.echo(f'Error listing users: {str(e)}', err=True)

@app.cli.command()
def backup_db():
    """Create a database backup."""
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f'backup_{timestamp}.sql'
        
        # This is a simple example - adjust based on your database
        if app.config['DATABASE_URL'].startswith('sqlite'):
            import shutil
            db_path = app.config['DATABASE_URL'].replace('sqlite:///', '')
            shutil.copy2(db_path, f'backup_{timestamp}.db')
            click.echo(f'SQLite database backed up to backup_{timestamp}.db')
        else:
            click.echo('Backup command needs to be implemented for your database type')
        
    except Exception as e:
        click.echo(f'Error creating backup: {str(e)}', err=True)

@app.cli.command()
def check_db():
    """Check database connection and tables."""
    try:
        # Test database connection
        db.engine.execute('SELECT 1')
        click.echo('✓ Database connection successful')
        
        # Check if tables exist
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        
        expected_tables = ['users', 'prescriptions', 'medications', 'drug_info']
        
        click.echo('\nTable Status:')
        for table in expected_tables:
            if table in tables:
                click.echo(f'✓ {table} table exists')
            else:
                click.echo(f'✗ {table} table missing')
        
        # Count records
        click.echo('\nRecord Counts:')
        click.echo(f'Users: {User.query.count()}')
        click.echo(f'Prescriptions: {Prescription.query.count()}')
        click.echo(f'Medications: {Medication.query.count()}')
        click.echo(f'Drug Info: {DrugInfo.query.count()}')
        
    except Exception as e:
        click.echo(f'Database check failed: {str(e)}', err=True)

@app.cli.command()
def run():
    """Run the development server."""
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'True').lower() == 'true'
    
    click.echo(f'Starting MediSys server on {host}:{port}')
    click.echo(f'Debug mode: {debug}')
    click.echo('Press CTRL+C to quit')
    
    app.run(
        host=host,
        port=port,
        debug=debug,
        use_reloader=debug,
        use_debugger=debug
    )

# Flask-Migrate commands
@app.cli.command()
def db_init():
    """Initialize migrations."""
    try:
        from flask_migrate import init
        init()
        click.echo('Migration repository initialized successfully!')
    except Exception as e:
        click.echo(f'Error initializing migrations: {str(e)}', err=True)

@app.cli.command()
@click.option('--message', '-m', help='Migration message')
def db_migrate(message):
    """Create a new migration."""
    try:
        from flask_migrate import migrate
        migrate(message=message)
        click.echo('Migration created successfully!')
    except Exception as e:
        click.echo(f'Error creating migration: {str(e)}', err=True)

@app.cli.command()
def db_upgrade():
    """Apply migrations."""
    try:
        from flask_migrate import upgrade
        upgrade()
        click.echo('Database upgraded successfully!')
    except Exception as e:
        click.echo(f'Error upgrading database: {str(e)}', err=True)

@app.cli.command()
def db_downgrade():
    """Revert last migration."""
    try:
        from flask_migrate import downgrade
        downgrade()
        click.echo('Database downgraded successfully!')
    except Exception as e:
        click.echo(f'Error downgrading database: {str(e)}', err=True)

@app.cli.command()
def routes():
    """List all application routes."""
    try:
        import urllib.parse
        output = []
        for rule in app.url_map.iter_rules():
            methods = ','.join(sorted(rule.methods))
            line = urllib.parse.unquote(f"{rule.endpoint:50s} {methods:20s} {rule}")
            output.append(line)
        
        click.echo('\nApplication Routes:')
        click.echo('-' * 80)
        for line in sorted(output):
            click.echo(line)
            
    except Exception as e:
        click.echo(f'Error listing routes: {str(e)}', err=True)

@app.cli.command()
def test():
    """Run tests."""
    import pytest
    import sys
    
    # Run pytest
    exit_code = pytest.main(['tests/', '-v'])
    sys.exit(exit_code)

if __name__ == '__main__':
    app.cli()
