import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
import numpy as np

# Palette matching our modern dashboard theme
COLORS = ['#6366f1', '#10b981', '#f59e0b', '#3b82f6', '#8b5cf6', '#ec4899', '#f43f5e']
TEXT_COLOR = '#f1f5f9'
GRID_COLOR = '#334155'

def plot_to_base64(fig):
    """Converts a Matplotlib figure into a base64 encoded string."""
    img = io.BytesIO()
    # Save with transparent background and high quality
    fig.savefig(img, format='png', bbox_inches='tight', dpi=150, transparent=True)
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode('utf-8')
    plt.close(fig)
    return f"data:image/png;base64,{plot_url}"

def draw_empty_state_chart(title):
    """Draws a clean 'No Data Available' chart to prevent breaking the layout."""
    fig, ax = plt.subplots(figsize=(6, 4.5))
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    
    # Hide axes
    ax.get_xaxis().set_visible(False)
    ax.get_yaxis().set_visible(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
        
    ax.text(0.5, 0.55, "No Data Recorded Yet", 
            ha='center', va='center', color='#94a3b8', fontsize=14, fontweight='bold')
    ax.text(0.5, 0.40, "Add some expenses to view analytics.", 
            ha='center', va='center', color='#64748b', fontsize=11)
            
    ax.set_title(title, color=TEXT_COLOR, fontsize=13, fontweight='bold', pad=15)
    return plot_to_base64(fig)

def generate_pie_chart(category_data):
    """
    Generates a Pie Chart for category-wise spending.
    category_data: list of dicts [{'category': 'Food', 'total': 150.0}, ...]
    """
    if not category_data or all(item['total'] == 0 for item in category_data):
        return draw_empty_state_chart("Category-Wise Spending Breakdown")
        
    labels = [item['category'] for item in category_data]
    sizes = [float(item['total']) for item in category_data]
    
    fig, ax = plt.subplots(figsize=(6, 4.5))
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    
    # Set text colors
    plt.rcParams['text.color'] = TEXT_COLOR
    plt.rcParams['axes.labelcolor'] = TEXT_COLOR
    
    wedges, texts, autotexts = ax.pie(
        sizes, 
        labels=labels, 
        autopct='%1.1f%%',
        startangle=140, 
        colors=COLORS[:len(sizes)],
        wedgeprops=dict(width=0.4, edgecolor='#1e293b', linewidth=2) # Donut chart style
    )
    
    # Customize label sizes and colors
    for text in texts:
        text.set_color(TEXT_COLOR)
        text.set_fontsize(10)
    for autotext in autotexts:
        autotext.set_color('#ffffff')
        autotext.set_fontsize(9)
        autotext.set_weight('bold')
        
    ax.set_title("Category-Wise Spending Breakdown", color=TEXT_COLOR, fontsize=13, fontweight='bold', pad=15)
    return plot_to_base64(fig)

def generate_bar_chart(category_data, budget_limit=None, current_total=0):
    """
    Generates a Bar Chart comparing expense categories.
    Also shows a budget reference comparison if budget_limit is provided.
    """
    if not category_data or all(item['total'] == 0 for item in category_data):
        return draw_empty_state_chart("Expense Comparison by Category")
        
    categories = [item['category'] for item in category_data]
    amounts = [float(item['total']) for item in category_data]
    
    fig, ax = plt.subplots(figsize=(6, 4.5))
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    
    # Grid lines
    ax.grid(axis='y', linestyle='--', alpha=0.3, color=GRID_COLOR)
    ax.set_axisbelow(True)
    
    # Draw bars with rounded-like aesthetics using standard matplotlib bar
    bars = ax.bar(categories, amounts, color='#6366f1', edgecolor='#4f46e5', width=0.5, alpha=0.85)
    
    # Style different categories with different colors
    for i, bar in enumerate(bars):
        bar.set_facecolor(COLORS[i % len(COLORS)])
        bar.set_edgecolor(COLORS[i % len(COLORS)])
        
    # Text labels above the bars
    for bar in bars:
        height = bar.get_height()
        ax.annotate(f'${height:,.2f}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),  # 3 points vertical offset
                    textcoords="offset points",
                    ha='center', va='bottom', color='#94a3b8', fontsize=8, fontweight='bold')
                    
    # Draw a line for budget if set
    if budget_limit and budget_limit > 0:
        ax.axhline(y=float(budget_limit), color='#ef4444', linestyle='--', linewidth=1.5, 
                   label=f'Monthly Budget (${budget_limit:,.2f})')
        ax.legend(facecolor='#1e293b', edgecolor='#334155', labelcolor=TEXT_COLOR, loc='upper right')

    # Style axes
    ax.tick_params(colors=TEXT_COLOR, labelsize=9)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(GRID_COLOR)
    ax.spines['bottom'].set_color(GRID_COLOR)
    ax.set_ylabel("Spent Amount ($)", color=TEXT_COLOR, fontsize=10, labelpad=10)
    ax.set_title("Expense Comparison by Category", color=TEXT_COLOR, fontsize=13, fontweight='bold', pad=15)
    
    return plot_to_base64(fig)

def generate_line_chart(daily_trend_data):
    """
    Generates a Line Chart for spending trends over time.
    daily_trend_data: list of dicts [{'date': '2026-07-01', 'amount': 25.0}, ...] (sorted chronologically)
    """
    if not daily_trend_data:
        return draw_empty_state_chart("Daily Spending Trend")
        
    dates = [item['date'] for item in daily_trend_data]
    
    # Calculate cumulative total to show cumulative trend
    amounts = [float(item['amount']) for item in daily_trend_data]
    cumulative_amounts = np.cumsum(amounts)
    
    # If single day, line chart won't render line, handle beautifully
    if len(dates) == 1:
        dates = ['Start', dates[0]]
        cumulative_amounts = [0, cumulative_amounts[0]]
        
    fig, ax = plt.subplots(figsize=(6, 4.5))
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    
    # Grid lines
    ax.grid(linestyle='--', alpha=0.3, color=GRID_COLOR)
    ax.set_axisbelow(True)
    
    # Draw line and fill area below it
    ax.plot(dates, cumulative_amounts, color='#10b981', linewidth=2.5, marker='o', 
            markersize=5, markerfacecolor='#34d399', markeredgecolor='#10b981', label='Cumulative Spending')
    ax.fill_between(dates, cumulative_amounts, color='#10b981', alpha=0.15)
    
    # Rotate date labels
    plt.xticks(rotation=30, ha='right')
    
    # Style axes
    ax.tick_params(colors=TEXT_COLOR, labelsize=9)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(GRID_COLOR)
    ax.spines['bottom'].set_color(GRID_COLOR)
    ax.set_ylabel("Total Cumulative Spent ($)", color=TEXT_COLOR, fontsize=10, labelpad=10)
    ax.set_title("Spending Trend Over Month", color=TEXT_COLOR, fontsize=13, fontweight='bold', pad=15)
    
    return plot_to_base64(fig)
