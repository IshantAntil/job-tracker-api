# Job Tracker API

## Problem
Job applications quickly become hard to track across spreadsheets and notes. This API provides one structured place to record applications, their status, and key dates.

## Tech stack
Python · Flask · SQLAlchemy · SQLite · pytest

## Features
- Create, read, update, and delete job applications
- Track company, role, application status, and dates
- Filter applications by status
- Validate required fields and return clear JSON error responses
- SQLite persistence through SQLAlchemy models

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app run
```

## Tests
```bash
pytest
```
7/7 tests passing.

## What I learned
- Designing REST endpoints and status codes
- Modelling data and queries with SQLAlchemy
- Writing API tests with pytest and a test database
- Keeping configuration and secrets out of source code
