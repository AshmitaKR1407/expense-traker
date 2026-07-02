from flask import Flask, render_template, request, redirect, url_for, flash, session, Response
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import calendar
import csv
import io
from config import Config
from database import init_db, execute_query, is_using_sqlite, get_db_status
import charts

app = Flask(__name__)
app.config.from_object(Config)

# Initialize Database on Startup
with app.app_context():
    init_db()

# Context processor to inject DB mode and current date into all templates
@app.context_processor
def inject_global_data():
    return {
        'is_sqlite': is_using_sqlite(),
        'db_status': get_db_status(),
        'current_date': datetime.date.today().strftime('%Y-%m-%d')
    }

# --- Authentication Decortator / Helper ---
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            flash("Please sign in to access this page.", "error")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Routes ---

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if session.get('user_id'):
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template('signup.html')
            
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template('signup.html')
            
        # Check if username or email already exists
        existing_user = execute_query(
            "SELECT id FROM users WHERE username = %s OR email = %s", 
            (username, email), 
            fetchone=True
        )
        if existing_user:
            flash("Username or email already registered.", "error")
            return render_template('signup.html')
            
        # Hash password and insert user
        pwd_hash = generate_password_hash(password)
        try:
            execute_query(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, pwd_hash),
                commit=True
            )
            flash("Account successfully created! Please log in.", "success")
            return redirect(url_for('login'))
        except Exception as e:
            flash("An error occurred during sign up. Please try again.", "error")
            
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('user_id'):
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password')
        
        user = execute_query(
            "SELECT * FROM users WHERE username = %s", 
            (username,), 
            fetchone=True
        )
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid username or password.", "error")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for('login'))

@app.route('/')
@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    today = datetime.date.today()
    current_month_str = today.strftime('%Y-%m') # Format: YYYY-MM
    
    # Calculate days passed in current month
    days_passed = max(1, today.day)
    
    # Calculate dates bounds for current month
    _, last_day = calendar.monthrange(today.year, today.month)
    start_date = f"{current_month_str}-01"
    end_date = f"{current_month_str}-{last_day:02d}"
    
    # Fetch month's total expenses
    expenses = execute_query(
        "SELECT * FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s ORDER BY date ASC",
        (user_id, start_date, end_date),
        fetchall=True
    )
    
    total_spent = sum(float(e['amount']) for e in expenses)
    last_logged_date = expenses[-1]['date'] if expenses else None
    
    # Fetch configured budget
    budget_row = execute_query(
        "SELECT amount FROM budgets WHERE user_id = %s AND month_year = %s",
        (user_id, current_month_str),
        fetchone=True
    )
    budget_limit = float(budget_row['amount']) if budget_row else None
    
    # Calculate spending prediction
    # Predicted Monthly Spending = (Current Total Expense / Days Passed) * 30
    predicted_spending = (total_spent / days_passed) * 30
    
    # Fetch Category summaries for Pie/Bar charts
    category_totals = execute_query(
        "SELECT category, SUM(amount) as total FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s GROUP BY category",
        (user_id, start_date, end_date),
        fetchall=True
    )
    
    # Fetch Daily summaries for Line trend chart
    daily_totals = execute_query(
        "SELECT date, SUM(amount) as amount FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s GROUP BY date ORDER BY date ASC",
        (user_id, start_date, end_date),
        fetchall=True
    )
    
    # Ensure categories listed match default categories for empty state checks
    # Standard Categories: Food, Travel, Shopping, Bills, Others
    categories_list = ['Food', 'Travel', 'Shopping', 'Bills', 'Others']
    formatted_cat_data = []
    for cat in categories_list:
        match = next((item for item in category_totals if item['category'].lower() == cat.lower()), None)
        formatted_cat_data.append({
            'category': cat,
            'total': float(match['total']) if match else 0.0
        })
    
    # Generate Base64 Chart URLs
    pie_chart_url = charts.generate_pie_chart(formatted_cat_data)
    bar_chart_url = charts.generate_bar_chart(formatted_cat_data, budget_limit, total_spent)
    line_chart_url = charts.generate_line_chart(daily_totals)
    
    return render_template(
        'dashboard.html',
        total_spent=total_spent,
        budget_limit=budget_limit,
        predicted_spending=predicted_spending,
        days_passed=days_passed,
        last_logged_date=last_logged_date,
        pie_chart_url=pie_chart_url,
        bar_chart_url=bar_chart_url,
        line_chart_url=line_chart_url
    )

@app.route('/add-expense', methods=['POST'])
@login_required
def add_expense():
    user_id = session['user_id']
    amount = request.form.get('amount')
    category = request.form.get('category')
    date = request.form.get('date')
    description = request.form.get('description', '').strip()
    
    if not amount or not category or not date:
        flash("Amount, category, and date are required.", "error")
        return redirect(url_for('dashboard'))
        
    try:
        amount_val = float(amount)
        if amount_val <= 0:
            flash("Amount must be a positive number.", "error")
            return redirect(url_for('dashboard'))
            
        execute_query(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (%s, %s, %s, %s, %s)",
            (user_id, amount_val, category, date, description),
            commit=True
        )
        flash("Expense logged successfully!", "success")
    except ValueError:
        flash("Invalid amount value input.", "error")
    except Exception as e:
        flash("Failed to log expense. Try again.", "error")
        
    return redirect(url_for('dashboard'))

@app.route('/delete-expense/<int:expense_id>', methods=['POST'])
@login_required
def delete_expense(expense_id):
    user_id = session['user_id']
    
    try:
        execute_query(
            "DELETE FROM expenses WHERE id = %s AND user_id = %s",
            (expense_id, user_id),
            commit=True
        )
        flash("Expense deleted successfully.", "success")
    except Exception as e:
        flash("Failed to delete expense.", "error")
        
    return redirect(request.referrer or url_for('expenses'))

@app.route('/expenses')
@login_required
def expenses():
    user_id = session['user_id']
    timeframe = request.args.get('timeframe', 'all')
    today = datetime.date.today()
    
    if timeframe == 'daily':
        # Today's expenses
        query = "SELECT * FROM expenses WHERE user_id = %s AND date = %s ORDER BY date DESC, id DESC"
        params = (user_id, today.strftime('%Y-%m-%d'))
    elif timeframe == 'weekly':
        # Last 7 days
        start_week = today - datetime.timedelta(days=7)
        query = "SELECT * FROM expenses WHERE user_id = %s AND date >= %s ORDER BY date DESC, id DESC"
        params = (user_id, start_week.strftime('%Y-%m-%d'))
    elif timeframe == 'monthly':
        # Current month
        current_month_str = today.strftime('%Y-%m')
        _, last_day = calendar.monthrange(today.year, today.month)
        start_date = f"{current_month_str}-01"
        end_date = f"{current_month_str}-{last_day:02d}"
        query = "SELECT * FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s ORDER BY date DESC, id DESC"
        params = (user_id, start_date, end_date)
    else:
        # All time
        timeframe = 'all'
        query = "SELECT * FROM expenses WHERE user_id = %s ORDER BY date DESC, id DESC"
        params = (user_id,)
        
    expense_records = execute_query(query, params, fetchall=True)
    return render_template('expenses.html', expenses=expense_records, timeframe=timeframe)

@app.route('/set-budget', methods=['POST'])
@login_required
def set_budget():
    user_id = session['user_id']
    amount = request.form.get('budget_amount')
    today = datetime.date.today()
    current_month_str = today.strftime('%Y-%m')
    
    if not amount:
        flash("Budget amount is required.", "error")
        return redirect(url_for('dashboard'))
        
    try:
        amount_val = float(amount)
        if amount_val < 0:
            flash("Budget amount cannot be negative.", "error")
            return redirect(url_for('dashboard'))
            
        # DB-independent insert or update
        existing = execute_query(
            "SELECT id FROM budgets WHERE user_id = %s AND month_year = %s",
            (user_id, current_month_str),
            fetchone=True
        )
        if existing:
            execute_query(
                "UPDATE budgets SET amount = %s WHERE user_id = %s AND month_year = %s",
                (amount_val, user_id, current_month_str),
                commit=True
            )
        else:
            execute_query(
                "INSERT INTO budgets (user_id, amount, month_year) VALUES (%s, %s, %s)",
                (user_id, amount_val, current_month_str),
                commit=True
            )
        flash("Monthly budget set successfully!", "success")
    except ValueError:
        flash("Invalid budget amount value.", "error")
    except Exception as e:
        flash("Failed to configure budget.", "error")
        
    return redirect(url_for('dashboard'))

@app.route('/report')
@login_required
def report():
    user_id = session['user_id']
    today = datetime.date.today()
    current_month_str = today.strftime('%Y-%m')
    days_passed = max(1, today.day)
    
    _, last_day = calendar.monthrange(today.year, today.month)
    start_date = f"{current_month_str}-01"
    end_date = f"{current_month_str}-{last_day:02d}"
    
    # Month's expenses
    expenses = execute_query(
        "SELECT * FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s",
        (user_id, start_date, end_date),
        fetchall=True
    )
    total_spent = sum(float(e['amount']) for e in expenses)
    
    # Configure budget
    budget_row = execute_query(
        "SELECT amount FROM budgets WHERE user_id = %s AND month_year = %s",
        (user_id, current_month_str),
        fetchone=True
    )
    budget_limit = float(budget_row['amount']) if budget_row else None
    
    # Spending prediction
    predicted_spending = (total_spent / days_passed) * 30
    
    # Fetch Category totals
    category_totals = execute_query(
        "SELECT category, SUM(amount) as total FROM expenses WHERE user_id = %s AND date >= %s AND date <= %s GROUP BY category",
        (user_id, start_date, end_date),
        fetchall=True
    )
    
    categories_list = ['Food', 'Travel', 'Shopping', 'Bills', 'Others']
    formatted_cat_data = []
    for cat in categories_list:
        match = next((item for item in category_totals if item['category'].lower() == cat.lower()), None)
        formatted_cat_data.append({
            'category': cat,
            'total': float(match['total']) if match else 0.0
        })
    
    # Sort categories by highest spent first
    formatted_cat_data.sort(key=lambda x: x['total'], reverse=True)
    
    generated_date = today.strftime('%B %d, %Y')
    
    return render_template(
        'report.html',
        total_spent=total_spent,
        budget_limit=budget_limit,
        predicted_spending=predicted_spending,
        days_passed=days_passed,
        category_data=formatted_cat_data,
        generated_date=generated_date
    )

@app.route('/export-csv')
@login_required
def export_csv():
    user_id = session['user_id']
    
    # Fetch all user expenses
    expenses = execute_query(
        "SELECT date, category, amount, description FROM expenses WHERE user_id = %s ORDER BY date DESC, id DESC",
        (user_id,),
        fetchall=True
    )
    
    # Write to memory CSV buffer
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Headers
    writer.writerow(['Date', 'Category', 'Amount ($)', 'Description'])
    
    # Rows
    for e in expenses:
        writer.writerow([e['date'], e['category'], f"{float(e['amount']):.2f}", e['description'] or ''])
        
    csv_content = output.getvalue()
    output.close()
    
    # Return as download response
    filename = f"spending_report_{datetime.date.today().strftime('%Y_%m_%d')}.csv"
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-disposition": f"attachment; filename={filename}"}
    )

if __name__ == '__main__':
    app.run(debug=True)
