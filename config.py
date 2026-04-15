import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'placement-portal-secret-2024')
    DATABASE = os.path.join(BASE_DIR, 'placement_portal.db')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'app', 'static', 'uploads', 'resumes')
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}


class TestingConfig(Config):
    TESTING = True
    DATABASE = os.path.join(BASE_DIR, 'test_placement_portal.db')
    WTF_CSRF_ENABLED = False
