frappe.query_reports["Ex Report"] = {
    "filters": [
        {
            "fieldname": "month",
            "label": "Select Month",
            "fieldtype": "Select",
            "options": [
                "January","February","March","April","May","June",
                "July","August","September","October","November","December"
            ],
            "default": "January",
            "reqd": 1
        }
    ],

    onload: function (report) {
        // Remove existing button (avoid duplicate)
        report.page.clear_actions();

        // Add Print PDF Button
        report.page.add_inner_button("Print PDF", function () {

            let month = report.get_values().month;

            frappe.call({
                method: "reports.custom_reports.report.ex_report.ex_report.print_pdf",
                args: { month: month },

                callback: function (r) {
                    if (r.message) {
                        window.open(r.message);  // Open PDF
                    }
                }
            });

        });
    }
};

