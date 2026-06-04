"""
Healthcare Microservice - Local Runner
=======================================
Runs all 3 Django backend services + React frontend locally.
PostgreSQL is expected to already be running via the outer docker-compose.

Usage:
    python run_all.py          # start everything
    python run_all.py --seed   # seed data only (no server start)
"""

import os
import sys
import subprocess
import time
import signal
import platform

# Fix Windows console encoding
if platform.system() == "Windows":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SERVICES = [
    {
        "name": "patient-service",
        "dir": os.path.join(BASE_DIR, "patient-service"),
        "settings_module": "patient_service.settings",
        "port": 8101,
    },
    {
        "name": "doctor-service",
        "dir": os.path.join(BASE_DIR, "doctor-service"),
        "settings_module": "doctor_service.settings",
        "port": 8102,
    },
    {
        "name": "appointment-service",
        "dir": os.path.join(BASE_DIR, "appointment-service"),
        "settings_module": "appointment_service.settings",
        "port": 8103,
    },
]

FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
IS_WIN = platform.system() == "Windows"


def run_manage(service, *args):
    """Run a manage.py command for a given service."""
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = service["settings_module"]
    cmd = [sys.executable, "manage.py"] + list(args)
    result = subprocess.run(cmd, cwd=service["dir"], env=env, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  [FAIL] {service['name']}: {' '.join(args)}")
        if result.stderr:
            # Show last 500 chars of stderr
            print(f"    {result.stderr.strip()[-500:]}")
        return False
    if result.stdout.strip():
        for line in result.stdout.strip().split("\n"):
            print(f"    {line}")
    return True


def ensure_databases():
    """Create the 3 healthcare databases if they don't exist."""
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5433")
    db_user = os.getenv("DB_USER", "postgres")
    db_password = os.getenv("DB_PASSWORD", "bookstore2024")

    databases = ["healthcare_patient", "healthcare_doctor", "healthcare_appointment"]

    try:
        conn = psycopg2.connect(
            host=db_host, port=db_port, user=db_user, password=db_password, dbname="postgres"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()

        for db_name in databases:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{db_name}"')
                print(f"  [OK] Created database: {db_name}")
            else:
                print(f"  [--] Database exists: {db_name}")

        cur.close()
        conn.close()
        return True
    except Exception as e:
        print(f"  [FAIL] Cannot connect to PostgreSQL: {e}")
        print(f"    Make sure PostgreSQL is running: docker compose up postgres -d")
        return False


def install_deps(service):
    """Install Python dependencies for a service if needed."""
    req_file = os.path.join(service["dir"], "requirements.txt")
    if not os.path.exists(req_file):
        return True
    cmd = [sys.executable, "-m", "pip", "install", "-q", "-r", req_file]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode == 0


def migrate_service(service):
    """Run migrate --run-syncdb for a service."""
    return run_manage(service, "migrate", "--run-syncdb", "--no-input")


def seed_service(service):
    """Run seed_data for a service."""
    return run_manage(service, "seed_data")


def start_django_server(service):
    """Start a Django dev server on the specified port."""
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = service["settings_module"]
    env["DEBUG"] = "true"
    cmd = [sys.executable, "manage.py", "runserver", f"0.0.0.0:{service['port']}", "--noreload"]
    proc = subprocess.Popen(cmd, cwd=service["dir"], env=env)
    return proc


def start_frontend():
    """Start the Vite dev server."""
    if not os.path.exists(os.path.join(FRONTEND_DIR, "node_modules")):
        print("  Installing frontend dependencies...")
        npm_cmd = "npm.cmd" if IS_WIN else "npm"
        subprocess.run([npm_cmd, "install"], cwd=FRONTEND_DIR, capture_output=True)

    npm_cmd = "npm.cmd" if IS_WIN else "npm"
    proc = subprocess.Popen([npm_cmd, "run", "dev"], cwd=FRONTEND_DIR)
    return proc


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    print("=" * 56)
    print("  Healthcare Management System - Local Runner")
    print("=" * 56)
    print()

    seed_only = "--seed" in sys.argv

    # Step 1: Ensure databases exist
    print("[1/5] Checking PostgreSQL databases...")
    if not ensure_databases():
        sys.exit(1)
    print()

    # Step 2: Install dependencies
    print("[2/5] Installing Python dependencies...")
    for svc in SERVICES:
        print(f"  > {svc['name']}...")
        install_deps(svc)
    print("  [OK] Dependencies ready.")
    print()

    # Step 3: Run migrations
    print("[3/5] Running database migrations...")
    for svc in SERVICES:
        print(f"  > Migrating {svc['name']}...")
        migrate_service(svc)
    print("  [OK] Migrations complete.")
    print()

    # Step 4: Seed data
    print("[4/5] Seeding data...")
    for svc in SERVICES:
        print(f"  > Seeding {svc['name']}...")
        seed_service(svc)
    print("  [OK] Seed data complete.")
    print()

    if seed_only:
        print("[DONE] Seed-only mode complete. Exiting.")
        return

    # Step 5: Start all servers
    print("[5/5] Starting all services...")
    processes = []

    for svc in SERVICES:
        proc = start_django_server(svc)
        processes.append(proc)
        print(f"  [OK] {svc['name']} -> http://localhost:{svc['port']}")

    time.sleep(2)

    fe_proc = start_frontend()
    processes.append(fe_proc)
    print(f"  [OK] Frontend -> http://localhost:3000")

    print()
    print("=" * 56)
    print("  All services are running!")
    print()
    print("  Frontend:      http://localhost:3000")
    print("  Patient API:   http://localhost:8101")
    print("  Doctor API:    http://localhost:8102")
    print("  Appointment:   http://localhost:8103")
    print()
    print("  Press Ctrl+C to stop all services.")
    print("=" * 56)
    print()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        print("Shutting down all services...")
        for proc in processes:
            try:
                if IS_WIN:
                    proc.terminate()
                else:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        print("All services stopped. Goodbye!")


if __name__ == "__main__":
    main()
