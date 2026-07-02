import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_secret_key_expense_tracker_123')
    
    # MySQL Database Config
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    DB_NAME = os.environ.get('DB_NAME', 'smart_expense_tracker')
    DB_PORT = int(os.environ.get('DB_PORT', 3306))
    
    # SQLite Fallback DB File
    SQLITE_DB_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'expense_tracker.db')
