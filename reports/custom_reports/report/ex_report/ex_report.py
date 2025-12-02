# Copyright (c) 2025
# For license information, please see license.txt

# Copyright (c) 2025
# For license information, please see license.txt

import frappe
from frappe.utils.pdf import get_pdf
from frappe.utils import get_last_day
from datetime import datetime
import calendar
from frappe.utils.pdf import get_pdf


# ---------------------------------------------------------
# SCRIPT REPORT EXECUTE FUNCTION  (Table Data)
# ---------------------------------------------------------

def execute(filters=None):

    month = filters.get("month")
    department_filter = filters.get("department")

    if not month:
        frappe.throw("Please select a Month")

    month_number = list(calendar.month_name).index(month)
    year = datetime.today().year

    start_date = f"{year}-{month_number:02d}-01"
    end_date = get_last_day(start_date)

    conditions = """
        se.purpose = 'Material Issue'
        AND se.posting_date BETWEEN %(start)s AND %(end)s
    """

    params = {"start": start_date, "end": end_date}

    if department_filter:
        conditions += " AND se.custom_branch = %(department)s"
        params["department"] = department_filter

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
        as_dict=True,
    )

    columns = [
        {"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
        {"label": "GIN", "fieldname": "gin", "fieldtype": "Link", "options": "Stock Entry", "width": 120},
        {"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 160},
        {"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 200},
        {"label": "Amount", "fieldname": "amount", "fieldtype": "Data", "width": 110, "align": "right"},
        {"label": "Total Amount", "fieldname": "dept_total", "fieldtype": "Data", "width": 120, "align": "right"},
    ]

    data = []
    total_monthly = 0
    department_total = 0
    current_department = None

    for r in records:
        if current_department and r.department != current_department:
            data.append({
                "posting_date": "",
                "gin": "",
                "department": "",
                "description": f"TOTAL for {current_department}",
                "amount": "",
                "dept_total": f"{department_total:.2f}",
                "bold": 1,
            })
            department_total = 0

        current_department = r.department
        amount = r.amount or 0

        department_total += amount
        total_monthly += amount

        data.append({
            "posting_date": r.posting_date,
            "gin": r.gin,
            "department": r.department,
            "description": r.description,
            "amount": f"{amount:.2f}",
            "dept_total": "",
        })

    if current_department:
        data.append({
            "posting_date": "",
            "gin": "",
            "department": "",
            "description": f"TOTAL for {current_department}",
            "amount": "",
            "dept_total": f"{department_total:.2f}",
            "bold": 1,
        })

    data.append({
        "posting_date": "",
        "gin": "",
        "department": "",
        "description": "MONTHLY TOTAL",
        "amount": "",
        "dept_total": f"{total_monthly:.2f}",
        "bold": 1,
    })

    return columns, data


# ---------------------------------------------------------
# CUSTOM PDF FUNCTION (Called from JS button)
# ---------------------------------------------------------

@frappe.whitelist()
def print_pdf(month):

    # Render HTML template
    html = frappe.render_template(
        "reports/custom_reports/report/ex_report/print_template.html",
        {"month": month}
    )

    # Generate PDF
    pdf_content = get_pdf(html)

    file_name = f"Ex_Report_{month}.pdf"

    # Create File record
    file_doc = frappe.get_doc({
        "doctype": "File",
        "file_name": file_name,
        "content": pdf_content,
        "is_private": 0
    })

    file_doc.save(ignore_permissions=True)

    return file_doc.file_url



