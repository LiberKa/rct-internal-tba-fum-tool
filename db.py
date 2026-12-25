import sqlite3
from datetime import UTC, datetime
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "rct_tba_fum_tool.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        customer TEXT,
        capacity_gw REAL,
        product_type TEXT,
        cell_technology TEXT,
        project_phase TEXT,
        country TEXT,
        site TEXT,
        notes TEXT,
        created_at TEXT,
        updated_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS vendors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        country TEXT,
        package_type TEXT,
        contact_person TEXT,
        offer_date TEXT,
        offer_revision TEXT,
        currency TEXT,
        commercial_notes TEXT,
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY(project_id) REFERENCES projects(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS equipment_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        vendor_id INTEGER NOT NULL,
        category TEXT,
        equipment_name TEXT NOT NULL,
        model TEXT,
        quantity_offered REAL,
        quantity_recommended REAL,
        capacity_per_tool REAL,
        capacity_unit TEXT,
        total_capacity REAL,
        utilization_percent REAL,
        buffer_percent REAL,
        yield_assumption_percent REAL,
        scope_status TEXT,
        exclusions TEXT,
        technical_parameters TEXT,
        open_issues TEXT,
        rct_comment TEXT,
        risk_level TEXT,
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY(project_id) REFERENCES projects(id),
        FOREIGN KEY(vendor_id) REFERENCES vendors(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS fum_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        vendor_id INTEGER NOT NULL,
        equipment_item_id INTEGER NOT NULL,
        avg_power_kw REAL,
        max_power_kw REAL,
        voltage_v REAL,
        frequency_hz REAL,
        cda_m3h REAL,
        cda_pressure_bar REAL,
        argon_slpm REAL,
        nitrogen_slpm REAL,
        pcw_m3h REAL,
        pcw_temp_in_c REAL,
        pcw_temp_out_c REAL,
        ro_water_m3h REAL,
        di_water_m3h REAL,
        exhaust_general_m3h REAL,
        exhaust_acid_m3h REAL,
        exhaust_alkali_m3h REAL,
        vacuum_m3h REAL,
        heat_load_kw REAL,
        chemicals_text TEXT,
        remarks TEXT,
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY(project_id) REFERENCES projects(id),
        FOREIGN KEY(vendor_id) REFERENCES vendors(id),
        FOREIGN KEY(equipment_item_id) REFERENCES equipment_items(id)
    )
    """)

    conn.commit()
    conn.close()


def now_iso():
    return datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


def insert_project(data):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO projects (
            name, customer, capacity_gw, product_type, cell_technology,
            project_phase, country, site, notes, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["name"], data.get("customer"), data.get("capacity_gw"), data.get("product_type"),
        data.get("cell_technology"), data.get("project_phase"), data.get("country"),
        data.get("site"), data.get("notes"), now_iso(), now_iso()
    ))
    conn.commit()
    conn.close()


def insert_vendor(data):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO vendors (
            project_id, name, country, package_type, contact_person,
            offer_date, offer_revision, currency, commercial_notes,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["project_id"], data["name"], data.get("country"), data.get("package_type"),
        data.get("contact_person"), data.get("offer_date"), data.get("offer_revision"),
        data.get("currency"), data.get("commercial_notes"), now_iso(), now_iso()
    ))
    conn.commit()
    conn.close()


def insert_equipment(data):
    total_capacity = None
    if data.get("quantity_offered") is not None and data.get("capacity_per_tool") is not None:
        total_capacity = data["quantity_offered"] * data["capacity_per_tool"]

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO equipment_items (
            project_id, vendor_id, category, equipment_name, model,
            quantity_offered, quantity_recommended, capacity_per_tool, capacity_unit,
            total_capacity, utilization_percent, buffer_percent, yield_assumption_percent,
            scope_status, exclusions, technical_parameters, open_issues,
            rct_comment, risk_level, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["project_id"], data["vendor_id"], data.get("category"), data["equipment_name"],
        data.get("model"), data.get("quantity_offered"), data.get("quantity_recommended"),
        data.get("capacity_per_tool"), data.get("capacity_unit"), total_capacity,
        data.get("utilization_percent"), data.get("buffer_percent"),
        data.get("yield_assumption_percent"), data.get("scope_status"), data.get("exclusions"),
        data.get("technical_parameters"), data.get("open_issues"),
        data.get("rct_comment"), data.get("risk_level"), now_iso(), now_iso()
    ))
    conn.commit()
    conn.close()


def insert_fum(data):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO fum_items (
            project_id, vendor_id, equipment_item_id, avg_power_kw, max_power_kw,
            voltage_v, frequency_hz, cda_m3h, cda_pressure_bar, argon_slpm,
            nitrogen_slpm, pcw_m3h, pcw_temp_in_c, pcw_temp_out_c, ro_water_m3h,
            di_water_m3h, exhaust_general_m3h, exhaust_acid_m3h, exhaust_alkali_m3h,
            vacuum_m3h, heat_load_kw, chemicals_text, remarks, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["project_id"], data["vendor_id"], data["equipment_item_id"],
        data.get("avg_power_kw"), data.get("max_power_kw"), data.get("voltage_v"),
        data.get("frequency_hz"), data.get("cda_m3h"), data.get("cda_pressure_bar"),
        data.get("argon_slpm"), data.get("nitrogen_slpm"), data.get("pcw_m3h"),
        data.get("pcw_temp_in_c"), data.get("pcw_temp_out_c"), data.get("ro_water_m3h"),
        data.get("di_water_m3h"), data.get("exhaust_general_m3h"),
        data.get("exhaust_acid_m3h"), data.get("exhaust_alkali_m3h"),
        data.get("vacuum_m3h"), data.get("heat_load_kw"), data.get("chemicals_text"),
        data.get("remarks"), now_iso(), now_iso()
    ))
    conn.commit()
    conn.close()
