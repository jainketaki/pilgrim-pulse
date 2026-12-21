# Backend setup

Python 3.11 or newer. Run every command from `backend/`.

```sh
python -m venv .venv
.venv/Scripts/activate            # macOS or Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
```

## 1. Choose a database

**Supabase:** in the project, open **Connect** and copy the **Transaction pooler** address, with your database
password filled in. Copy `../.env.example` to `../.env` and set it as `DATABASE_URL`.

**Local, no account needed:** run `python dev_db.py`, leave it open, and put the address it prints in `../.env`.

This backend connects to PostgreSQL directly. It does not need the Supabase service-role key, so do not add it.

## 2. Create the tables and check the connection

```sh
python -m app.database.migrate
```

It prints the PostgreSQL version and the migrations it applied. Running it again is safe. The server and the
pipeline also apply missing migrations when they start.

## 3. Run

```sh
python -m app.pipeline --output ../output     # collect and measure once
uvicorn app.main:app --port 8000              # API; open http://localhost:8000/docs
curl http://localhost:8000/api/health
```

To start a run through the API, set `PIPELINE_SECRET` (16 characters or more) in `../.env`:

```sh
curl -X POST http://localhost:8000/api/pipeline/run -H "Authorization: Bearer YOUR_PIPELINE_SECRET"
```

## 4. Test

```sh
python -m pytest
```

Tests start their own temporary PostgreSQL server and never use `DATABASE_URL`.

## Layout

| Folder | Contents |
|---|---|
| `app/api/` | Routes, errors, CORS, request logging |
| `app/pipeline/` | The order of the weekly steps |
| `app/services/` | The rules: grouping, brands, trust, drafts, run limits |
| `app/providers/` | Calls to outside services |
| `app/database/` | Connection pool and migration runner |
| `app/migrations/` | Numbered SQL files. Add a new one; never edit one that has been applied |
| `app/config.py`, `app/schemas.py`, `app/logs.py` | Settings, API types, JSON logs |
