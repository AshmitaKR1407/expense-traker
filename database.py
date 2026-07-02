import sqlite3
import mysql.connector
from mysql.connector import errorcode
import os
import sys
from config import Config

USE_SQLITE = False
DB_CONNECTION_STATUS = "Not Connected"

def check_mysql_connection():
    """Attempts to connect to MySQL. Returns (connection, error_message)"""
    try:
        # Try to connect to MySQL server without database first
        conn = mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            port=Config.DB_PORT,
            connect_timeout=3
        )
        return conn, None
    except Exception as e:
        return None, str(e)

def init_db():
    global USE_SQLITE, DB_CONNECTION_STATUS
    print("Initializing Database...")
    
    # Try MySQL
    mysql_conn, err = check_mysql_connection()
    if mysql_conn:
        try:
            cursor = mysql_conn.cursor()
            # Create Database
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.DB_NAME}")
            mysql_conn.commit()
            cursor.close()
            mysql_conn.close()
            
            # Reconnect with database specified
            conn = mysql.connector.connect(
                host=Config.DB_HOST,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
                database=Config.DB_NAME,
                port=Config.DB_PORT
            )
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
            conn.commit()
            cursor.close()
            conn.close()
            
            USE_SQLITE = False
            DB_CONNECTION_STATUS = f"Connected to MySQL ({Config.DB_USER}@{Config.DB_HOST}:{Config.DB_PORT})"
            print("Successfully initialized MySQL database.")
            return
        except Exception as e:
            print(f"Failed to setup tables in MySQL: {e}. Falling back to SQLite.", file=sys.stderr)
            USE_SQLITE = True
    else:
        print(f"Could not connect to MySQL: {err}. Falling back to SQLite.", file=sys.stderr)
        USE_SQLITE = True

    # Fallback to SQLite
    if USE_SQLITE:
        DB_CONNECTION_STATUS = "Using Fallback SQLite Database"
        print(f"Initializing SQLite database at {Config.SQLITE_DB_PATH}...")
        try:
            conn = sqlite3.connect(Config.SQLITE_DB_PATH)
            # Enable Foreign Keys in SQLite
            conn.execute("PRAGMA foreign_keys = ON;")
            cursor = conn.cursor()
            
            # Create Users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create Budgets table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    month_year TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    UNIQUE (user_id, month_year)
                );
            """)
            
            # Create Expenses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    date TEXT NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
            """)
            conn.commit()
            conn.close()
            print("Successfully initialized SQLite database.")
        except Exception as e:
            print(f"Failed to initialize SQLite database: {e}", file=sys.stderr)
            raise e

def get_db_connection():
    """Returns a connection object depending on the active database mode."""
    if USE_SQLITE:
        conn = sqlite3.connect(Config.SQLITE_DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn
    else:
        return mysql.connector.connect(
            host=Config.DB_HOST,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            port=Config.DB_PORT
        )

def execute_query(query, params=(), commit=False, fetchall=False, fetchone=False):
    """Executes a query and handles DB connections. Supports %s to ? conversion for SQLite."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Translate query parameters placeholder for SQLite if needed
    if USE_SQLITE:
        query = query.replace('%s', '?')
        
    result = None
    try:
        cursor.execute(query, params)
        if commit:
            conn.commit()
            result = cursor.lastrowid if not fetchone and not fetchall else None
        
        if fetchone:
            row = cursor.fetchone()
            if row:
                # Standardize Row access as a dictionary
                result = dict(zip([col[0] for col in cursor.description], row)) if not USE_SQLITE else dict(row)
        elif fetchall:
            rows = cursor.fetchall()
            if USE_SQLITE:
                result = [dict(row) for row in rows]
            else:
                result = [dict(zip([col[0] for col in cursor.description], row)) for row in rows]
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
    return USE_SQLITE

def get_db_status():
    return DB_CONNECTION_STATUS
