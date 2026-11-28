# Notes & To-Do API — FastAPI + PostgreSQL + Docker + GitHub Actions (PBL)

Containerized **Notes & To-Do REST API** built with **FastAPI**, **SQLAlchemy**, and **PostgreSQL**, automated with **`automationTesting.py`** (`requests` + `pytest`), **`Dockerfile`**, **`docker-compose.yml`** (configured via `.env`), and a **GitHub Actions CI/CD** pipeline that runs automated route tests before building and pushing the Docker image to Docker Hub.

## Project Structure

```text
PBL-Assignment/
├── .github/
│   └── workflows/
│       └── ci-cd.yml          # CI/CD: test routes -> Docker Compose smoke test -> build & push
├── .env.example               # Template for environment variables (copy to .env locally)
├── .gitignore                 # Excludes .env, __pycache__, local SQLite files
├── Dockerfile                 # Multi-layer Python 3.12 slim image for FastAPI service
├── docker-compose.yml         # Orchestrates PostgreSQL 16 + FastAPI API with .env
├── main.py                    # FastAPI Notes & To-Do CRUD API, /health, structured JSON logs
├── automationTesting.py       # Automated route testing using requests (compatible with pytest)
├── requirements.txt           # Python dependencies
└── README.md
```

## API Endpoints

| Method | Route | Description |
|---|---|---|
| `GET` | `/` | Service metadata and database backend status |
| `GET` | `/health` | Liveness + PostgreSQL/SQLite connectivity check (`SELECT 1`) |
| `GET` | `/notes` | List all notes (supports `?completed=true|false` & `?category=...`) |
| `POST` | `/notes` | Create a new note (`201 Created`) |
| `GET` | `/notes/{id}` | Fetch a single note (`404` if missing) |
| `PUT` | `/notes/{id}` | Update title, content, category, or completion state |
| `PATCH` | `/notes/{id}/toggle` | Toggle note completion flag |
| `DELETE` | `/notes/{id}` | Delete a note |

---

## 1. Run & Test Locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Start the API server (defaults to SQLite locally if DATABASE_URL is unset)
uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal, run the automated route tests:

```bash
python automationTesting.py
# Or with pytest:
pytest automationTesting.py -v
```

---

## 2. Run with Docker & Docker Compose (`.env`)

1. Create `.env` from `.env.example`:
   ```bash
   cp .env.example .env
   ```
2. Build and start both `db` (PostgreSQL 16) and `api` (FastAPI):
   ```bash
   docker compose up -d --build
   ```
3. Verify the running containers with automated tests:
   ```bash
   python automationTesting.py
   ```
4. Stop and remove containers:
   ```bash
   docker compose down
   ```

---

## 3. Manual Docker Build & Push to Docker Hub

```bash
docker build -t <your_docker_username>/notes-fastapi-app:v0.1 .
echo "<your-dockerhub-token>" | docker login -u "<your_docker_username>" --password-stdin
docker push <your_docker_username>/notes-fastapi-app:v0.1
```

---

## 4. GitHub Actions CI/CD Pipeline

The workflow in [`.github/workflows/ci-cd.yml`](./.github/workflows/ci-cd.yml) runs on every push/PR to `main`:

1. **`automated-api-tests` job**:
   - Starts a `postgres:16-alpine` service container.
   - Installs dependencies, boots `uvicorn main:app`, and runs `python automationTesting.py` and `pytest automationTesting.py -v`.
2. **`build-and-push-docker` job** (`needs: automated-api-tests`):
   - Creates `.env` from `.env.example`, launches the full `docker compose up -d --build` stack, and runs `automationTesting.py` against the containerized API + PostgreSQL stack.
   - Builds the production image and pushes `:v0.1` and `:latest` to Docker Hub when `DOCKERUSERNAME` and `DOCKERTOKEN` repository secrets are configured under **Settings → Secrets and variables → Actions**.

## Related Repository

- Main Backend Development Coursework Repository: [Ayushydv072/BackendDevelopment](https://github.com/Ayushydv072/BackendDevelopment)

## 4. PBL TASK 
     PBL Assignment - DockerAPI (Containerized FastAPI Service)

A containerized Student Management API built with FastAPI, tested automatically with pytest, and deployed through a GitHub Actions CI/CD pipeline to Docker Hub.

- *Repository:* [Ayushydv072/PBL-Assignment](https://github.com/Ayushydv072/PBL-Assignment)
- *Docker Hub Image:* [ayushydv072/notes-fastapi-app](https://hub.docker.com/r/ayushydv072/notes-fastapi-app)
- *Live Hosted URL:* [Student Management API](https://pbl-assignment.onrender.com/)
