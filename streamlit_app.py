\
import io
from pathlib import Path

import pandas as pd
import streamlit as st

from db import (
    init_db,
    get_connection,
    insert_project,
    insert_vendor,
    insert_equipment,
    insert_fum,
)

st.set_page_config(
    page_title="RCT TBA / FUM Tool",
    page_icon="📊",
    layout="wide",
)


# -----------------------------
# Simple Password Protection
# -----------------------------
def check_password():
    """
    Basic password gate for internal prototype deployment.
    For Streamlit Cloud, set APP_PASSWORD in .streamlit/secrets.toml or Streamlit Secrets.
    For Docker/server, set APP_PASSWORD as an environment variable.
    """
    import os

    app_password = None
    try:
        app_password = st.secrets.get("APP_PASSWORD", None)
    except Exception:
        app_password = None

    if not app_password:
        app_password = os.environ.get("APP_PASSWORD", "")

    # If no password is configured, block the app instead of exposing company data.
    if not app_password:
        st.error("APP_PASSWORD is not configured. Set it in Streamlit Secrets or as a server environment variable.")
        st.stop()

    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    if st.session_state["password_correct"]:
        return True

    st.title("RCT Internal TBA / FUM Tool")
    st.caption("Protected internal prototype")
    password = st.text_input("Password", type="password")

    if st.button("Login"):
        if password == app_password:
            st.session_state["password_correct"] = True
            st.rerun()
        else:
            st.error("Incorrect password.")

    st.stop()


check_password()

init_db()


# -----------------------------
# Helpers
# -----------------------------

def read_df(query: str, params=()):
    conn = get_connection()
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_projects():
    return read_df("SELECT * FROM projects ORDER BY id DESC")


def get_vendors(project_id=None):
    if project_id:
        return read_df("SELECT * FROM vendors WHERE project_id=? ORDER BY name", (project_id,))
    return read_df("SELECT * FROM vendors ORDER BY name")


def get_equipment(project_id=None):
    query = """
        SELECT
            e.*,
            p.name AS project_name,
            v.name AS vendor_name
        FROM equipment_items e
        LEFT JOIN projects p ON p.id = e.project_id
        LEFT JOIN vendors v ON v.id = e.vendor_id
    """
    if project_id:
        query += " WHERE e.project_id=?"
        return read_df(query + " ORDER BY v.name, e.category, e.equipment_name", (project_id,))
    return read_df(query + " ORDER BY e.id DESC")


def get_fum(project_id=None):
    query = """
        SELECT
            f.*,
            p.name AS project_name,
            v.name AS vendor_name,
            e.equipment_name,
            e.category,
            e.quantity_offered
        FROM fum_items f
        LEFT JOIN projects p ON p.id = f.project_id
        LEFT JOIN vendors v ON v.id = f.vendor_id
        LEFT JOIN equipment_items e ON e.id = f.equipment_item_id
    """
    if project_id:
        query += " WHERE f.project_id=?"
        return read_df(query + " ORDER BY v.name, e.category, e.equipment_name", (project_id,))
    return read_df(query + " ORDER BY f.id DESC")


def project_selector(label="Select project"):
    projects = get_projects()
    if projects.empty:
        st.warning("No project found. Create a project first.")
        return None, None

    options = {
        f"{row['name']} | {row['customer']} | {row['capacity_gw']} GW": int(row["id"])
        for _, row in projects.iterrows()
    }
    selected_label = st.selectbox(label, list(options.keys()))
    return options[selected_label], selected_label


def vendor_selector(project_id, label="Select vendor"):
    vendors = get_vendors(project_id)
    if vendors.empty:
        st.warning("No vendor found for this project. Create a vendor first.")
        return None, None

    options = {f"{row['name']} | {row['package_type']} | {row['offer_revision']}": int(row["id"])
               for _, row in vendors.iterrows()}
    selected_label = st.selectbox(label, list(options.keys()))
    return options[selected_label], selected_label


def equipment_selector(project_id, vendor_id=None, label="Select equipment"):
    equipment = get_equipment(project_id)
    if vendor_id:
        equipment = equipment[equipment["vendor_id"] == vendor_id]

    if equipment.empty:
        st.warning("No equipment found for this project/vendor. Create equipment first.")
        return None, None

    options = {
        f"{row['vendor_name']} | {row['category']} | {row['equipment_name']} | {row['model']}": int(row["id"])
        for _, row in equipment.iterrows()
    }
    selected_label = st.selectbox(label, list(options.keys()))
    return options[selected_label], selected_label


def add_flags(equipment_df: pd.DataFrame, fum_df: pd.DataFrame) -> pd.DataFrame:
    flags = []

    for _, row in equipment_df.iterrows():
        base = {
            "project_id": row.get("project_id"),
            "project_name": row.get("project_name"),
            "vendor_name": row.get("vendor_name"),
            "equipment_name": row.get("equipment_name"),
            "category": row.get("category"),
        }

        if pd.isna(row.get("quantity_offered")):
            flags.append({**base, "severity": "High", "flag": "Missing equipment quantity"})
        if not pd.isna(row.get("utilization_percent")) and row.get("utilization_percent") > 95:
            flags.append({**base, "severity": "High", "flag": "High utilization >95%"})
        if pd.isna(row.get("buffer_percent")) or row.get("buffer_percent") <= 0:
            flags.append({**base, "severity": "Medium", "flag": "No engineering buffer provided"})
        if str(row.get("scope_status")).lower() in ["partial", "unclear", "nan", ""]:
            flags.append({**base, "severity": "Medium", "flag": "Scope unclear or partial"})
        if str(row.get("risk_level")).lower() == "high":
            flags.append({**base, "severity": "High", "flag": "Manual high-risk item"})

    key_fum_cols = ["avg_power_kw", "max_power_kw", "cda_m3h", "pcw_m3h"]
    for _, row in fum_df.iterrows():
        base = {
            "project_id": row.get("project_id"),
            "project_name": row.get("project_name"),
            "vendor_name": row.get("vendor_name"),
            "equipment_name": row.get("equipment_name"),
            "category": row.get("category"),
        }
        missing = [col for col in key_fum_cols if pd.isna(row.get(col))]
        if missing:
            flags.append({
                **base,
                "severity": "Medium",
                "flag": f"Missing key FUM fields: {', '.join(missing)}"
            })

    if not flags:
        return pd.DataFrame(columns=[
            "project_id", "project_name", "vendor_name", "category",
            "equipment_name", "severity", "flag"
        ])

    return pd.DataFrame(flags)


def export_excel(project_id):
    equipment_df = get_equipment(project_id)
    fum_df = get_fum(project_id)
    vendors_df = get_vendors(project_id)
    flags_df = add_flags(equipment_df, fum_df)

    # FUM totals: utility x quantity_offered
    fum_totals = pd.DataFrame()
    if not fum_df.empty:
        fum_numeric_cols = [
            "avg_power_kw", "max_power_kw", "cda_m3h", "argon_slpm", "nitrogen_slpm",
            "pcw_m3h", "ro_water_m3h", "di_water_m3h", "exhaust_general_m3h",
            "exhaust_acid_m3h", "exhaust_alkali_m3h", "vacuum_m3h", "heat_load_kw"
        ]
        working = fum_df.copy()
        working["quantity_offered"] = working["quantity_offered"].fillna(1)
        for col in fum_numeric_cols:
            if col in working.columns:
                working[f"total_{col}"] = working[col].fillna(0) * working["quantity_offered"].fillna(1)

        total_cols = [c for c in working.columns if c.startswith("total_")]
        if total_cols:
            fum_totals = (
                working.groupby(["vendor_name", "category"], dropna=False)[total_cols]
                .sum()
                .reset_index()
            )

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        vendors_df.to_excel(writer, sheet_name="Vendors", index=False)
        equipment_df.to_excel(writer, sheet_name="Equipment", index=False)
        fum_df.to_excel(writer, sheet_name="FUM_Raw", index=False)
        fum_totals.to_excel(writer, sheet_name="FUM_Totals", index=False)
        flags_df.to_excel(writer, sheet_name="Issue_Flags", index=False)

        # Basic workbook formatting
        workbook = writer.book
        for ws in workbook.worksheets:
            ws.freeze_panes = "A2"
            for cell in ws[1]:
                cell.style = "Headline 3"
            for col_cells in ws.columns:
                max_len = 0
                col_letter = col_cells[0].column_letter
                for cell in col_cells:
                    value = "" if cell.value is None else str(cell.value)
                    max_len = max(max_len, len(value))
                ws.column_dimensions[col_letter].width = min(max(max_len + 2, 12), 45)

    buffer.seek(0)
    return buffer


# -----------------------------
# Sidebar
# -----------------------------

st.sidebar.title("RCT Internal Tool")
page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Projects",
        "Vendors",
        "Equipment",
        "FUM / Utilities",
        "TBA Comparison",
        "Export",
        "Seed Sample Data",
    ],
)

st.sidebar.caption("MVP-1 | SQLite prototype")


# -----------------------------
# Dashboard
# -----------------------------

if page == "Dashboard":
    st.title("RCT Vendor / TBA / FUM Comparison Tool")
    st.caption("Internal MVP-1 prototype")

    projects = get_projects()
    equipment = get_equipment()
    fum = get_fum()
    vendors = get_vendors()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Projects", len(projects))
    c2.metric("Vendors", len(vendors))
    c3.metric("Equipment Records", len(equipment))
    c4.metric("FUM Records", len(fum))

    st.subheader("Recent Projects")
    if projects.empty:
        st.info("Create a project to start.")
    else:
        st.dataframe(
            projects[["id", "name", "customer", "capacity_gw", "product_type", "project_phase", "site"]],
            use_container_width=True,
            hide_index=True,
        )

    if not equipment.empty:
        flags = add_flags(equipment, fum)
        st.subheader("Open Issue Flags")
        st.dataframe(flags, use_container_width=True, hide_index=True)


# -----------------------------
# Projects
# -----------------------------

elif page == "Projects":
    st.title("Projects")

    with st.form("add_project"):
        st.subheader("Create New Project")
        name = st.text_input("Project Name", placeholder="Example: TATA 10 GW IW OE")
        customer = st.text_input("Customer", placeholder="Example: TP Solar / TPREL")
        capacity_gw = st.number_input("Capacity GW", min_value=0.0, value=10.0, step=0.5)
        product_type = st.selectbox("Product Type", ["G12R", "G12", "M10", "Other"])
        cell_technology = st.selectbox("Cell Technology", ["TOPCon", "HJT", "PERC", "Other"])
        project_phase = st.selectbox("Project Phase", ["RFQ", "TBA", "Contracting", "Execution", "Ramp-up", "Other"])
        country = st.text_input("Country", placeholder="India")
        site = st.text_input("Site", placeholder="Odisha / Nagpur / TBD")
        notes = st.text_area("Notes")

        submitted = st.form_submit_button("Create Project")
        if submitted:
            if not name.strip():
                st.error("Project name is mandatory.")
            else:
                insert_project({
                    "name": name,
                    "customer": customer,
                    "capacity_gw": capacity_gw,
                    "product_type": product_type,
                    "cell_technology": cell_technology,
                    "project_phase": project_phase,
                    "country": country,
                    "site": site,
                    "notes": notes,
                })
                st.success("Project created. Refresh or navigate to view.")

    st.subheader("Existing Projects")
    projects = get_projects()
    st.dataframe(projects, use_container_width=True, hide_index=True)


# -----------------------------
# Vendors
# -----------------------------

elif page == "Vendors":
    st.title("Vendors / OEMs")

    project_id, project_label = project_selector("Project for vendor entry")
    if project_id:
        with st.form("add_vendor"):
            st.subheader("Add Vendor")
            name = st.text_input("Vendor Name", placeholder="JSG / Gaoce / Linton / Yujing")
            country = st.text_input("Country", placeholder="China / Germany / India")
            package_type = st.selectbox("Package Type", ["Ingot", "Wafer", "Automation", "MES", "Auxiliary", "Utility", "Mixed"])
            contact_person = st.text_input("Contact Person")
            offer_date = st.date_input("Offer Date")
            offer_revision = st.text_input("Offer Revision", placeholder="Rev.0 / Rev.A / 2026-05")
            currency = st.selectbox("Currency", ["USD", "EUR", "INR", "RMB"])
            commercial_notes = st.text_area("Commercial Notes")

            submitted = st.form_submit_button("Add Vendor")
            if submitted:
                if not name.strip():
                    st.error("Vendor name is mandatory.")
                else:
                    insert_vendor({
                        "project_id": project_id,
                        "name": name,
                        "country": country,
                        "package_type": package_type,
                        "contact_person": contact_person,
                        "offer_date": str(offer_date),
                        "offer_revision": offer_revision,
                        "currency": currency,
                        "commercial_notes": commercial_notes,
                    })
                    st.success("Vendor added.")

        st.subheader("Vendors in Selected Project")
        st.dataframe(get_vendors(project_id), use_container_width=True, hide_index=True)


# -----------------------------
# Equipment
# -----------------------------

elif page == "Equipment":
    st.title("Equipment Scope")

    project_id, project_label = project_selector("Project")
    if project_id:
        vendor_id, vendor_label = vendor_selector(project_id)
        if vendor_id:
            with st.form("add_equipment"):
                st.subheader("Add Equipment Item")
                category = st.selectbox(
                    "Category",
                    [
                        "CZ Puller", "Crucible Charging", "Hopper Charging", "Cropper",
                        "Multi-Cropper", "Squarer", "Grinding", "Gluing", "DWS",
                        "Degumming", "Wafer Cleaning", "Wafer Sorting", "AGV",
                        "ASRS", "Dust Collection", "Slurry System", "MES", "Other"
                    ]
                )
                equipment_name = st.text_input("Equipment Name", placeholder="CZ Puller / DWS / Squarer")
                model = st.text_input("Model", placeholder="Vendor model")
                c1, c2, c3 = st.columns(3)
                quantity_offered = c1.number_input("Quantity Offered", min_value=0.0, value=1.0, step=1.0)
                quantity_recommended = c2.number_input("Quantity Recommended by RCT", min_value=0.0, value=1.0, step=1.0)
                capacity_per_tool = c3.number_input("Capacity per Tool", min_value=0.0, value=0.0, step=1.0)

                c4, c5, c6 = st.columns(3)
                capacity_unit = c4.text_input("Capacity Unit", value="MW/year")
                utilization_percent = c5.number_input("Utilization %", min_value=0.0, max_value=200.0, value=90.0, step=0.1)
                buffer_percent = c6.number_input("Buffer %", min_value=0.0, max_value=100.0, value=10.0, step=0.5)

                yield_assumption_percent = st.number_input("Yield Assumption %", min_value=0.0, max_value=100.0, value=96.0, step=0.1)
                scope_status = st.selectbox("Scope Status", ["Included", "Partial", "Excluded", "Unclear"])
                risk_level = st.selectbox("Risk Level", ["Low", "Medium", "High"])

                exclusions = st.text_area("Exclusions")
                technical_parameters = st.text_area("Key Technical Parameters")
                open_issues = st.text_area("Open Issues")
                rct_comment = st.text_area("RCT Comment / Recommendation")

                submitted = st.form_submit_button("Add Equipment")
                if submitted:
                    if not equipment_name.strip():
                        st.error("Equipment name is mandatory.")
                    else:
                        insert_equipment({
                            "project_id": project_id,
                            "vendor_id": vendor_id,
                            "category": category,
                            "equipment_name": equipment_name,
                            "model": model,
                            "quantity_offered": quantity_offered,
                            "quantity_recommended": quantity_recommended,
                            "capacity_per_tool": capacity_per_tool,
                            "capacity_unit": capacity_unit,
                            "utilization_percent": utilization_percent,
                            "buffer_percent": buffer_percent,
                            "yield_assumption_percent": yield_assumption_percent,
                            "scope_status": scope_status,
                            "exclusions": exclusions,
                            "technical_parameters": technical_parameters,
                            "open_issues": open_issues,
                            "rct_comment": rct_comment,
                            "risk_level": risk_level,
                        })
                        st.success("Equipment item added.")

        st.subheader("Equipment Records")
        df = get_equipment(project_id)
        st.dataframe(df, use_container_width=True, hide_index=True)


# -----------------------------
# FUM / Utilities
# -----------------------------

elif page == "FUM / Utilities":
    st.title("FUM / Facility Utility Matrix")

    project_id, project_label = project_selector("Project")
    if project_id:
        vendor_id, vendor_label = vendor_selector(project_id)
        if vendor_id:
            equipment_id, equipment_label = equipment_selector(project_id, vendor_id)
            if equipment_id:
                with st.form("add_fum"):
                    st.subheader("Add FUM Record")

                    c1, c2, c3, c4 = st.columns(4)
                    avg_power_kw = c1.number_input("Avg Power kW", min_value=0.0, value=0.0)
                    max_power_kw = c2.number_input("Max Power kW", min_value=0.0, value=0.0)
                    voltage_v = c3.number_input("Voltage V", min_value=0.0, value=380.0)
                    frequency_hz = c4.number_input("Frequency Hz", min_value=0.0, value=50.0)

                    c5, c6, c7, c8 = st.columns(4)
                    cda_m3h = c5.number_input("CDA m³/h", min_value=0.0, value=0.0)
                    cda_pressure_bar = c6.number_input("CDA Pressure bar", min_value=0.0, value=0.0)
                    argon_slpm = c7.number_input("Argon slpm", min_value=0.0, value=0.0)
                    nitrogen_slpm = c8.number_input("Nitrogen slpm", min_value=0.0, value=0.0)

                    c9, c10, c11, c12 = st.columns(4)
                    pcw_m3h = c9.number_input("PCW m³/h", min_value=0.0, value=0.0)
                    pcw_temp_in_c = c10.number_input("PCW Temp In °C", value=0.0)
                    pcw_temp_out_c = c11.number_input("PCW Temp Out °C", value=0.0)
                    ro_water_m3h = c12.number_input("RO Water m³/h", min_value=0.0, value=0.0)

                    c13, c14, c15, c16 = st.columns(4)
                    di_water_m3h = c13.number_input("DI Water m³/h", min_value=0.0, value=0.0)
                    exhaust_general_m3h = c14.number_input("General Exhaust m³/h", min_value=0.0, value=0.0)
                    exhaust_acid_m3h = c15.number_input("Acid Exhaust m³/h", min_value=0.0, value=0.0)
                    exhaust_alkali_m3h = c16.number_input("Alkali Exhaust m³/h", min_value=0.0, value=0.0)

                    c17, c18 = st.columns(2)
                    vacuum_m3h = c17.number_input("Vacuum m³/h", min_value=0.0, value=0.0)
                    heat_load_kw = c18.number_input("Heat Load kW", min_value=0.0, value=0.0)

                    chemicals_text = st.text_area("Chemicals / Consumables Text")
                    remarks = st.text_area("Remarks")

                    submitted = st.form_submit_button("Add FUM Record")
                    if submitted:
                        insert_fum({
                            "project_id": project_id,
                            "vendor_id": vendor_id,
                            "equipment_item_id": equipment_id,
                            "avg_power_kw": avg_power_kw,
                            "max_power_kw": max_power_kw,
                            "voltage_v": voltage_v,
                            "frequency_hz": frequency_hz,
                            "cda_m3h": cda_m3h,
                            "cda_pressure_bar": cda_pressure_bar,
                            "argon_slpm": argon_slpm,
                            "nitrogen_slpm": nitrogen_slpm,
                            "pcw_m3h": pcw_m3h,
                            "pcw_temp_in_c": pcw_temp_in_c,
                            "pcw_temp_out_c": pcw_temp_out_c,
                            "ro_water_m3h": ro_water_m3h,
                            "di_water_m3h": di_water_m3h,
                            "exhaust_general_m3h": exhaust_general_m3h,
                            "exhaust_acid_m3h": exhaust_acid_m3h,
                            "exhaust_alkali_m3h": exhaust_alkali_m3h,
                            "vacuum_m3h": vacuum_m3h,
                            "heat_load_kw": heat_load_kw,
                            "chemicals_text": chemicals_text,
                            "remarks": remarks,
                        })
                        st.success("FUM record added.")

        st.subheader("FUM Records")
        fum = get_fum(project_id)
        st.dataframe(fum, use_container_width=True, hide_index=True)

        if not fum.empty:
            st.subheader("Estimated Utility Totals by Vendor and Category")
            numeric_cols = [
                "avg_power_kw", "max_power_kw", "cda_m3h", "argon_slpm", "nitrogen_slpm",
                "pcw_m3h", "ro_water_m3h", "di_water_m3h", "exhaust_general_m3h",
                "exhaust_acid_m3h", "exhaust_alkali_m3h", "vacuum_m3h", "heat_load_kw"
            ]
            work = fum.copy()
            work["quantity_offered"] = work["quantity_offered"].fillna(1)
            for col in numeric_cols:
                work[f"total_{col}"] = work[col].fillna(0) * work["quantity_offered"]
            total_cols = [c for c in work.columns if c.startswith("total_")]
            totals = work.groupby(["vendor_name", "category"], dropna=False)[total_cols].sum().reset_index()
            st.dataframe(totals, use_container_width=True, hide_index=True)


# -----------------------------
# TBA Comparison
# -----------------------------

elif page == "TBA Comparison":
    st.title("TBA Side-by-Side Comparison")

    project_id, project_label = project_selector("Project")
    if project_id:
        equipment = get_equipment(project_id)
        fum = get_fum(project_id)

        if equipment.empty:
            st.info("No equipment records available for comparison.")
        else:
            st.subheader("Equipment Comparison")
            selected_categories = st.multiselect(
                "Filter categories",
                sorted(equipment["category"].dropna().unique().tolist()),
                default=sorted(equipment["category"].dropna().unique().tolist()),
            )

            filtered = equipment[equipment["category"].isin(selected_categories)] if selected_categories else equipment

            compare_cols = [
                "vendor_name", "category", "equipment_name", "model",
                "quantity_offered", "quantity_recommended", "capacity_per_tool",
                "capacity_unit", "total_capacity", "utilization_percent",
                "buffer_percent", "yield_assumption_percent", "scope_status",
                "risk_level", "open_issues", "rct_comment"
            ]
            st.dataframe(filtered[compare_cols], use_container_width=True, hide_index=True)

            st.subheader("Automatic Issue Flags")
            flags = add_flags(equipment, fum)
            st.dataframe(flags, use_container_width=True, hide_index=True)

            if not fum.empty:
                st.subheader("FUM Comparison")
                fum_cols = [
                    "vendor_name", "category", "equipment_name", "quantity_offered",
                    "avg_power_kw", "max_power_kw", "cda_m3h", "argon_slpm",
                    "nitrogen_slpm", "pcw_m3h", "ro_water_m3h", "di_water_m3h",
                    "exhaust_general_m3h", "heat_load_kw", "remarks"
                ]
                st.dataframe(fum[fum_cols], use_container_width=True, hide_index=True)


# -----------------------------
# Export
# -----------------------------

elif page == "Export":
    st.title("Export")

    project_id, project_label = project_selector("Project")
    if project_id:
        st.write(f"Selected: **{project_label}**")

        excel_file = export_excel(project_id)
        st.download_button(
            label="Download Excel Export",
            data=excel_file,
            file_name="rct_tba_fum_export.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        st.info("Export includes Vendors, Equipment, FUM raw data, FUM totals, and Issue Flags.")


# -----------------------------
# Seed Sample Data
# -----------------------------

elif page == "Seed Sample Data":
    st.title("Seed Sample Data")

    st.warning("This inserts sample records into the SQLite database. Use only for demo/testing.")

    if st.button("Insert Sample TATA 10 GW Data"):
        insert_project({
            "name": "TATA 10 GW IW OE",
            "customer": "TP Solar / TPREL",
            "capacity_gw": 10.0,
            "product_type": "G12R",
            "cell_technology": "TOPCon",
            "project_phase": "TBA",
            "country": "India",
            "site": "Odisha / Andhra Pradesh TBD",
            "notes": "Sample project for MVP testing.",
        })

        projects = get_projects()
        project_id = int(projects.iloc[0]["id"])

        for vendor in [
            {"name": "JSG", "country": "China", "package_type": "Ingot", "offer_revision": "Sample Rev.1", "currency": "USD"},
            {"name": "Gaoce", "country": "China", "package_type": "Wafer", "offer_revision": "Sample Rev.1", "currency": "USD"},
            {"name": "Yujing", "country": "China", "package_type": "Shaping/Wafer", "offer_revision": "Sample Rev.1", "currency": "USD"},
        ]:
            insert_vendor({
                "project_id": project_id,
                "name": vendor["name"],
                "country": vendor["country"],
                "package_type": vendor["package_type"],
                "contact_person": "",
                "offer_date": "",
                "offer_revision": vendor["offer_revision"],
                "currency": vendor["currency"],
                "commercial_notes": "Sample vendor created for prototype testing.",
            })

        vendors = get_vendors(project_id)
        vendor_map = {row["name"]: int(row["id"]) for _, row in vendors.iterrows()}

        sample_equipment = [
            ("JSG", "CZ Puller", "CZ Puller", "TDR160P-ZJS", 534, 534, 25.27, "MW/year", 97.3, 10, 96, "Included", "High"),
            ("Gaoce", "DWS", "Diamond Wire Saw", "WSA1", 100, 100, 136.8, "MW/year", 96.8, 10, 96, "Included", "Medium"),
            ("Yujing", "Squarer", "Squarer", "DCS950", 18, 18, 1139.47, "MW/year", 90.0, 15, 99, "Partial", "Medium"),
            ("Yujing", "Grinding", "Grinder", "HMS950", 31, 31, 635.06, "MW/year", 92.3, 15, 99.2, "Partial", "Medium"),
        ]

        for vname, category, ename, model, qty, qty_rec, cap, unit, util, buffer, yld, scope, risk in sample_equipment:
            insert_equipment({
                "project_id": project_id,
                "vendor_id": vendor_map[vname],
                "category": category,
                "equipment_name": ename,
                "model": model,
                "quantity_offered": qty,
                "quantity_recommended": qty_rec,
                "capacity_per_tool": cap,
                "capacity_unit": unit,
                "utilization_percent": util,
                "buffer_percent": buffer,
                "yield_assumption_percent": yld,
                "scope_status": scope,
                "exclusions": "Sample exclusion text.",
                "technical_parameters": "Sample technical basis.",
                "open_issues": "Clarify final utility basis and scope boundaries.",
                "rct_comment": "Sample RCT comment. To be validated against RFQ and vendor offer.",
                "risk_level": risk,
            })

        equipment = get_equipment(project_id)
        for _, row in equipment.iterrows():
            if row["category"] == "CZ Puller":
                insert_fum({
                    "project_id": project_id,
                    "vendor_id": int(row["vendor_id"]),
                    "equipment_item_id": int(row["id"]),
                    "avg_power_kw": 100,
                    "max_power_kw": 260,
                    "voltage_v": 380,
                    "frequency_hz": 50,
                    "cda_m3h": 0.25,
                    "cda_pressure_bar": 6,
                    "argon_slpm": 100,
                    "nitrogen_slpm": 0,
                    "pcw_m3h": 23,
                    "pcw_temp_in_c": 28,
                    "pcw_temp_out_c": 33,
                    "ro_water_m3h": 0,
                    "di_water_m3h": 0,
                    "exhaust_general_m3h": 12,
                    "exhaust_acid_m3h": 0,
                    "exhaust_alkali_m3h": 0,
                    "vacuum_m3h": 0,
                    "heat_load_kw": 100,
                    "chemicals_text": "Argon 5N required.",
                    "remarks": "Sample puller FUM values.",
                })
            else:
                insert_fum({
                    "project_id": project_id,
                    "vendor_id": int(row["vendor_id"]),
                    "equipment_item_id": int(row["id"]),
                    "avg_power_kw": 50,
                    "max_power_kw": 80,
                    "voltage_v": 380,
                    "frequency_hz": 50,
                    "cda_m3h": 5,
                    "cda_pressure_bar": 6,
                    "argon_slpm": 0,
                    "nitrogen_slpm": 10,
                    "pcw_m3h": 2,
                    "pcw_temp_in_c": 25,
                    "pcw_temp_out_c": 30,
                    "ro_water_m3h": 0,
                    "di_water_m3h": 0,
                    "exhaust_general_m3h": 100,
                    "exhaust_acid_m3h": 0,
                    "exhaust_alkali_m3h": 0,
                    "vacuum_m3h": 0,
                    "heat_load_kw": 50,
                    "chemicals_text": "To be confirmed by vendor.",
                    "remarks": "Sample downstream FUM values.",
                })

        st.success("Sample data inserted. Go to Dashboard or TBA Comparison.")
