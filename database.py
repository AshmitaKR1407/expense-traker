import mysql.connector
from mysql.connector import errorcode
import sys
import time
import datetime
from config import Config

DB_CONNECTION_STATUS = "Not Connected"

def get_db_connection(max_retries=3, delay=2, database=None):
    """Returns a connection object to AWS RDS MySQL. Automatically retries/reconnects on failure.
    
    Prevents non-RDS connections and raises proper error if DB is unavailable.
    """
    if database is None:
        database = Config.DB_NAME

    # Validate that we are connecting only to the RDS instance
    if Config.DB_HOST != 'database-2.ckj62is6ut8q.us-east-1.rds.amazonaws.com':
        raise ValueError("Must connect only to AWS RDS MySQL.")

    last_err = None
    for attempt in range(max_retries):
        try:
            # If database is empty string, connect to MySQL server without database
            conn_args = {
                'host': Config.DB_HOST,
                'user': Config.DB_USER,
                'password': Config.DB_PASSWORD,
                'port': Config.DB_PORT,
                'connect_timeout': 5
            }
            if database:
                conn_args['database'] = database
                
            conn = mysql.connector.connect(**conn_args)
            # Test connection liveness
            if conn.is_connected():
                return conn
        except mysql.connector.Error as err:
            last_err = err
            print(f"Database connection attempt {attempt + 1} failed: {err}. Retrying in {delay}s...", file=sys.stderr)
            time.sleep(delay)
    
    # If all retries failed, raise a proper error
    raise RuntimeError(f"Database connection failed after {max_retries} attempts. Last error: {last_err}")

def check_mysql_connection():
    """Attempts to connect to MySQL server. Returns (connection, error_message)"""
    try:
        conn = get_db_connection(max_retries=1, database="")
        return conn, None
    except Exception as e:
        return None, str(e)

def sync_table_schemas(cursor):
    """Ensures existing tables have all required columns by altering them if needed."""
    try:
        # Check budgets table columns
        cursor.execute("SHOW COLUMNS FROM budgets")
        budgets_cols = {row[0].lower() for row in cursor.fetchall()}
        if 'month_year' not in budgets_cols:
            print("Warning: 'month_year' column missing in 'budgets' table. Altering table...", file=sys.stderr)
            cursor.execute("ALTER TABLE budgets ADD COLUMN month_year VARCHAR(7) NOT NULL DEFAULT '2026-07'")

        # Check expenses table columns
        cursor.execute("SHOW COLUMNS FROM expenses")
        expenses_cols = {row[0].lower() for row in cursor.fetchall()}
        if 'date' not in expenses_cols:
            print("Warning: 'date' column missing in 'expenses' table. Altering table...", file=sys.stderr)
            cursor.execute("ALTER TABLE expenses ADD COLUMN date DATE NOT NULL DEFAULT '2026-07-01'")
            
    except Exception as e:
        print(f"Error during schema synchronization: {e}", file=sys.stderr)

def init_db():
    global DB_CONNECTION_STATUS
    print("Initializing Database...")
    
    # Check/Create the DB on the AWS RDS MySQL server first without choosing database
    try:
        # Connect to server without database first
        conn = get_db_connection(max_retries=3, delay=1, database="")
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.DB_NAME}")
        conn.commit()
        cursor.close()
        conn.close()
        
        # Now connect to database and initialize schemas
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) NOT NULL UNIQUE,
                email VARCHAR(100) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)
        
        # Create Budgets table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                amount DECIMAL(10, 2) NOT NULL,
                month_year VARCHAR(7) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                UNIQUE KEY unique_user_month (user_id, month_year)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)
        
        # Create Expenses table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                amount DECIMAL(10, 2) NOT NULL,
                category VARCHAR(50) NOT NULL,
                date DATE NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """)
        
        # Sync table schemas to handle pre-existing tables with old column structure
        sync_table_schemas(cursor)
        
        conn.commit()
        cursor.close()
        conn.close()
        
        DB_CONNECTION_STATUS = f"Connected to AWS RDS MySQL ({Config.DB_USER}@{Config.DB_HOST}:{Config.DB_PORT})"
        print("Successfully initialized AWS RDS MySQL database.")
    except Exception as e:
        DB_CONNECTION_STATUS = f"Connection Failed: {e}"
        print(f"Failed to initialize AWS RDS MySQL: {e}", file=sys.stderr)
        raise e

def execute_query(query, params=(), commit=False, fetchall=False, fetchone=False):
    """Executes a query and handles DB connections. Includes automatic reconnect check."""
    # get_db_connection has built-in retry and verification
    conn = get_db_connection()
    cursor = conn.cursor()
    
    result = None
    try:
        cursor.execute(query, params)
        if commit:
            conn.commit()
            result = cursor.lastrowid if not fetchone and not fetchall else None
        
        if fetchone:
            row = cursor.fetchone()
            if row:
                # Standardize Row access as a dictionary and convert dates to string
                row_dict = dict(zip([col[0] for col in cursor.description], row))
                for k, v in row_dict.items():
                    if isinstance(v, (datetime.date, datetime.datetime)):
                        row_dict[k] = v.strftime('%Y-%m-%d')
                result = row_dict
        elif fetchall:
            rows = cursor.fetchall()
            result = []
            cols = [col[0] for col in cursor.description]
            for row in rows:
                row_dict = dict(zip(cols, row))
                for k, v in row_dict.items():
                    if isinstance(v, (datetime.date, datetime.datetime)):
                        row_dict[k] = v.strftime('%Y-%m-%d')
                result.append(row_dict)
    except Exception as e:
        if commit:
            conn.rollback()
        print(f"Database Query Error: {e}\nQuery: {query}\nParams: {params}", file=sys.stderr)
        raise e
    finally:
        cursor.close()
        conn.close()
        
    return result

def is_using_sqlite():
    return False

def get_db_status():
    return DB_CONNECTION_STATUS
