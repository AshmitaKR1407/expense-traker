import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_secret_key_expense_tracker_123')
    
    # AWS RDS MySQL Database Config
    DB_HOST = os.environ.get('DB_HOST', 'database-2.ckj62is6ut8q.us-east-1.rds.amazonaws.com')
    DB_USER = os.environ.get('DB_USER', 'admin')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '<MY_RDS_PASSWORD>')
    DB_NAME = os.environ.get('DB_NAME', 'expense_tracker')
    DB_PORT = int(os.environ.get('DB_PORT', 3306))
