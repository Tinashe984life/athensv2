from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_jwt_extended import JWTManager
import os
from dotenv import load_dotenv

load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or 'sqlite:///athens.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-change-in-production'
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 86400  # 24 hours
    app.config['BACKUP_DIR'] = os.environ.get('BACKUP_DIR')
    app.config['BACKUP_INTERVAL_HOURS'] = float(os.environ.get('BACKUP_INTERVAL_HOURS', '24') or 0)
    app.config['BACKUP_MAX_KEEP'] = int(os.environ.get('BACKUP_MAX_KEEP', '30'))
    app.config['SCHOOL_TIMEZONE'] = os.environ.get('SCHOOL_TIMEZONE', 'Africa/Johannesburg')
    app.config['WELLNESS_REMINDER_TIME'] = os.environ.get('WELLNESS_REMINDER_TIME', '07:45')
    app.config['WELLNESS_REMINDER_INTERVAL_SECONDS'] = int(os.environ.get('WELLNESS_REMINDER_INTERVAL_SECONDS', '60'))
    acwr_thresholds = {
        'undertraining_upper_bound': float(os.environ.get('ACWR_UNDERTRAINING_UPPER_BOUND', '0.8')),
        'sweet_spot_upper_bound': float(os.environ.get('ACWR_SWEET_SPOT_UPPER_BOUND', '1.3')),
        'overtraining_lower_bound': float(os.environ.get('ACWR_OVERTRAINING_LOWER_BOUND', '1.5')),
    }
    if not (
        0 < acwr_thresholds['undertraining_upper_bound']
        < acwr_thresholds['sweet_spot_upper_bound']
        < acwr_thresholds['overtraining_lower_bound']
    ):
        raise ValueError('ACWR thresholds must be positive and strictly increasing')
    app.config['ACWR_THRESHOLDS'] = acwr_thresholds
    app.config['WELLNESS_FLAG_THRESHOLDS'] = {
        'readiness_red_max': int(os.environ.get('WELLNESS_FLAG_READINESS_RED_MAX', '4')),
        'readiness_yellow_max': int(os.environ.get('WELLNESS_FLAG_READINESS_YELLOW_MAX', '7')),
        'acwr_undertraining_max': app.config['ACWR_THRESHOLDS']['undertraining_upper_bound'],
        'acwr_yellow_min': app.config['ACWR_THRESHOLDS']['sweet_spot_upper_bound'],
        'acwr_red_min': app.config['ACWR_THRESHOLDS']['overtraining_lower_bound'],
    }
    app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # request size cap (avatar uploads etc.)
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app, supports_credentials=True)
    
    # Register blueprints
    from app.routes.health import bp as health_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.athletes import bp as athletes_bp
    from app.routes.teams import bp as teams_bp
    from app.routes.wellness import bp as wellness_bp
    from app.routes.performance import bp as performance_bp 
    from app.routes.dashboard import bp as dashboard_bp
    from app.routes.injuries import bp as injuries_bp
    from app.routes.concussion import bp as concussion_bp
    from app.routes.workload import bp as workload_bp
    from app.routes.recovery import bp as recovery_bp
    from app.routes.admin import bp as admin_bp
    from app.routes.sports import bp as sports_bp
    from app.routes.users import bp as users_bp
    
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(athletes_bp)
    app.register_blueprint(teams_bp)
    app.register_blueprint(wellness_bp)
    app.register_blueprint(performance_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(injuries_bp)
    app.register_blueprint(concussion_bp)
    app.register_blueprint(workload_bp)
    app.register_blueprint(recovery_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(sports_bp)
    app.register_blueprint(users_bp)

    with app.app_context():
        from app.services.bootstrap import (
            ensure_default_injury_mechanisms,
            ensure_default_sports,
            ensure_super_admin,
        )
        try:
            ensure_super_admin()
        except Exception:
            pass
        try:
            ensure_default_sports()
        except Exception:
            pass
        try:
            ensure_default_injury_mechanisms()
        except Exception:
            pass

    if not os.environ.get('DISABLE_BACKGROUND_JOBS'):
        from app.services.scheduler import start_backup_scheduler, start_wellness_reminder_scheduler
        start_backup_scheduler(app)
        start_wellness_reminder_scheduler(app)
    
    return app