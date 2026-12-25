# RCT Internal TBA / FUM Tool

Internal web application for Technical Bid Analysis (TBA) and Facility Utility Matrix (FUM)
comparison of vendor offers on PV ingot and wafer projects. The repository also holds
technology research that supports this work.

## Layout

| Path | Purpose |
|---|---|
| `streamlit_app.py` | UI, password gate, issue flags, Excel export |
| `db.py` | SQLite schema and insert helpers (`data/rct_tba_fum_tool.db`) |
| `reports/` | Finished research reports (Markdown) |
| `research_notes/` | Source notes behind each report |
| `reference/` | Structured reference data (CSV) derived from reports |
| `tests/` | pytest suite |

## Commands

```bash
pip install -r requirements.txt -r requirements-dev.txt
streamlit run streamlit_app.py        # needs APP_PASSWORD
pytest -q                             # tests
ruff check .                          # lint
mypy db.py tests                      # type check
```

Run tests, lint and type check after every change. Do not report work as done without
the command output.

## Product principles

- The tool compares vendor offers. It never replaces the engineer's judgement: flags
  are prompts for review, not verdicts.
- Every number shows its origin: vendor submission, RFQ, or RCT calculation. Never
  merge these into one column without a label.
- A missed specification is classed as either a real technical gap or a definitional
  mismatch (different denominator, boundary or unit). State which.
- All user-facing text, documents, tables and exports are in English.
- Units are explicit in column names (`_kw`, `_m3h`, `_slpm`, `_percent`).

## Research principles

- Each finding carries a source URL, a publication date and a source type
  (vendor claim, industry roadmap, peer-reviewed, trade press, regulator).
- Vendor claims are reported as claims. Do not present them as verified performance.
- State the date window of a report at the top. Mark anything outside the window.
- If a figure cannot be traced to a source, leave it out or mark it as unverified.
- Separate facts from inference. Label RCT inference as such.
- Deliverables carry no tool attribution or generator boilerplate.

## Security principles

- The app must not start without `APP_PASSWORD`. Keep that behaviour.
- No real passwords, vendor pricing or customer data in the repository, in sample
  data, in tests or in commit messages.
- `data/` and `.streamlit/secrets.toml` stay out of version control.
- Use parameterised SQL only. No string-built queries with user input.
- Streamlit Community Cloud is for demos with dummy data only.
- Validate user input at the form boundary before it reaches the database.

## Code standards

- Python 3.11+, type hints on new functions, small pure functions for calculations
  so they can be tested without Streamlit.
- Keep calculation logic out of UI blocks.
- New logic needs a test. A bug fix needs a test that fails before the fix.
- Pin dependencies in `requirements.txt`.
- Schema changes are additive and go through `init_db()`; never drop user data.

## Never do

- Never commit secrets, the SQLite database or real project data.
- Never remove or weaken the password gate.
- Never delete data, deploy to production, or send messages or email without
  explicit approval from the project owner.
- Never invent figures, sources, quotations or vendor statements.
- Never silently correct a figure from a brief, RFQ or vendor document. Flag it.
- Never skip or disable a failing test to get a green run.
- Never push to `main` directly. Work on a branch and open a pull request.
