// Main JavaScript file for Smart Expense Tracker

document.addEventListener('DOMContentLoaded', function() {
    // 1. Auto-dismiss flash alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });

    // 2. Real-time table searching/filtering on expense page
    const searchInput = document.getElementById('expenseSearch');
    const categoryFilter = document.getElementById('expenseCategoryFilter');
    const expenseTableBody = document.getElementById('expenseTableBody');

    if (searchInput || categoryFilter) {
        const filterTable = function() {
            const query = searchInput ? searchInput.value.toLowerCase() : '';
            const selectedCategory = categoryFilter ? categoryFilter.value.toLowerCase() : '';
            const rows = expenseTableBody ? expenseTableBody.querySelectorAll('tr') : [];

            rows.forEach(function(row) {
                const desc = row.querySelector('.expense-desc') ? row.querySelector('.expense-desc').textContent.toLowerCase() : '';
                const categoryBadge = row.querySelector('.badge-category') ? row.querySelector('.badge-category').textContent.toLowerCase() : '';
                const amount = row.querySelector('.expense-amount') ? row.querySelector('.expense-amount').textContent.toLowerCase() : '';
                const date = row.querySelector('.expense-date') ? row.querySelector('.expense-date').textContent.toLowerCase() : '';
                
                const matchesSearch = desc.includes(query) || amount.includes(query) || date.includes(query) || categoryBadge.includes(query);
                const matchesCategory = selectedCategory === '' || categoryBadge === selectedCategory;

                if (matchesSearch && matchesCategory) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        };

        if (searchInput) {
            searchInput.addEventListener('input', filterTable);
        }
        if (categoryFilter) {
            categoryFilter.addEventListener('change', filterTable);
        }
    }

    // 3. Confirm Delete helper
    window.confirmDelete = function(expenseId, amount, category) {
        if (confirm(`Are you sure you want to delete the expense of $${amount} for ${category}?`)) {
            const form = document.createElement('form');
            form.method = 'POST';
            form.action = `/delete-expense/${expenseId}`;
            document.body.appendChild(form);
            form.submit();
        }
    };
    
    // 4. Live validation and warnings on add-expense amount
    const amountInput = document.getElementById('amount');
    const categorySelect = document.getElementById('category');
    if (amountInput && categorySelect) {
        amountInput.addEventListener('input', function() {
            const val = parseFloat(amountInput.value);
            if (val <= 0) {
                amountInput.classList.add('is-invalid');
            } else {
                amountInput.classList.remove('is-invalid');
            }
        });
    }
});
