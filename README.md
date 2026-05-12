# RCT Internal TBA / FUM Web App

This is a password-protected Streamlit web application for internal Vendor / TBA / FUM comparison work.

## Main File

```text
streamlit_app.py
```

## What is included

- Project creation
- Vendor/OEM creation
- Equipment scope entry
- FUM / utility matrix entry
- Side-by-side TBA comparison
- Automatic issue flags
- Excel export
- Password protection

---

# Option A — Run Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# edit password inside .streamlit/secrets.toml

streamlit run streamlit_app.py
```

Open:

```text
http://localhost:8501
```

---

# Option B — Deploy on Streamlit Cloud

Use this for a fast link-based demo.

1. Create a private GitHub repository, for example:

```text
rct-internal-tba-fum-tool
```

2. Upload all files from this package into the repository.

3. Go to Streamlit Cloud.

4. Create new app.

5. Select:

```text
Repository: your private repo
Branch: main
Main file path: streamlit_app.py
```

6. Add secret:

```toml
APP_PASSWORD = "your-strong-password"
```

7. Deploy.

After deployment, Streamlit will provide a public app URL. Keep the app password-protected.

Important limitation:
Streamlit Community Cloud is acceptable for demo/prototype use. For serious company use with customer/vendor data, deploy on an internal server or use a managed database.

---

# Option C — Deploy on Company Server with Docker

This is the better option for real internal use.

```bash
docker compose up --build -d
```

Open:

```text
http://SERVER-IP:8501
```

To change the password, edit `APP_PASSWORD` in `docker-compose.yml`, then restart:

```bash
docker compose down
docker compose up --build -d
```

The SQLite database is stored in:

```text
./data/rct_tba_fum_tool.db
```

Because `./data` is mounted as a Docker volume, data stays on the server after container restart.

---

# Recommended Production Direction

For real RCT usage:

```text
Phase 1: Streamlit + SQLite + Docker
Phase 2: Streamlit/FastAPI + PostgreSQL
Phase 3: User accounts, permissions, audit trail, file upload, Excel import
```

Do not expose real vendor pricing and customer data in an unprotected public app.
