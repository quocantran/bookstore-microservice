"""
run_all_docker.py — Run ALL services using Docker Compose (full Docker mode).
On a fresh machine:
  1. Copy .env.docker → .env
  2. Build and start all Docker containers (MySQL, PostgreSQL, Kafka, Debezium, Neo4j, services, frontend)
  3. Wait for databases
  4. Run migrations inside containers
  5. Setup outbox tables
  6. Seed data if needed
  7. Register Debezium connectors
  8. Start Kafka consumers
  9. Show service status and URLs

Usage: python run_all_docker.py
"""
import subprocess, sys, os, time, shutil, socket
from datetime import datetime

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BOLD  = "\033[1m"
RESET = "\033[0m"
INFO  = f"{BOLD}\033[96m"
OK    = f"{BOLD}\033[92m"
WARN  = f"{BOLD}\033[93m"
ERR   = f"{BOLD}\033[91m"

DOCKER_CMD = ["docker", "compose"]

# Services that run Django migrations
DJANGO_SERVICES = [
    "customer-service", "staff-service", "product-service",
    "cart-service", "order-service", "pay-service", "ship-service",
    "comment-rate-service", "recommender-service", "api-gateway",
]

# Services needing outbox tables (PostgreSQL + CDC)
OUTBOX_SERVICES = ["order-service", "pay-service", "ship-service", "cart-service"]

# Kafka consumer services
KAFKA_SERVICES = ["order-service", "pay-service", "ship-service", "product-service", "cart-service"]

# Host port mapping (what docker-compose exposes to localhost)
SERVICE_PORTS = {
    "api-gateway": 8000,
    "customer-service": 8001,
    "staff-service": 8002,
    "product-service": 8004,
    "cart-service": 8006,
    "order-service": 8007,
    "pay-service": 8008,
    "ship-service": 8009,
    "comment-rate-service": 8010,
    "recommender-service": 8011,
    "frontend": 3000,
}

INFRA_PORTS = {
    "MySQL": 3307,
    "PostgreSQL": 5433,
    "Kafka": 9094,
    "Debezium": 8083,
    "Neo4j Browser": 7474,
    "Kafka UI": 8099,
}


def log(tag, msg, color=INFO):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"{color}[{ts}] [{tag}]{RESET} {msg}", flush=True)


def run(cmd, cwd=None, timeout=180):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout + r.stderr
    except Exception as e:
        return False, str(e)


def load_env():
    env_path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            if key.strip() not in os.environ:
                os.environ[key.strip()] = val.strip()


def wait_for_port(host, port, timeout=90, label=""):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), timeout=2):
                return True
        except (socket.error, OSError):
            time.sleep(1)
    return False


def docker_exec(container, cmd, timeout=60):
    """Execute a command inside a running Docker container."""
    full_cmd = DOCKER_CMD + ["exec", container] + cmd
    return run(full_cmd, cwd=BASE_DIR, timeout=timeout)


def ask_user(prompt, default='y'):
    """Prompt user with Y/n question for each phase."""
    default_hint = "Y/n" if default == 'y' else "y/N"
    try:
        answer = input(f"  {BOLD}→ {prompt} [{default_hint}]: {RESET}").strip().lower()
        if not answer:
            return default == 'y'
        return answer in ('y', 'yes')
    except (EOFError, KeyboardInterrupt):
        return default == 'y'


def main():
    total_start = time.time()

    print(f"\n{BOLD}{'═' * 65}{RESET}")
    print(f"{BOLD}  E-Commerce Microservices — Docker Full Setup & Run{RESET}")
    print(f"{BOLD}{'═' * 65}{RESET}")
    print(f"  Tất cả service + database + infra đều chạy trong Docker.")
    print(f"  MySQL, PostgreSQL, Kafka, Debezium, Neo4j, Kafka UI đều được tự động khởi tạo.\n")

    # ── Phase 1: Switch to Docker env ────────────────────────
    log("PHASE 1", "Setting up Docker environment...")
    env_docker = os.path.join(BASE_DIR, ".env.docker")
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_docker):
        shutil.copy2(env_docker, env_file)
        log("ENV", "Copied .env.docker → .env", OK)
    else:
        log("ENV", ".env.docker not found! Please create it first.", ERR)
        sys.exit(1)
    load_env()

    # ── Phase 2: Build & Start all containers ────────────────
    if ask_user("Build & start Docker containers? (skip if already running)"): 
        log("PHASE 2", "Building and starting all Docker containers...")
        log("DOCKER", "This may take 5-10 minutes on first run (downloading images + building)...")

        ok, out = run(DOCKER_CMD + ["-f", "docker-compose.yml", "up", "-d", "--build"],
                      cwd=BASE_DIR, timeout=900)
        if ok:
            log("DOCKER", "All containers started", OK)
        else:
            log("DOCKER", f"docker compose output:\n{out[:1000]}", ERR)
            if not ask_user("Continue anyway?", default='n'):
                sys.exit(1)
    else:
        log("PHASE 2", "Skipped — assuming containers are already running", WARN)

    # ── Phase 3: Wait for databases ──────────────────────────
    log("PHASE 3", "Waiting for databases to be ready...")

    db_checks = [
        ("PostgreSQL", "127.0.0.1", 5433, 90),
        ("MySQL", "127.0.0.1", 3307, 90),
        ("Neo4j", "127.0.0.1", 7687, 60),
        ("Kafka", "127.0.0.1", 9094, 60),
    ]
    for label, host, port, timeout in db_checks:
        if wait_for_port(host, port, timeout=timeout, label=label):
            log("WAIT", f"{label} ready on port {port}", OK)
        else:
            log("WAIT", f"{label} not ready on port {port}, continuing...", WARN)

    time.sleep(5)  # Extra buffer for DBs to accept connections

    # ── Phase 4: Run migrations inside containers ────────────
    if ask_user("Run Django migrations? (skip if already migrated)"): 
        log("PHASE 4", "Running Django migrations inside containers...")
        for svc_name in DJANGO_SERVICES:
            ok, out = docker_exec(svc_name, [
                "python", "manage.py", "migrate", "--fake-initial", "--no-input", "--skip-checks"
            ], timeout=60)
            status = f"{OK}OK{RESET}" if ok else f"{ERR}FAIL{RESET}"
            log("MIGRATE", f"  {svc_name}: {status}")
            if not ok and out:
                for line in out.strip().split('\n')[-3:]:
                    print(f"           {line.strip()}")
    else:
        log("PHASE 4", "Skipped migrations", WARN)

    # ── Phase 5: Setup outbox tables ─────────────────────────
    if ask_user("Setup CDC outbox tables? (skip if already created)"): 
        log("PHASE 5", "Setting up CDC outbox tables...")
        for svc_name in OUTBOX_SERVICES:
            ok, out = docker_exec(svc_name, ["python", "manage.py", "setup_outbox", "--skip-checks"], timeout=30)
            status = f"{OK}OK{RESET}" if ok else f"{WARN}SKIP{RESET}"
            log("OUTBOX", f"  {svc_name}: {status}")
    else:
        log("PHASE 5", "Skipped outbox setup", WARN)

    # ── Phase 6: Seed data ───────────────────────────────────
    if ask_user("Seed sample data? (categories, products, customer, staff, shipping methods)"):
        log("PHASE 6", "Checking if data already exists...")
        time.sleep(3)

        needs_seed = True
        try:
            import requests
            # In Docker mode, product-service is exposed on host port 8004
            r = requests.get("http://127.0.0.1:8004/api/products/", timeout=5)
            data = r.json()
            products = data if isinstance(data, list) else data.get('results', data.get('products', []))
            if len(products) > 0:
                log("SEED", f"Data already exists ({len(products)} products found)", OK)
                needs_seed = not ask_user("Re-seed anyway? (sẽ tạo duplicate nếu đã có)", default='n')
        except Exception:
            log("SEED", "Cannot check existing data, will seed", WARN)

        if needs_seed:
            seed_file = os.path.join(BASE_DIR, "seed_data_docker.py")
            if not os.path.exists(seed_file):
                seed_file = os.path.join(BASE_DIR, "seed_data.py")
            if os.path.exists(seed_file):
                log("SEED", f"Running {os.path.basename(seed_file)}...")
                ok, out = run([sys.executable, seed_file], cwd=BASE_DIR, timeout=120)
                if ok:
                    log("SEED", "Seed complete", OK)
                else:
                    log("SEED", "Seed had partial failures", WARN)
                    for line in out.strip().split('\n')[-5:]:
                        print(f"         {line.strip()}")
            else:
                log("SEED", "seed_data.py not found", WARN)
    else:
        log("PHASE 6", "Skipped seed data", WARN)

    # ── Phase 7: Register Debezium connectors ────────────────
    if ask_user("Register Debezium CDC connectors?"):
        log("PHASE 7", "Registering Debezium CDC connectors...")
        if wait_for_port("127.0.0.1", 8083, timeout=60, label="Debezium"):
            sys.path.insert(0, BASE_DIR)
            # Override ONLY the REST API URL (script calls from host)
            # DB connection config stays Docker-internal (Debezium container → postgres container)
            os.environ['DEBEZIUM_HOST'] = 'localhost:8083'
            try:
                from shared_kafka.debezium_setup import register_all_connectors
                register_all_connectors()
                log("DEBEZIUM", "CDC connectors registered", OK)
            except Exception as e:
                log("DEBEZIUM", f"Error: {e}", WARN)
        else:
            log("DEBEZIUM", "Debezium not ready, skip connector registration", WARN)
    else:
        log("PHASE 7", "Skipped Debezium registration", WARN)

    # ── Phase 8: Start Kafka consumers ───────────────────────
    if ask_user("Start Kafka consumers inside containers?"):
        log("PHASE 8", "Starting Kafka consumers inside containers...")
        for svc_name in KAFKA_SERVICES:
            try:
                subprocess.Popen(
                    DOCKER_CMD + ["exec", "-d", svc_name,
                                  "python", "manage.py", "run_kafka_consumer"],
                    cwd=BASE_DIR
                )
                log("KAFKA", f"  {svc_name} consumer started", OK)
            except Exception as e:
                log("KAFKA", f"  {svc_name} consumer failed: {e}", ERR)
    else:
        log("PHASE 8", "Skipped Kafka consumers", WARN)

    # ── Phase 9: Train AI models ─────────────────────────────
    if ask_user("Train AI models? (Seed behavior → LSTM + Neo4j Graph + FAISS index)"):
        log("PHASE 9", "Training AI models inside recommender-service...")
        recommender_url = "http://127.0.0.1:8011/api"

        # Wait for recommender-service to be ready
        if not wait_for_port("127.0.0.1", 8011, timeout=30, label="recommender-service"):
            log("AI", "recommender-service not ready, skipping AI training", WARN)
        else:
            import requests as req
            time.sleep(3)  # Extra wait for Django to fully start

            # Step 1: Seed synthetic behavior data (if no real data yet)
            try:
                log("AI", "Step 1/3: Seeding synthetic behavior data...")
                resp = req.post(f"{recommender_url}/ai/seed-behavior/",
                               json={"num_users": 15, "actions_per_user": 25},
                               timeout=300)
                if resp.ok:
                    data = resp.json()
                    log("AI", f"  Behavior data seeded: {data.get('created', 'OK')}", OK)
                else:
                    log("AI", f"  Seed behavior: {resp.status_code} (may already exist)", WARN)
            except Exception as e:
                log("AI", f"  Seed behavior error: {e}", WARN)

            # Step 2: Train models (LSTM + Neo4j Graph + FAISS)
            try:
                log("AI", "Step 2/3: Training LSTM + Building Neo4j Graph + FAISS Index...")
                log("AI", "  This may take 2-5 minutes depending on data size...")
                resp = req.post(f"{recommender_url}/ai/train/", timeout=600)
                if resp.ok:
                    results = resp.json().get('train_results', {})
                    for model, result in results.items():
                        if 'error' in result:
                            log("AI", f"  {model}: ERROR - {result['error']}", ERR)
                        elif result.get('skipped'):
                            log("AI", f"  {model}: SKIPPED - {result.get('reason', '')}", WARN)
                        else:
                            log("AI", f"  {model}: OK", OK)
                else:
                    log("AI", f"  Train failed: {resp.status_code}", ERR)
            except req.exceptions.Timeout:
                log("AI", "  Training timed out (>10min). May still be running in container.", WARN)
            except Exception as e:
                log("AI", f"  Train error: {e}", ERR)

            # Step 3: Verify AI status
            try:
                log("AI", "Step 3/3: Verifying AI status...")
                resp = req.get(f"{recommender_url}/ai/status/", timeout=10)
                if resp.ok:
                    status = resp.json()
                    log("AI", f"  AI Status: {status}", OK)
            except Exception:
                pass
    else:
        log("PHASE 9", "Skipped AI training", WARN)

    # ── Summary ──────────────────────────────────────────────
    elapsed = time.time() - total_start
    print(f"\n{BOLD}{'═' * 65}{RESET}")
    print(f"{BOLD}  All Docker services started in {elapsed:.1f}s{RESET}")
    print(f"{BOLD}{'═' * 65}{RESET}\n")

    print("  Application:")
    print(f"  {OK}●{RESET} {'Frontend':<30} http://localhost:3000")
    print(f"  {OK}●{RESET} {'API Gateway':<30} http://localhost:8000")

    print(f"\n  Backend Services (Docker):")
    for name, port in SERVICE_PORTS.items():
        if name in ('frontend', 'api-gateway'):
            continue
        print(f"  {OK}●{RESET} {name:<30} http://localhost:{port}")

    print(f"\n  Infrastructure (Docker):")
    for name, port in INFRA_PORTS.items():
        print(f"  {INFO}●{RESET} {name:<30} localhost:{port}")

    print(f"\n  Commands:")
    print(f"  {'Logs:':<10} docker compose logs -f [service-name]")
    print(f"  {'Stop:':<10} docker compose down")
    print(f"  {'Restart:':<10} docker compose restart [service-name]")
    print(f"  {'Status:':<10} docker compose ps")
    print()

    # Keep alive — monitor container health
    print(f"{INFO}Monitoring containers... Press Ctrl+C to stop.{RESET}\n")
    try:
        while True:
            time.sleep(15)
            ok, out = run(DOCKER_CMD + ["ps", "--format", "{{.Name}}: {{.Status}}"],
                          cwd=BASE_DIR, timeout=10)
            if ok:
                for line in out.strip().split('\n'):
                    if 'unhealthy' in line.lower() or 'exited' in line.lower():
                        log("HEALTH", line.strip(), WARN)
    except KeyboardInterrupt:
        print(f"\n{WARN}Containers are still running. Use 'docker compose down' to stop.{RESET}")


if __name__ == "__main__":
    main()
