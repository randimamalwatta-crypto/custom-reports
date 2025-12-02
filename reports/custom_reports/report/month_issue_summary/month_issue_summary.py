# Copyright (c) 2025, MPRM Malwaththa and contributors
# For license information, please see license.txt

# import frappe
import frappe
from frappe.utils import get_last_day
from datetime import datetime
import calendar

def execute(filters=None):

    # ----------------------------------------
    # 1️⃣ READ FILTERS
    # ----------------------------------------
    month = filters.get("month")
    department_filter = filters.get("department")   # must match filter fieldname

    if not month:
        frappe.throw("Please select a Month")

    # ----------------------------------------
    # Convert month name to month number
    # ----------------------------------------
    month_number = list(calendar.month_name).index(month)  # "August" -> 8
    year = datetime.today().year

    start_date = f"{year}-{month_number:02d}-01"
    end_date = get_last_day(start_date)

    # ----------------------------------------
    # 2️⃣ BUILD SQL CONDITIONS
    # ----------------------------------------
    conditions = """
        se.purpose = 'Material Issue'
        AND se.posting_date BETWEEN %(start)s AND %(end)s
    """
    params = {
        "start": start_date,
        "end": end_date,
    }

    if department_filter:
        conditions += " AND se.custom_branch = %(department)s"
        params["department"] = department_filter

    # ----------------------------------------
    # FETCH DATA
    # ----------------------------------------
    records = frappe.db.sql(
        f"""
        SELECT
            se.posting_date,
            se.name AS gin,
            se.custom_branch AS department,
            se.total_outgoing_value AS amount,
            se.remarks AS description
        FROM `tabStock Entry` se
        WHERE {conditions}
        ORDER BY se.custom_branch ASC, se.posting_date ASC
        """,
        params,
        as_dict=True
    )

    # ----------------------------------------
    # COLUMNS
    # ----------------------------------------
    columns = [
       
	    #{"label": "No", "fieldname": "no", "fieldtype": "Data", "width": 40, "bold": 1},
	    {"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 90, "bold": 1},
	    {"label": "GIN", "fieldname": "gin", "fieldtype": "Link", "options": "Stock Entry", "width": 120, "bold": 1},
	    {"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 160, "bold": 1},
	    {"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 200, "bold": 1},
	    {"label": "Amount", "fieldname": "amount", "fieldtype": "Data", "width": 110, "bold": 1, "align": "right"},
	    {"label": "Total Amount", "fieldname": "dept_total", "fieldtype": "Data", "width": 120, "bold": 1, "align": "right"}
	   
    ]

    # ----------------------------------------
    # BUILD DATA ROWS + SUBTOTALS
    # ----------------------------------------
    data = []
    total_monthly = 0
    department_total = 0
    current_department = None
    row_no = 1

    for r in records:

        # If department changes → subtotal row
        if current_department and r.department != current_department:
            data.append({
                "no": "",
                "posting_date": "",
                "gin": "",
                "department": "",
                "description": f"TOTAL for {current_department}",
                "amount": "",
                "dept_total": f"{department_total:.2f}" if department_total else "",
                "bold": 1
            })
            department_total = 0

        current_department = r.department

        amount = r.amount or 0
        department_total += amount
        total_monthly += amount

        # Main item row
        data.append({
            "no": row_no,
            "posting_date": r.posting_date,
            "gin": r.gin,
            "department": r.department,
            "description": r.description,
            "amount": f"{amount:.2f}" if amount else "",
            "dept_total": ""
        })

        row_no += 1

    # Final department subtotal
    if current_department:
        data.append({
            "no": "",
            "posting_date": "",
            "gin": "",
            "department": "",
            "description": f"TOTAL for {current_department}",
            "amount": "",
            "dept_total": f"{department_total:.2f}" if department_total else "",
            "bold": 1
        })

    # Monthly total
    data.append({
        "no": "",
        "posting_date": "",
        "gin": "",
        "department": "",
        "description": "MONTHLY TOTAL",
        "amount": "",
        "dept_total": f"{total_monthly:.2f}" if total_monthly else "",
        "bold": 1
    })

    return columns, data
