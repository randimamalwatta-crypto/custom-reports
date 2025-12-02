// Copyright (c) 2025, MPRM Malwaththa and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Month Issues Summary"] = {
    "filters": [
        {
            "fieldname": "month",
            "label": "Select Month",
            "fieldtype": "Data",
            "default": "2025-08",
            "reqd": 1
        }
    ],

    formatter: function(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);

        // Header styling
        if (column.is_header) {
            return `<div style="
                font-weight:bold;
                background:#F7E4A3;
                border:1px solid black;
                padding:4px;
            ">${value}</div>`;
        }

        // Normal cell with border
        return `<div style="
            border:1px solid black;
            padding:4px;
        ">${value}</div>`;
    }
};

