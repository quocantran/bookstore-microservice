"""
run_all.py — One-command setup & run for LOCAL development.
Interactive menu lets you skip phases you've already done.
Usage: python run_all.py
"""
import subprocess, sys, os, signal, threading, time, shutil, socket
from datetime import datetime

# Force unbuffered UTF-8 output on Windows
os.environ["PYTHONUNBUFFERED"] = "1"
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ANSI
C = ["\033[96m","\033[92m","\033[93m","\033[95m","\033[91m","\033[94m",
     "\033[97m","\033[36m","\033[32m","\033[33m","\033[35m","\033[34m"]
R = "\033[0m"; B = "\033[1m"
INFO=f"{B}\033[96m"; OK=f"{B}\033[92m"; WARN=f"{B}\033[93m"; ERR=f"{B}\033[91m"

SERVICES = [
    {"name":"api-gateway",         "dir":"api-gateway",         "port":8000,"db":"mysql"},
    {"name":"customer-service",    "dir":"customer-service",    "port":8001,"db":"mysql"},
    {"name":"staff-service",       "dir":"staff-service",       "port":8002,"db":"mysql"},
    {"name":"product-service",     "dir":"product-service",     "port":8004,"db":"mysql"},
    {"name":"cart-service",        "dir":"cart-service",        "port":8006,"db":"postgresql"},
    {"name":"order-service",       "dir":"order-service",       "port":8007,"db":"postgresql"},
    {"name":"pay-service",         "dir":"pay-service",         "port":8008,"db":"postgresql"},
    {"name":"ship-service",        "dir":"ship-service",        "port":8009,"db":"postgresql"},
    {"name":"comment-rate-service","dir":"comment-rate-service","port":8010,"db":"postgresql"},
    {"name":"recommender-service", "dir":"recommender-service", "port":8011,"db":"mysql"},
]
KAFKA_CONSUMER_SVCS = ["order-service","pay-service","ship-service","product-service","cart-service"]
OUTBOX_SVCS = ["order-service","pay-service","ship-service","cart-service"]
FRONTEND = {"name":"frontend","dir":"frontend","port":3000}
WSGI = {
    "api-gateway":"gateway.wsgi:application",
    "customer-service":"customer_service.wsgi:application",
    "staff-service":"staff_service.wsgi:application",
    "product-service":"product_service.wsgi:application",
    "cart-service":"cart_service.wsgi:application",
    "order-service":"order_service.wsgi:application",
    "pay-service":"pay_service.wsgi:application",
    "ship-service":"ship_service.wsgi:application",
    "comment-rate-service":"comment_rate_service.wsgi:application",
    "recommender-service":"recommender_service.wsgi:application",
}
MYSQL_DBS = ["bookstore_customer","bookstore_staff","bookstore_book","bookstore_recommender"]
processes = []

def log(tag, msg, color=INFO):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"{color}[{ts}] [{tag}]{R} {msg}", flush=True)

def prefix(name, color): return f"{B}{color}[{name}]{R} "

def stream_output(proc, name, color):
    label = prefix(name, color)
    try:
        for line in iter(proc.stdout.readline, b""):
            text = line.decode("utf-8", errors="replace").rstrip()
            if text:
                ts = datetime.now().strftime("%H:%M:%S")
                print(f"{color}[{ts}]{R} {label}{text}", flush=True)
    except Exception: pass

def run_quiet(cmd, cwd=None, env=None, timeout=120):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout + r.stderr
    except Exception as e:
        return False, str(e)

def load_env_file():
    p = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(p): return
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line: continue
            k, _, v = line.partition("=")
            if k.strip() not in os.environ: os.environ[k.strip()] = v.strip()

def build_db_env(svc):
    env = os.environ.copy()
    # Add project root to PYTHONPATH so shared_kafka is importable
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = BASE_DIR + (os.pathsep + existing if existing else "")
    if svc.get("db") == "postgresql":
        env["DB_HOST"]=env.get("PG_HOST","127.0.0.1")
        env["DB_PORT"]=env.get("PG_PORT","5433")
        env["DB_USER"]=env.get("PG_USER","postgres")
        env["DB_PASSWORD"]=env.get("PG_PASSWORD","123456")
    return env


def wait_port(host, port, timeout=60, label=""):
    start = time.time()
    while time.time()-start < timeout:
        try:
            with socket.create_connection((host, port), timeout=2): return True
        except (socket.error, OSError): time.sleep(1)
    log("TIMEOUT", f"{label} {host}:{port} not ready after {timeout}s", WARN)
    return False

# ═══════════════════════════════════════════════════════════
#  INTERACTIVE MENU
# ═══════════════════════════════════════════════════════════
PHASES = [
    ("Setup .env file",                  "setup_env"),
    ("Install pip dependencies",         "install_deps"),
    ("Start Docker infra (DB+Kafka)",    "docker_infra"),
    ("Wait for databases",               "wait_dbs"),
    ("Create MySQL databases",           "create_mysql"),
    ("Run Django migrations",            "migrate"),
    ("Setup CDC outbox tables",          "outbox"),
    ("Start Django services",            "start_svcs"),
    ("Seed data (if empty)",             "seed"),
    ("Register Debezium connectors",     "debezium"),
    ("Start Kafka consumers",            "kafka_consumers"),
    ("Start React frontend",             "frontend"),
]

def show_menu():
    print(f"\n{B}{'═'*60}{R}")
    print(f"{B}  E-Commerce Microservices — Local Setup & Run{R}")
    print(f"{B}{'═'*60}{R}\n")
    print(f"  Select phases to run (default: ALL):\n")
    for i, (label, _) in enumerate(PHASES):
        print(f"  {OK}{i+1:>2}{R}. {label}")
    print(f"\n  {INFO} a{R} = Run ALL phases")
    print(f"  {INFO} s{R} = Skip setup, start services only (phases 8-12)")
    print(f"  {INFO} q{R} = Quit\n")
    print(f"  Or type phase numbers separated by comma (e.g. 1,3,6,8)")
    print(f"  {B}{'─'*60}{R}")

    choice = input(f"  {B}Your choice [a]: {R}").strip().lower()
    if not choice or choice == 'a':
        return set(range(len(PHASES)))
    elif choice == 'q':
        sys.exit(0)
    elif choice == 's':
        return {7, 8, 9, 10, 11}  # phases 8-12 (0-indexed: 7-11)
    else:
        try:
            nums = [int(x.strip())-1 for x in choice.split(',')]
            return set(n for n in nums if 0 <= n < len(PHASES))
        except ValueError:
            print(f"  {ERR}Invalid input, running ALL phases{R}", flush=True)
            return set(range(len(PHASES)))

# ═══════════════════════════════════════════════════════════
#  PHASE IMPLEMENTATIONS
# ═══════════════════════════════════════════════════════════

def phase_setup_env():
    env_file = os.path.join(BASE_DIR, ".env")
    env_local = os.path.join(BASE_DIR, ".env.local")
    if not os.path.exists(env_file) and os.path.exists(env_local):
        shutil.copy2(env_local, env_file)
        log("ENV", "Copied .env.local → .env", OK)
    else:
        log("ENV", ".env already exists", OK)
    load_env_file()

def phase_install_deps():
    log("DEPS", "Installing Python dependencies...")
    for svc in SERVICES:
        req = os.path.join(BASE_DIR, svc["dir"], "requirements.txt")
        if os.path.exists(req):
            log("DEPS", f"  Installing {svc['name']}...")
            ok, out = run_quiet([sys.executable, "-m", "pip", "install", "-q", "-r", req])
            st = f"{OK}OK{R}" if ok else f"{ERR}FAIL{R}"
            log("DEPS", f"  {svc['name']}: {st}")
    run_quiet([sys.executable, "-m", "pip", "install", "-q", "kafka-python", "requests"])
    log("DEPS", "Dependencies installed", OK)

def phase_docker_infra():
    log("DOCKER", "Starting Docker infrastructure...")
    dc = ["docker", "compose"] if shutil.which("docker") else ["docker-compose"]
    main_f = os.path.join(BASE_DIR, "docker-compose.yml")
    kafka_f = os.path.join(BASE_DIR, "docker-compose.kafka.yml")

    log("DOCKER", "  Starting PostgreSQL + MySQL...")
    ok, out = run_quiet(dc + ["-f", main_f, "up", "-d", "postgres", "mysql"], cwd=BASE_DIR, timeout=120)
    log("DOCKER", f"  DB containers: {f'{OK}OK{R}' if ok else f'{WARN}may already exist{R}'}")

    if os.path.exists(kafka_f):
        log("DOCKER", "  Starting Kafka + Debezium + Kafka UI...")
        ok, out = run_quiet(dc + ["-f", kafka_f, "up", "-d"], cwd=BASE_DIR, timeout=120)
        log("DOCKER", f"  Kafka infra: {f'{OK}OK{R}' if ok else f'{WARN}may already exist{R}'}")

def phase_wait_dbs():
    log("WAIT", "Waiting for databases...")
    pg_h, pg_p = os.environ.get("PG_HOST","127.0.0.1"), int(os.environ.get("PG_PORT","5433"))
    my_h, my_p = os.environ.get("DB_HOST","127.0.0.1"), int(os.environ.get("DB_PORT","3306"))
    if wait_port(pg_h, pg_p, 60, "PostgreSQL"):
        log("WAIT", f"  PostgreSQL ready ({pg_h}:{pg_p})", OK)
    if wait_port(my_h, my_p, 60, "MySQL"):
        log("WAIT", f"  MySQL ready ({my_h}:{my_p})", OK)

def phase_create_mysql():
    log("MYSQL", "Creating MySQL databases...")
    h = os.environ.get("DB_HOST","127.0.0.1")
    p = os.environ.get("DB_PORT","3306")
    u = os.environ.get("DB_USER","root")
    pw = os.environ.get("DB_PASSWORD","")
    try:
        import MySQLdb
        conn = MySQLdb.connect(host=h, port=int(p), user=u, passwd=pw)
        cur = conn.cursor()
        for db in MYSQL_DBS:
            try:
                cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                log("MYSQL", f"  {db}: {OK}OK{R}")
            except Exception as e:
                log("MYSQL", f"  {db}: {WARN}{e}{R}")
        conn.commit(); cur.close(); conn.close()
    except ImportError:
        log("MYSQL", "mysqlclient not installed, using CLI fallback...", WARN)
        for db in MYSQL_DBS:
            cmd = f'mysql -h {h} -P {p} -u {u}'
            if pw: cmd += f' -p{pw}'
            cmd += f' -e "CREATE DATABASE IF NOT EXISTS `{db}`"'
            os.system(cmd)
    except Exception as e:
        log("MYSQL", f"Error: {e}", ERR)

def phase_migrate():
    log("MIGRATE", "Running Django migrations...")
    for idx, svc in enumerate(SERVICES):
        svc_dir = os.path.join(BASE_DIR, svc["dir"])
        mp = os.path.join(svc_dir, "manage.py")
        if not os.path.exists(mp): continue
        svc_env = build_db_env(svc)
        run_quiet([sys.executable, mp, "makemigrations", "--no-input", "--skip-checks"], cwd=svc_dir, env=svc_env, timeout=60)
        ok, _ = run_quiet([sys.executable, mp, "migrate", "--fake-initial", "--no-input", "--skip-checks"], cwd=svc_dir, env=svc_env, timeout=60)
        st = f"{OK}OK{R}" if ok else f"{ERR}FAIL{R}"
        log("MIGRATE", f"  {svc['name']}: {st}")

def phase_outbox():
    log("OUTBOX", "Creating CDC outbox tables...")
    for name in OUTBOX_SVCS:
        svc = next((s for s in SERVICES if s["name"]==name), None)
        if not svc: continue
        svc_dir = os.path.join(BASE_DIR, svc["dir"])
        mp = os.path.join(svc_dir, "manage.py")
        ok, _ = run_quiet([sys.executable, mp, "setup_outbox", "--skip-checks"], cwd=svc_dir, env=build_db_env(svc), timeout=30)
        st = f"{OK}OK{R}" if ok else f"{WARN}SKIP{R}"
        log("OUTBOX", f"  {name}: {st}")
    log("OUTBOX", f"  product-service: creates on consumer start")

def phase_start_svcs():
    log("START", "Starting Django services...")
    threads = []
    for idx, svc in enumerate(SERVICES):
        color = C[idx % len(C)]
        def launch(s=svc, c=color):
            svc_dir = os.path.join(BASE_DIR, s["dir"])
            mp = os.path.join(svc_dir, "manage.py")
            if not os.path.exists(mp): return
            svc_env = build_db_env(s)
            wsgi = WSGI.get(s["name"])
            if wsgi:
                cmd = [sys.executable, "-m", "waitress", f"--listen=0.0.0.0:{s['port']}", "--threads=8", wsgi]
            else:
                cmd = [sys.executable, mp, "runserver", f"0.0.0.0:{s['port']}", "--noreload"]
            try:
                proc = subprocess.Popen(cmd, cwd=svc_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, env=svc_env)
                t = threading.Thread(target=stream_output, args=(proc, s["name"], c), daemon=True)
                t.start()
                processes.append(proc)
                log("START", f"  {s['name']} → http://127.0.0.1:{s['port']}", OK)
            except Exception as e:
                log("ERROR", f"  {s['name']}: {e}", ERR)
        t = threading.Thread(target=launch, daemon=True)
        t.start(); threads.append(t); time.sleep(0.3)
    for t in threads: t.join()

def phase_seed():
    log("SEED", "Checking if seed data needed...")
    time.sleep(3)
    try:
        import requests as req
        r = req.get("http://127.0.0.1:8004/api/products/", timeout=5)
        data = r.json()
        products = data if isinstance(data, list) else data.get('results', [])
        if len(products) > 0:
            log("SEED", f"Data exists ({len(products)} products), skipping", OK)
            return
    except Exception: pass
    seed_f = os.path.join(BASE_DIR, "seed_data.py")
    if not os.path.exists(seed_f):
        log("SEED", "seed_data.py not found", WARN); return
    log("SEED", "Seeding databases...")
    ok, _ = run_quiet([sys.executable, seed_f], cwd=BASE_DIR, timeout=120)
    log("SEED", "Seed complete" if ok else "Seed had partial failures", OK if ok else WARN)

def phase_debezium():
    if os.environ.get("DEBEZIUM_AUTO_REGISTER","").lower() not in ("true","1"):
        log("DEBEZIUM", "Auto-register disabled, skipping", WARN); return
    log("DEBEZIUM", "Registering CDC connectors...")
    dh = os.environ.get("DEBEZIUM_HOST","127.0.0.1:8083")
    host, _, port = dh.partition(":"); port = port or "8083"
    if not wait_port(host, int(port), 60, "Debezium"):
        log("DEBEZIUM", "Debezium not ready", WARN); return
    sys.path.insert(0, BASE_DIR)
    try:
        from shared_kafka.debezium_setup import register_all_connectors
        register_all_connectors()
        log("DEBEZIUM", "CDC connectors registered", OK)
    except Exception as e:
        log("DEBEZIUM", f"Error: {e}", WARN)

def phase_kafka_consumers():
    log("KAFKA", "Starting Kafka consumers...")
    for name in KAFKA_CONSUMER_SVCS:
        svc = next((s for s in SERVICES if s["name"]==name), None)
        if not svc: continue
        svc_dir = os.path.join(BASE_DIR, svc["dir"])
        mp = os.path.join(svc_dir, "manage.py")
        if not os.path.exists(mp): continue
        svc_env = build_db_env(svc)
        color = C[(SERVICES.index(svc)+6) % len(C)]
        try:
            proc = subprocess.Popen([sys.executable, mp, "run_kafka_consumer", "--skip-checks"], cwd=svc_dir,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, env=svc_env)
            threading.Thread(target=stream_output, args=(proc, f"{name}-consumer", color), daemon=True).start()
            processes.append(proc)
            log("KAFKA", f"  {name} consumer started", OK)
        except Exception as e:
            log("KAFKA", f"  {name}: {e}", ERR)

def phase_frontend():
    fd = os.path.join(BASE_DIR, FRONTEND["dir"])
    if not os.path.exists(os.path.join(fd, "package.json")):
        log("FRONTEND", "package.json not found, skipping", WARN); return
    if not os.path.exists(os.path.join(fd, "node_modules")):
        log("FRONTEND", "Installing npm dependencies...")
        npm = "npm.cmd" if sys.platform == "win32" else "npm"
        run_quiet([npm, "install"], cwd=fd, timeout=120)
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    proc = subprocess.Popen([npm, "run", "dev"], cwd=fd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1)
    threading.Thread(target=stream_output, args=(proc, "frontend", C[0]), daemon=True).start()
    processes.append(proc)
    log("START", f"  Frontend → http://127.0.0.1:{FRONTEND['port']}", OK)

# Mapping
PHASE_FNS = {
    "setup_env": phase_setup_env, "install_deps": phase_install_deps,
    "docker_infra": phase_docker_infra, "wait_dbs": phase_wait_dbs,
    "create_mysql": phase_create_mysql, "migrate": phase_migrate,
    "outbox": phase_outbox, "start_svcs": phase_start_svcs,
    "seed": phase_seed, "debezium": phase_debezium,
    "kafka_consumers": phase_kafka_consumers, "frontend": phase_frontend,
}

def shutdown(sig=None, frame=None):
    print(f"\n{ERR}[SHUTDOWN]{R} Stopping all services...", flush=True)
    for p in processes:
        if p and p.poll() is None:
            try: p.terminate()
            except: pass
    time.sleep(1)
    for p in processes:
        if p and p.poll() is None:
            try: p.kill()
            except: pass
    print(f"{ERR}[SHUTDOWN]{R} Done.", flush=True)
    sys.exit(0)

def main():
    selected = show_menu()
    t0 = time.time()
    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"): signal.signal(signal.SIGTERM, shutdown)

    # Always load env first
    load_env_file()

    for idx, (label, key) in enumerate(PHASES):
        if idx in selected:
            log(f"PHASE {idx+1}/{len(PHASES)}", label, INFO)
            PHASE_FNS[key]()
            print(flush=True)

    elapsed = time.time() - t0
    print(f"\n{B}{'═'*60}{R}", flush=True)
    print(f"{B}  Done in {elapsed:.1f}s. Press Ctrl+C to stop.{R}", flush=True)
    print(f"{B}{'═'*60}{R}\n", flush=True)
    for idx, svc in enumerate(SERVICES):
        print(f"  {C[idx%len(C)]}●{R} {svc['name']:<28} http://127.0.0.1:{svc['port']}", flush=True)
    print(f"\n  {INFO}●{R} {'Kafka UI':<28} http://127.0.0.1:8099", flush=True)
    print(f"  {INFO}●{R} {'Debezium':<28} http://127.0.0.1:8083", flush=True)
    print(f"  {INFO}●{R} {'Frontend':<28} http://127.0.0.1:{FRONTEND['port']}\n", flush=True)

    try:
        while True:
            time.sleep(2)
            for i, (svc, proc) in enumerate(zip(SERVICES, processes[:len(SERVICES)])):
                if proc and proc.poll() is not None:
                    log("RESTART", f"{svc['name']} crashed, restarting...", WARN)
                    svc_dir = os.path.join(BASE_DIR, svc["dir"])
                    svc_env = build_db_env(svc)
                    wsgi = WSGI.get(svc["name"])
                    cmd = [sys.executable,"-m","waitress",f"--listen=0.0.0.0:{svc['port']}","--threads=8",wsgi] if wsgi else [sys.executable,os.path.join(svc_dir,"manage.py"),"runserver",f"0.0.0.0:{svc['port']}","--noreload"]
                    try:
                        new = subprocess.Popen(cmd, cwd=svc_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, env=svc_env)
                        threading.Thread(target=stream_output, args=(new, svc["name"], C[i%len(C)]), daemon=True).start()
                        processes[i] = new
                    except: pass
    except KeyboardInterrupt:
        shutdown()

if __name__ == "__main__":
    main()
