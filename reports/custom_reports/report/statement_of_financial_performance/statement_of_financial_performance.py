# Copyright (c) 2025, MPRM Malwaththa and contributors
# For license information, please see license.txt

# import frappe
# statement_of_financial_performance.py
import frappe
from datetime import date

def _prev_period(from_date, to_date):
    # subtract one year, handling leap day by fallback to Feb 28
    try:
        prev_from = from_date.replace(year=from_date.year - 1)
        prev_to = to_date.replace(year=to_date.year - 1)
    except ValueError:
        # handle Feb 29 case
        prev_from = from_date.replace(year=from_date.year - 1, day=28)
        prev_to = to_date.replace(year=to_date.year - 1, day=28)
    return prev_from, prev_to

def get_accounts_matching(patterns):
    """
    patterns: list of strings; for each we do a LIKE '%pattern%' search on Account.name
    returns deduplicated list of account names that match any pattern
    """
    if not patterns:
        return []
    where_clauses = []
    params = []
    for p in patterns:
        where_clauses.append("name LIKE %s")
        params.append("%%%s%%" % p)
    sql = "SELECT name FROM `tabAccount` WHERE ({})".format(" OR ".join(where_clauses))
    res = frappe.db.sql(sql, params)
    return [r[0] for r in res]

def sum_gl(account_list, from_date, to_date, sign='credit_minus_debit'):
    """
    sign:
      - 'credit_minus_debit' for income-like (credit positive)
      - 'debit_minus_credit' for expense-like (debit positive)
    """
    if not account_list:
        return 0.0
    placeholders = ",".join(["%s"] * len(account_list))
    sql = f"""
        SELECT
            COALESCE(SUM(credit),0) as total_credit,
            COALESCE(SUM(debit),0) as total_debit
        FROM `tabGL Entry`
        WHERE account IN ({placeholders})
          AND posting_date BETWEEN %s AND %s
          AND is_cancelled = 0
    """
    params = account_list + [from_date, to_date]
    res = frappe.db.sql(sql, params, as_dict=True)
    if not res:
        return 0.0
    total_credit = res[0].total_credit or 0.0
    total_debit = res[0].total_debit or 0.0
    if sign == 'credit_minus_debit':
        return float(total_credit - total_debit)
    else:
        return float(total_debit - total_credit)

def execute(filters=None):
    if not filters:
        filters = {}
    company = filters.get("company")
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    if not (company and from_date and to_date):
        frappe.throw("Please select Company, From Date and To Date")

    # convert to date objects
    from_date = frappe.utils.getdate(from_date)
    to_date = frappe.utils.getdate(to_date)
    prev_from, prev_to = _prev_period(from_date, to_date)

    # -----------------------
    # ACCOUNT MAPPING
    # Update the patterns below if your account names differ.
    # Each mapping has:
    #   - patterns: list of substrings to search in Account.name
    #   - type: 'income' or 'expense' -> determines sign used when summing GL
    # -----------------------
    ACCOUNT_MAP = {
        # REVENUE - CURRENT
        "Revenue from Non Exchange Transactions - Current": {
            "patterns": [
                "Government Grants-Recurrent",
                "UGC Grants-Bursary",
                "Government Grants Recurrent",
                "UGC Grants"
            ],
            "type": "income"
        },
        "Revenue from Exchange Transactions - Current": {
            "patterns": [
                "Generated Fund-Recurren",
                "Generated Fund-Recurring",
                "Generated Fund-Recurren",  # slightly different spellings
                "Interest Income",
                "Other Income",
                "Actuarial Gain",
                "Fixed Assets Disposal Profit",
                "Disposal Gain"
            ],
            "type": "income"
        },

        # REVENUE - CAPITAL
        "Revenue from Non Exchange Transactions - Capital": {
            "patterns": [
                "Government Grants-Capital",
                "Project Grant",
                "Donation",
                "AHEAD Grant",
                "Govt Grant for Capital",
                "Project Grant for Capital"
            ],
            "type": "income"
        },
        "Revenue from Exchange Transactions - Capital": {
            "patterns": [
                "Generated Fund-Capital",
                "Transferred from DF",
                "Revenue from Extension Programme",
                "Revenue from Projects",
                "Rent from Properties",
                "Examination Income"
            ],
            "type": "income"
        },

        # OPERATING EXPENDITURE - CURRENT (breakdown lines shown in report)
        "Personal Emoluments": {
            "patterns": ["Personal Emoluments", "Salaries & Wages", "Salaries & Wages-Non", "Salaries & Wages - UCSC"],
            "type": "expense"
        },
        "Travelling Expenses": {
            "patterns": ["Travelling", "Travel Expenses", "Travelling Expenses"],
            "type": "expense"
        },
        "Supplies": {
            "patterns": ["Supplies"],
            "type": "expense"
        },
        "Contractual Services": {
            "patterns": ["Contractual Services", "Contractual"],
            "type": "expense"
        },
        "Retirement Benefits": {
            "patterns": ["Retirement Benefits", "Retirement"],
            "type": "expense"
        },
        "Other Recurrent Expenses": {
            "patterns": ["Other Recurrent", "Other Expenses", "Other Allowances"],
            "type": "expense"
        },
        "Mahapola & Bursary Payment": {
            "patterns": ["Bursary", "Mahapola", "UGC Grants-Bursary"],
            "type": "expense"
        },
        "Exchange Loss": {
            "patterns": ["Exchange Loss"],
            "type": "expense"
        },
        "Disposal Loss": {
            "patterns": ["Disposal Loss", "Fixed Assets Disposal Loss"],
            "type": "expense"
        },
        "Actuarial Loss": {
            "patterns": ["Actuarial Loss"],
            "type": "expense"
        },

        # NON OPERATING EXPENSE
        "Depreciation & Amortization Expenses": {
            "patterns": ["Depreciation", "Amortization", "Amortisation"],
            "type": "expense"
        }
    }

    # -----------------------
    # Resolve patterns to actual account lists
    # -----------------------
    resolved_accounts = {}
    for row_name, cfg in ACCOUNT_MAP.items():
        patterns = cfg.get("patterns", [])
        matches = get_accounts_matching(patterns)
        resolved_accounts[row_name] = {
            "accounts": matches,
            "type": cfg.get("type", "income")
        }

    # -----------------------
    # Calculate amounts for current and previous periods
    # -----------------------
    amounts_current = {}
    amounts_prev = {}
    for name, info in resolved_accounts.items():
        accounts = info["accounts"]
        typ = info["type"]
        sign = 'credit_minus_debit' if typ == 'income' else 'debit_minus_credit'
        val_curr = sum_gl(accounts, from_date, to_date, sign=sign)
        val_prev = sum_gl(accounts, prev_from, prev_to, sign=sign)
        amounts_current[name] = val_curr
        amounts_prev[name] = val_prev

    # -----------------------
    # Compose the report rows & group totals just like the printed statement
    # -----------------------
    rows = []
    def add_row(label, curr, prev, bold=False):
        rows.append({
            "description": label,
            "current": curr,
            "previous": prev,
            "bold": bold
        })

    # Revenue - Current
    add_row("Revenue", "", "", bold=True)
    add_row("Revenue from Non Exchange Transactions - Current", "", "")
    add_row("  Government Grant for Recurrent Expenditure", amounts_current.get("Revenue from Non Exchange Transactions - Current", 0.0), amounts_prev.get("Revenue from Non Exchange Transactions - Current", 0.0))
    # Here we assumed bursary included in same mapping; add a separate row if you prefer
    add_row("  Grant for Student Bursary", 0.0, 0.0)  # if bursary stored separately change mapping
    total_rev_non_exchange_curr = amounts_current.get("Revenue from Non Exchange Transactions - Current", 0.0)
    total_rev_non_exchange_prev = amounts_prev.get("Revenue from Non Exchange Transactions - Current", 0.0)
    add_row("Total Revenue from Non Exchange Transactions - Current", total_rev_non_exchange_curr, total_rev_non_exchange_prev, bold=True)

    # Revenue from Exchange - Current
    add_row("Revenue from Exchange Transactions - Current", "", "")
    add_row("  Generated Fund Transfer from Other Units", amounts_current.get("Revenue from Exchange Transactions - Current", 0.0), amounts_prev.get("Revenue from Exchange Transactions - Current", 0.0))
    # (split lines like interest, other income)
    # Try to break into sub-lines if needed:
    add_row("  Interest Income", 0.0, 0.0)
    add_row("  Other Income", 0.0, 0.0)
    add_row("  Actuarial Gain", 0.0, 0.0)
    add_row("  Disposal gain", 0.0, 0.0)
    total_rev_exchange_curr = amounts_current.get("Revenue from Exchange Transactions - Current", 0.0)
    total_rev_exchange_prev = amounts_prev.get("Revenue from Exchange Transactions - Current", 0.0)
    add_row("Total Revenue from Exchange Transactions - Current", total_rev_exchange_curr, total_rev_exchange_prev, bold=True)

    # Total Revenue - Current
    total_revenue_current = total_rev_non_exchange_curr + total_rev_exchange_curr
    total_revenue_prev = total_rev_non_exchange_prev + total_rev_exchange_prev
    add_row("Total Revenue - Current", total_revenue_current, total_revenue_prev, bold=True)

    # Revenue - Capital
    add_row("Revenue from Non Exchange Transactions - Capital", "", "")
    add_row("  Government Grant for Capital Expenditure", amounts_current.get("Revenue from Non Exchange Transactions - Capital", 0.0), amounts_prev.get("Revenue from Non Exchange Transactions - Capital", 0.0))
    add_row("  Project Grant for Capital Expenditure", 0.0, 0.0)
    add_row("  Donation Received", 0.0, 0.0)
    add_row("  AHEAD Grant", 0.0, 0.0)
    total_rev_non_exchange_cap_curr = amounts_current.get("Revenue from Non Exchange Transactions - Capital", 0.0)
    total_rev_non_exchange_cap_prev = amounts_prev.get("Revenue from Non Exchange Transactions - Capital", 0.0)
    add_row("Total Revenue from Non Exchange Transactions - Capital", total_rev_non_exchange_cap_curr, total_rev_non_exchange_cap_prev, bold=True)

    add_row("Revenue from Exchange Transactions - Capital", "", "")
    add_row("  Transfered from DF", amounts_current.get("Revenue from Exchange Transactions - Capital", 0.0), amounts_prev.get("Revenue from Exchange Transactions - Capital", 0.0))
    total_rev_exchange_cap_curr = amounts_current.get("Revenue from Exchange Transactions - Capital", 0.0)
    total_rev_exchange_cap_prev = amounts_prev.get("Revenue from Exchange Transactions - Capital", 0.0)
    add_row("Total Revenue from Exchange Transactions - Capital", total_rev_exchange_cap_curr, total_rev_exchange_cap_prev, bold=True)

    total_revenue_cap_curr = total_rev_non_exchange_cap_curr + total_rev_exchange_cap_curr
    total_revenue_cap_prev = total_rev_non_exchange_cap_prev + total_rev_exchange_cap_prev
    add_row("Total Revenue - Capital", total_revenue_cap_curr, total_revenue_cap_prev, bold=True)

    # Grand Total Revenue
    grand_total_revenue_curr = total_revenue_current + total_revenue_cap_curr
    grand_total_revenue_prev = total_revenue_prev + total_revenue_cap_prev
    add_row("Total Revenue", grand_total_revenue_curr, grand_total_revenue_prev, bold=True)

    # Operating Expenditure - Current (breakdown)
    add_row("", "", "")  # spacer
    add_row("Operating Expenditure - Current", "", "", bold=True)
    # list the expense lines in the order shown
    op_lines = [
        "Personal Emoluments", "Travelling Expenses", "Supplies", "Contractual Services",
        "Retirement Benefits", "Other Recurrent Expenses", "Mahapola & Bursary Payment",
        "Exchange Loss", "Disposal Loss", "Actuarial Loss"
    ]
    total_operating_curr = 0.0
    total_operating_prev = 0.0
    for line in op_lines:
        curr = amounts_current.get(line, 0.0)
        prev = amounts_prev.get(line, 0.0)
        add_row(f"  {line}", curr, prev)
        total_operating_curr += curr
        total_operating_prev += prev
    add_row("Total Operating Expenditure - Current", total_operating_curr, total_operating_prev, bold=True)

    # Non Operating Expenditure
    nonop_curr = amounts_current.get("Depreciation & Amortization Expenses", 0.0)
    nonop_prev = amounts_prev.get("Depreciation & Amortization Expenses", 0.0)
    add_row("Non Operating Expenditure", "", "")
    add_row("  Depreciation & Amortization Expenses", nonop_curr, nonop_prev)
    add_row("Total Non Operating Expenditure", nonop_curr, nonop_prev, bold=True)

    # Total Expenses
    total_expenses_curr = total_operating_curr + nonop_curr
    total_expenses_prev = total_operating_prev + nonop_prev
    add_row("Total Expenses", total_expenses_curr, total_expenses_prev, bold=True)

    # Total Surplus/(Deficit) for the Year
    total_surplus_curr = grand_total_revenue_curr - total_expenses_curr
    total_surplus_prev = grand_total_revenue_prev - total_expenses_prev
    add_row("Total Surplus / (Deficit) for the Year", total_surplus_curr, total_surplus_prev, bold=True)

    # Current Surplus/(Deficit) for the Year
    current_surplus_curr = total_revenue_current - total_operating_curr - nonop_curr
    current_surplus_prev = total_revenue_prev - total_operating_prev - nonop_prev
    add_row("Current Surplus/ (Deficit) for the Year", current_surplus_curr, current_surplus_prev)

    # Capital Surplus/(Deficit) for the Year
    capital_surplus_curr = total_revenue_cap_curr  # minus capital expenditures if any (not mapped here)
    capital_surplus_prev = total_revenue_cap_prev
    add_row("Capital Surplus/ (Deficit) for the Year", capital_surplus_curr, capital_surplus_prev)

    # -----------------------
    # Build columns
    # -----------------------
    label_curr = f"{to_date.year}"
    label_prev = f"{to_date.year - 1} Re-stated"

    columns = [
        {"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 500},
        {"label": label_curr + " (Rs)", "fieldname": "current", "fieldtype": "Currency", "width": 150},
        {"label": label_prev + " (Rs)", "fieldname": "previous", "fieldtype": "Currency", "width": 150}
    ]

    # Convert rows to data list for the report UI
    data = []
    for r in rows:
        # if boolean bold we can pass that as extra (UI customization can use it)
        data.append({
            "description": ("<b>{}</b>".format(r["description"]) if r.get("bold") else r["description"]),
            "current": r["current"],
            "previous": r["previous"]
        })

    return columns, data

