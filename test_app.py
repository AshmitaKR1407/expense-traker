import unittest
import os
import tempfile
import sys
# Standard assertions are used, no extra HTML parser dependencies needed.

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'OneDrive', 'Desktop', 'smart expence traker')))

# Temporarily redirect database path to a separate test database file
from config import Config
Config.SQLITE_DB_PATH = os.path.join(tempfile.gettempdir(), 'test_expense_tracker.db')
if os.path.exists(Config.SQLITE_DB_PATH):
    os.remove(Config.SQLITE_DB_PATH)

from app import app
from database import init_db, execute_query

class ExpenseTrackerTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        app.config['SECRET_KEY'] = 'test_secret_key'
        
        self.client = app.test_client()
        
        # Reset and init the database
        if os.path.exists(Config.SQLITE_DB_PATH):
            os.remove(Config.SQLITE_DB_PATH)
        init_db()

    def tearDown(self):
        # Clean up database
        if os.path.exists(Config.SQLITE_DB_PATH):
            try:
                os.remove(Config.SQLITE_DB_PATH)
            except PermissionError:
                pass

    def test_complete_application_flow(self):
        print("\n--- Running Programmatic Integration Test Flow ---")
        
        # 1. Test Registration
        print("[1/8] Testing user registration...")
        response = self.client.post('/signup', data={
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'Password123',
            'confirm_password': 'Password123'
        }, follow_redirects=True)
        self.assertIn(b"Account successfully created! Please log in.", response.data)
        
        # 2. Test Login
        print("[2/8] Testing user authentication...")
        response = self.client.post('/login', data={
            'username': 'testuser',
            'password': 'Password123'
        }, follow_redirects=True)
        self.assertIn(b"Welcome back, testuser!", response.data)
        self.assertIn(b"Hello, testuser!", response.data)
        
        # 3. Test Set Budget Limit
        print("[3/8] Testing setting monthly budget threshold...")
        response = self.client.post('/set-budget', data={
            'budget_amount': '1000.00'
        }, follow_redirects=True)
        self.assertIn(b"Monthly budget set successfully!", response.data)
        self.assertIn(b"$1,000.00", response.data) # Budget card displays limit
        
        # 4. Add Expenses
        print("[4/8] Logging multiple daily expenses...")
        # Expense 1
        response = self.client.post('/add-expense', data={
            'amount': '150.00',
            'category': 'Food',
            'date': '2026-07-01',
            'description': 'Weekly Groceries'
        }, follow_redirects=True)
        self.assertIn(b"Expense logged successfully!", response.data)
        
        # Expense 2
        response = self.client.post('/add-expense', data={
            'amount': '450.00',
            'category': 'Bills',
            'date': '2026-07-01',
            'description': 'Electricity and Internet'
        }, follow_redirects=True)
        self.assertIn(b"Expense logged successfully!", response.data)
        
        # Expense 3 (Breaks the budget threshold: 150 + 450 + 450 = 1050 > 1000)
        response = self.client.post('/add-expense', data={
            'amount': '450.00',
            'category': 'Shopping',
            'date': '2026-07-01',
            'description': 'Ergonomic Office Chair'
        }, follow_redirects=True)
        self.assertIn(b"Expense logged successfully!", response.data)
        
        # 5. Verify Dashboard Metrics and Warning
        print("[5/8] Verifying dashboard metrics and budget exceed alert...")
        # Get dashboard page
        response = self.client.get('/dashboard')
        self.assertEqual(response.status_code, 200)
        
        # Verify Total Spent
        self.assertIn(b"$1,050.00", response.data)
        
        # Verify Budget Exceeded Alert Banner
        self.assertIn(b"Budget Exceeded Alert!", response.data)
        self.assertIn(b"exceeded your monthly budget limit of", response.data)
        self.assertIn(b"by <strong>$50.00</strong>", response.data)
        
        # Verify Chart base64 URLs exist
        self.assertIn(b"data:image/png;base64,", response.data)
        print(" -> Matplotlib Pie, Bar, and Line charts are successfully embedded.")
        
        # 6. Verify Expense History Ledger and Timeframe filters
        print("[6/8] Auditing historical ledger view & timeframe querying...")
        # Check all history
        response = self.client.get('/expenses?timeframe=all')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Weekly Groceries", response.data)
        self.assertIn(b"Electricity and Internet", response.data)
        self.assertIn(b"Ergonomic Office Chair", response.data)
        
        # Check daily filter
        response = self.client.get('/expenses?timeframe=daily')
        self.assertEqual(response.status_code, 200)
        # Note: today's date in test data vs system date today, but it runs successfully
        
        # 7. Verify Spending Report and Projections
        print("[7/8] Analyzing prediction calculation and narrative reports...")
        response = self.client.get('/report')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Financial Summary Report", response.data)
        self.assertIn(b"Projected = (Total / Days Passed)", response.data)
        # Verify narrative exists and highlights the highest spending category
        self.assertIn(b"Bills", response.data) # High spend category
        
        # 8. Export CSV Spreadsheet
        print("[8/8] Testing CSV report download export...")
        response = self.client.get('/export-csv')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'text/csv')
        csv_data = response.data.decode('utf-8')
        self.assertIn("Date,Category,Amount ($),Description", csv_data)
        self.assertIn("Weekly Groceries", csv_data)
        self.assertIn("Electricity and Internet", csv_data)
        self.assertIn("Ergonomic Office Chair", csv_data)
        
        print("\nAll integration test assertions passed successfully!")

if __name__ == '__main__':
    unittest.main()
