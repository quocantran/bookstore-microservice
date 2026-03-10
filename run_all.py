"""
Run all BookStore microservices concurrently.
Usage: python run_all.py
"""
import subprocess
import sys
import os
import signal
import threading
import time
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ANSI color codes
COLORS = [
    "\033[96m",  # Cyan
    "\033[92m",  # Green
    "\033[93m",  # Yellow
    "\033[95m",  # Magenta
    "\033[91m",  # Red
    "\033[94m",  # Blue
    "\033[97m",  # White
    "\033[36m",  # Dark Cyan
    "\033[32m",  # Dark Green
    "\033[33m",  # Dark Yellow
    "\033[35m",  # Dark Magenta
    "\033[34m",  # Dark Blue
]
RESET = "\033[0m"
BOLD  = "\033[1m"

SERVICES = [
    {"name": "api-gateway",          "dir": "api-gateway",          "port": 8000},
    {"name": "customer-service",     "dir": "customer-service",     "port": 8001},
    {"name": "staff-service",        "dir": "staff-service",        "port": 8002},
    {"name": "book-service",         "dir": "book-service",         "port": 8004},
    {"name": "catalog-service",      "dir": "catalog-service",      "port": 8005},
    {"name": "cart-service",         "dir": "cart-service",         "port": 8006},
    {"name": "order-service",        "dir": "order-service",        "port": 8007},
    {"name": "pay-service",          "dir": "pay-service",          "port": 8008},
    {"name": "ship-service",         "dir": "ship-service",         "port": 8009},
    {"name": "comment-rate-service", "dir": "comment-rate-service", "port": 8010},
    {"name": "recommender-service",  "dir": "recommender-service",  "port": 8011},
]

processes = []


def prefix(name, color):
    return f"{BOLD}{color}[{name}]{RESET} "


def stream_output(proc, service_name, color):
    """Stream stdout and stderr from a process to console with colored prefix."""
    label = prefix(service_name, color)
    try:
        for line in iter(proc.stdout.readline, b""):
            text = line.decode("utf-8", errors="replace").rstrip()
            if text:
                ts = datetime.now().strftime("%H:%M:%S")
                print(f"{color}[{ts}]{RESET} {label}{text}")
    except Exception:
        pass


def migrate_service(service, color):
    """Run migrations before starting the service."""
    svc_dir = os.path.join(BASE_DIR, service["dir"])
    manage_py = os.path.join(svc_dir, "manage.py")
    if not os.path.exists(manage_py):
        return

    label = prefix(service["name"], color)

    def run_cmd(args, step):
        try:
            result = subprocess.run(
                [sys.executable, manage_py] + args,
                cwd=svc_dir,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode != 0 and result.stderr.strip():
                print(f"{color}[{step}]{RESET} {label}{result.stderr.strip()[:300]}")
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            print(f"{color}[{step}]{RESET} {label}Timed out, continuing anyway")
            return False
        except Exception as e:
            print(f"{color}[{step}]{RESET} {label}Error: {e}")
            return False

    print(f"{color}[migrate]{RESET} {label}Making & running migrations...")
    # Step 1: auto-create migration files from current models
    run_cmd(["makemigrations", "--no-input"], "makemigrations")
    # Step 2: apply; --fake-initial skips CREATE TABLE for existing tables
    run_cmd(["migrate", "--fake-initial", "--no-input"], "migrate")

    # Step 3: sync any missing columns using the standalone sync_schema.py
    sync_script = os.path.join(BASE_DIR, "sync_schema.py")
    try:
        result = subprocess.run(
            [sys.executable, sync_script, svc_dir],
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = (result.stdout + result.stderr).strip()
        if out:
            for line in out.splitlines():
                print(f"{color}[schema]{RESET} {label}{line}")
    except Exception as e:
        print(f"{color}[schema]{RESET} {label}sync error (non-fatal): {e}")

    print(f"{color}[migrate]{RESET} {label}Migrations done ✓")


def start_service(service, color):
    """Start a single Django service."""
    svc_dir = os.path.join(BASE_DIR, service["dir"])
    manage_py = os.path.join(svc_dir, "manage.py")

    if not os.path.exists(manage_py):
        print(f"{color}[SKIP]{RESET} {service['name']} — manage.py not found at {svc_dir}")
        return None

    # Run migrations first
    migrate_service(service, color)

    cmd = [sys.executable, manage_py, "runserver", f"0.0.0.0:{service['port']}"]
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=svc_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=1,
        )

        # Stream output in a background thread
        t = threading.Thread(
            target=stream_output,
            args=(proc, service["name"], color),
            daemon=True,
        )
        t.start()

        label = prefix(service["name"], color)
        print(f"{color}[START]{RESET} {label}Listening on http://127.0.0.1:{service['port']}")
        return proc

    except Exception as e:
        print(f"{color}[ERROR]{RESET} {service['name']}: {e}")
        return None


def shutdown(sig=None, frame=None):
    """Gracefully terminate all child processes."""
    print(f"\n{BOLD}\033[91m[SHUTDOWN]{RESET} Stopping all services...")
    for proc in processes:
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
    time.sleep(1)
    for proc in processes:
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
    print(f"{BOLD}\033[91m[SHUTDOWN]{RESET} All services stopped.")
    sys.exit(0)


def main():
    print(f"\n{BOLD}{'=' * 60}{RESET}")
    print(f"{BOLD}  BookStore Microservices — Starting {len(SERVICES)} services{RESET}")
    print(f"{BOLD}{'=' * 60}{RESET}\n")

    # Register signal handlers for Ctrl+C / SIGTERM
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    # Start all services in parallel threads
    def launch(idx, service):
        color = COLORS[idx % len(COLORS)]
        proc = start_service(service, color)
        processes.append(proc)

    threads = []
    for idx, svc in enumerate(SERVICES):
        t = threading.Thread(target=launch, args=(idx, svc), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(0.3)  # Slight stagger to avoid interleaved startup messages

    for t in threads:
        t.join()

    print(f"\n{BOLD}{'=' * 60}{RESET}")
    print(f"{BOLD}  All services started. Press Ctrl+C to stop.{RESET}")
    print(f"{BOLD}{'=' * 60}{RESET}\n")
    print("  Service URLs:")
    for idx, svc in enumerate(SERVICES):
        color = COLORS[idx % len(COLORS)]
        print(f"  {color}•{RESET} {svc['name']:<30} http://127.0.0.1:{svc['port']}")
    print()

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
            # Restart crashed services (optional)
            for i, (svc, proc) in enumerate(zip(SERVICES, processes)):
                if proc and proc.poll() is not None:
                    color = COLORS[i % len(COLORS)]
                    label = prefix(svc["name"], color)
                    print(f"{color}[RESTART]{RESET} {label}Process exited ({proc.returncode}), restarting...")
                    new_proc = start_service(svc, color)
                    processes[i] = new_proc
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
