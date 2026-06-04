"""
Django management command: Seed user behavior data + Train all AI models.

Usage:
  python manage.py train_ai [--num-users 50] [--actions-per-user 80] [--epochs 50]
  python manage.py train_ai --seed-only
  python manage.py train_ai --train-only

This command:
  1. Fetches real customers from customer-service and products from product-service
  2. Seeds session-based UserBehavior data (view, click, add_to_cart, purchase)
  3. Trains the LSTM/GRU/Transformer sequence models with action embedding
  4. Builds the FAISS vector index for RAG
  5. Builds the Neo4j Knowledge Graph (if available)
"""
import random
import json
import logging
from django.core.management.base import BaseCommand
from django.conf import settings
import requests

from app.models import UserBehavior, ViewEvent, PurchaseEvent

logger = logging.getLogger(__name__)
TIMEOUT = 10


def _get_products():
    try:
        url = f"{settings.PRODUCT_SERVICE_URL}/api/products/"
        resp = requests.get(url, timeout=TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and 'results' in data:
                return data['results']
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.warning(f"Cannot fetch products: {e}")
    return []


def _get_categories():
    try:
        url = f"{settings.PRODUCT_SERVICE_URL}/api/categories/"
        resp = requests.get(url, timeout=TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            cats = data.get('categories', data) if isinstance(data, dict) else data
            return cats if isinstance(cats, list) else []
    except Exception as e:
        logger.warning(f"Cannot fetch categories: {e}")
    return []


def _get_customers():
    customer_url = getattr(settings, 'CUSTOMER_SERVICE_URL', None)
    if not customer_url:
        customer_url = 'http://127.0.0.1:8001'
    try:
        resp = requests.get(f"{customer_url}/api/customers/", timeout=TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and 'results' in data:
                return data['results']
            if isinstance(data, dict) and 'customers' in data:
                return data['customers']
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.warning(f"Cannot fetch customers: {e}")
    return []


FALLBACK_PRODUCTS = [
    {'id': 1, 'name': 'Dune', 'description': 'Epic sci-fi saga by Frank Herbert', 'price': 185000, 'category': 'Fiction', 'category_id': 1},
    {'id': 2, 'name': '1984', 'description': 'Dystopian classic by George Orwell', 'price': 129000, 'category': 'Fiction', 'category_id': 1},
    {'id': 3, 'name': 'The Great Gatsby', 'description': 'American dream tragedy by F. Scott Fitzgerald', 'price': 115000, 'category': 'Fiction', 'category_id': 1},
    {'id': 4, 'name': 'To Kill a Mockingbird', 'description': 'Justice and morality novel by Harper Lee', 'price': 135000, 'category': 'Fiction', 'category_id': 1},
    {'id': 5, 'name': "Harry Potter and the Sorcerer's Stone", 'description': 'Magic and adventure by J.K. Rowling', 'price': 165000, 'category': 'Fiction', 'category_id': 1},
    {'id': 6, 'name': 'A Brief History of Time', 'description': 'Cosmology explained by Stephen Hawking', 'price': 145000, 'category': 'Science', 'category_id': 2},
    {'id': 7, 'name': 'Sapiens', 'description': 'A brief history of humankind by Yuval Noah Harari', 'price': 175000, 'category': 'Science', 'category_id': 2},
    {'id': 8, 'name': 'Clean Code', 'description': 'Agile software craftsmanship by Robert C. Martin', 'price': 220000, 'category': 'Technology', 'category_id': 3},
    {'id': 9, 'name': 'The Pragmatic Programmer', 'description': 'From journeyman to master by Andrew Hunt', 'price': 210000, 'category': 'Technology', 'category_id': 3},
    {'id': 10, 'name': 'Design Patterns', 'description': 'GoF patterns book by Gang of Four', 'price': 235000, 'category': 'Technology', 'category_id': 3},
    {'id': 11, 'name': 'iPhone 15 Pro', 'description': 'Apple flagship smartphone with A17 Pro chip', 'price': 29990000, 'category': 'Smartphones', 'category_id': 4},
    {'id': 12, 'name': 'Samsung Galaxy S24', 'description': 'Samsung flagship phone with Galaxy AI', 'price': 22990000, 'category': 'Smartphones', 'category_id': 4},
    {'id': 13, 'name': 'Xiaomi 14', 'description': 'Leica camera smartphone with Snapdragon 8 Gen 3', 'price': 18990000, 'category': 'Smartphones', 'category_id': 4},
    {'id': 14, 'name': 'MacBook Pro 14 M3', 'description': 'Apple M3 Pro laptop for professionals', 'price': 52990000, 'category': 'Laptops', 'category_id': 5},
    {'id': 15, 'name': 'Dell XPS 15', 'description': 'Premium Windows laptop with OLED display', 'price': 38990000, 'category': 'Laptops', 'category_id': 5},
    {'id': 16, 'name': 'Asus ROG Zephyrus G14', 'description': 'Gaming laptop with AMD Ryzen 9 and RTX 4060', 'price': 35990000, 'category': 'Laptops', 'category_id': 5},
    {'id': 17, 'name': 'Sony WH-1000XM5', 'description': 'Industry-leading noise cancelling headphones', 'price': 8490000, 'category': 'Audio', 'category_id': 6},
    {'id': 18, 'name': 'Apple AirPods Pro 2', 'description': 'True wireless earbuds with H2 chip and ANC', 'price': 6290000, 'category': 'Audio', 'category_id': 6},
    {'id': 19, 'name': 'JBL Charge 5', 'description': 'Portable waterproof Bluetooth speaker', 'price': 3590000, 'category': 'Audio', 'category_id': 6},
    {'id': 20, 'name': 'Samsung Galaxy Tab S9', 'description': 'Premium Android tablet with S-Pen', 'price': 19990000, 'category': 'Smartphones', 'category_id': 4},
    {'id': 21, 'name': 'Classic White Oxford Shirt', 'description': "Men's formal cotton shirt", 'price': 450000, 'category': "Men's Clothing", 'category_id': 7},
    {'id': 22, 'name': 'Slim Fit Chino Pants', 'description': "Men's casual khaki pants", 'price': 520000, 'category': "Men's Clothing", 'category_id': 7},
    {'id': 23, 'name': 'Floral Summer Dress', 'description': "Women's chiffon summer dress", 'price': 490000, 'category': "Women's Clothing", 'category_id': 8},
    {'id': 24, 'name': 'High-Waist Skinny Jeans', 'description': "Women's stretch denim jeans", 'price': 580000, 'category': "Women's Clothing", 'category_id': 8},
    {'id': 25, 'name': 'Leather Belt', 'description': 'Genuine leather belt for all genders', 'price': 280000, 'category': 'Accessories', 'category_id': 9},
    {'id': 26, 'name': 'Canvas Tote Bag', 'description': 'Everyday canvas tote bag', 'price': 320000, 'category': 'Accessories', 'category_id': 9},
    {'id': 27, 'name': 'Polo T-Shirt', 'description': "Men's pique cotton polo shirt", 'price': 380000, 'category': "Men's Clothing", 'category_id': 7},
    {'id': 28, 'name': 'Denim Jacket', 'description': "Men's indigo denim jacket", 'price': 680000, 'category': "Men's Clothing", 'category_id': 7},
    {'id': 29, 'name': 'Knit Cardigan', 'description': "Women's cozy wool blend cardigan", 'price': 620000, 'category': "Women's Clothing", 'category_id': 8},
    {'id': 30, 'name': 'Wrap Midi Dress', 'description': "Women's viscose wrap dress", 'price': 550000, 'category': "Women's Clothing", 'category_id': 8},
]

FALLBACK_CATEGORIES = [
    {'id': 1, 'name': 'Fiction'}, {'id': 2, 'name': 'Science'}, {'id': 3, 'name': 'Technology'},
    {'id': 4, 'name': 'Smartphones'}, {'id': 5, 'name': 'Laptops'}, {'id': 6, 'name': 'Audio'},
    {'id': 7, 'name': "Men's Clothing"}, {'id': 8, 'name': "Women's Clothing"}, {'id': 9, 'name': 'Accessories'},
]

POPULARITY_WEIGHTS = {
    'Fiction': 1.5, 'Science': 1.2, 'Technology': 1.3,
    'Smartphones': 2.0, 'Laptops': 1.4, 'Audio': 1.3,
    "Men's Clothing": 1.1, "Women's Clothing": 1.1, 'Accessories': 0.9,
}


def _generate_session(preferred_ids, all_product_ids, session_length):
    """
    Generate a realistic browsing session with funnel logic:
    view -> view -> click -> maybe add_to_cart -> maybe purchase
    """
    session = []
    for _ in range(session_length):
        if preferred_ids and random.random() < 0.75:
            pid = random.choice(preferred_ids)
        else:
            pid = random.choice(all_product_ids)

        if not session:
            session.append((pid, 'view'))
            continue

        last_action = session[-1][1]
        if last_action == 'view':
            if random.random() < 0.45:
                session.append((pid, 'click'))
            else:
                session.append((pid, 'view'))
        elif last_action == 'click':
            if random.random() < 0.35:
                session.append((session[-1][0], 'add_to_cart'))
            else:
                session.append((pid, 'view'))
        elif last_action == 'add_to_cart':
            if random.random() < 0.50:
                session.append((session[-1][0], 'purchase'))
            else:
                session.append((pid, 'view'))
        elif last_action == 'purchase':
            session.append((pid, 'view'))
        else:
            session.append((pid, 'view'))
    return session


class Command(BaseCommand):
    help = 'Seed user behavior data and train all AI models (LSTM, Neo4j graph, FAISS)'
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument('--num-users', type=int, default=50, help='Number of simulated users (fallback if no real customers)')
        parser.add_argument('--actions-per-user', type=int, default=80, help='Actions per user')
        parser.add_argument('--epochs', type=int, default=50, help='Training epochs')
        parser.add_argument('--seq-len', type=int, default=10, help='Sequence length for LSTM')
        parser.add_argument('--lr', type=float, default=0.001, help='Learning rate')
        parser.add_argument('--batch-size', type=int, default=32, help='Batch size')
        parser.add_argument('--patience', type=int, default=7, help='Early stopping patience')
        parser.add_argument('--seed-only', action='store_true', help='Only seed data, skip training')
        parser.add_argument('--train-only', action='store_true', help='Only train, skip seeding')
        parser.add_argument('--force-retrain', action='store_true', help='Force retrain even if artifacts exist')
        parser.add_argument('--clear-behaviors', action='store_true', help='Clear all existing behavior data before seeding')

    def handle(self, *args, **options):
        num_users_fallback = options['num_users']
        actions_per_user = options['actions_per_user']
        epochs = options['epochs']
        seq_len = options['seq_len']
        lr = options['lr']
        batch_size = options['batch_size']
        patience_val = options['patience']
        seed_only = options['seed_only']
        train_only = options['train_only']
        force_retrain = options['force_retrain']
        clear_behaviors = options['clear_behaviors']

        products = _get_products()
        categories = _get_categories()
        if not products:
            self.stdout.write(self.style.WARNING('Product service offline — using fallback catalog'))
            products = FALLBACK_PRODUCTS
            categories = FALLBACK_CATEGORIES
        else:
            self.stdout.write(self.style.SUCCESS(f'Fetched {len(products)} products from product-service'))

        product_ids = [p['id'] for p in products]

        # ── Step 1: Seed behavior data ────────────────────────────────
        if not train_only:
            self.stdout.write('\n' + '=' * 60)
            self.stdout.write('  STEP 1: Seeding User Behavior Data')
            self.stdout.write('=' * 60)

            if clear_behaviors:
                old_count = UserBehavior.objects.count()
                UserBehavior.objects.all().delete()
                ViewEvent.objects.all().delete()
                PurchaseEvent.objects.all().delete()
                self.stdout.write(self.style.WARNING(
                    f'  Cleared {old_count} old behaviors + view/purchase events'))

            customers = _get_customers()
            if customers:
                customer_ids = [c['id'] for c in customers]
                self.stdout.write(self.style.SUCCESS(
                    f'  Fetched {len(customer_ids)} real customers from customer-service'))
            else:
                customer_ids = list(range(1, num_users_fallback + 1))
                self.stdout.write(self.style.WARNING(
                    f'  Customer service offline — using {len(customer_ids)} fallback user IDs'))

            cat_products = {}
            for p in products:
                cat = p.get('category', 'Unknown')
                cat_products.setdefault(cat, []).append(p['id'])

            cat_list = list(cat_products.keys())
            created = 0

            for user_id in customer_ids:
                num_preferred = random.randint(1, min(3, len(cat_list)))
                preferred_cats = random.sample(cat_list, num_preferred)
                preferred_ids = []
                for c in preferred_cats:
                    preferred_ids.extend(cat_products[c])

                num_sessions = random.randint(3, 8)
                total_actions = 0
                for _ in range(num_sessions):
                    session_len = random.randint(4, min(15, actions_per_user - total_actions))
                    if session_len <= 0:
                        break

                    session = _generate_session(preferred_ids, product_ids, session_len)

                    for pid, action in session:
                        UserBehavior.objects.create(user_id=user_id, product_id=pid, action=action)
                        created += 1
                        total_actions += 1

                        if action == 'view':
                            ViewEvent.objects.create(customer_id=user_id, product_id=pid)
                        elif action == 'purchase':
                            PurchaseEvent.objects.create(
                                customer_id=user_id, product_id=pid,
                                order_id=random.randint(1000, 9999))

                    if total_actions >= actions_per_user:
                        break

                re_engage_count = random.randint(1, 3)
                recent = UserBehavior.objects.filter(user_id=user_id).order_by('-timestamp')[:10]
                recent_pids = [b.product_id for b in recent]
                for _ in range(re_engage_count):
                    if recent_pids:
                        pid = random.choice(recent_pids)
                        UserBehavior.objects.create(user_id=user_id, product_id=pid, action='view')
                        ViewEvent.objects.create(customer_id=user_id, product_id=pid)
                        created += 1

            self.stdout.write(self.style.SUCCESS(
                f'  Created {created} behaviors for {len(customer_ids)} users'))
            behavior_summary = UserBehavior.objects.values('action').annotate(
                count=__import__('django.db.models', fromlist=['Count']).Count('id')
            )
            for b in behavior_summary:
                self.stdout.write(f"    {b['action']}: {b['count']}")

        if seed_only:
            self.stdout.write(self.style.SUCCESS('\nSeed complete (training skipped).'))
            return

        # ── Step 2: Train LSTM ────────────────────────────────────────
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  STEP 2: Training Sequence Models (LSTM/GRU/Transformer)')
        self.stdout.write('=' * 60)

        try:
            from app.ai.train_ai import lstm_service, MODEL_PATH, METADATA_PATH

            if MODEL_PATH.exists() and METADATA_PATH.exists() and not force_retrain:
                self.stdout.write(self.style.SUCCESS(
                    '  Model already exists — reusing artifact (use --force-retrain to retrain).'))
            else:
                behaviors = list(UserBehavior.objects.all().order_by('timestamp')
                                 .values('user_id', 'product_id', 'action', 'timestamp'))
                self.stdout.write(f'  Training data: {len(behaviors)} behavior records')

                result = lstm_service.train(
                    behaviors, epochs=epochs, lr=lr,
                    seq_len=seq_len, batch_size=batch_size, patience=patience_val)

                if result.get('success'):
                    self.stdout.write(self.style.SUCCESS(
                        f"  Best model: {result['best_model'].upper()}"))
                    self.stdout.write(
                        f"  Sequences={result['num_sequences']} | "
                        f"split(train/val/test)={result['split']['train']}/"
                        f"{result['split']['val']}/{result['split']['test']}")
                    self.stdout.write("  Benchmark:")
                    for model_name, scores in (result.get('benchmark') or {}).items():
                        self.stdout.write(
                            f"    {model_name.upper()}: "
                            f"acc={scores.get('test_acc', 0):.4f}, "
                            f"hitrate@5={scores.get('hitrate@5', 0):.4f}, "
                            f"hitrate@10={scores.get('hitrate@10', 0):.4f}, "
                            f"ndcg@5={scores.get('ndcg@5', 0):.4f}")
                    self.stdout.write(f"\n  Charts saved in: {result.get('report_dir')}")
                else:
                    self.stdout.write(self.style.WARNING(f"  Training issue: {result}"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'  Training failed: {e}'))
            import traceback
            traceback.print_exc()

        # ── Step 3: Build FAISS index ─────────────────────────────────
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  STEP 3: Building FAISS Vector Index (for RAG)')
        self.stdout.write('=' * 60)

        try:
            from app.ai.rag_service import rag_service, FAISS_INDEX_PATH, PRODUCT_META_PATH

            if FAISS_INDEX_PATH.exists() and PRODUCT_META_PATH.exists() and not force_retrain:
                self.stdout.write(self.style.SUCCESS(
                    '  FAISS index already exists — reusing artifact (skip rebuild).'))
            else:
                result = rag_service.build_index(products)
                if result.get('success'):
                    self.stdout.write(self.style.SUCCESS(
                        f"  FAISS index built: {result['num_products']} products, "
                        f"dim={result['embedding_dim']}"))
                else:
                    self.stdout.write(self.style.WARNING(f"  FAISS build issue: {result}"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'  FAISS build failed: {e}'))

        # ── Step 4: Build Neo4j graph ─────────────────────────────────
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  STEP 4: Building Neo4j Knowledge Graph')
        self.stdout.write('=' * 60)

        try:
            from app.ai.graph_service import neo4j_service
            behaviors = list(UserBehavior.objects.all().values('user_id', 'product_id', 'action'))
            result = neo4j_service.build_graph(products, categories, behaviors)
            if result.get('success'):
                self.stdout.write(self.style.SUCCESS(
                    f"  Graph built: {result['users']} users, "
                    f"{result['products']} products, "
                    f"{result['categories']} categories"))
            else:
                self.stdout.write(self.style.WARNING(f"  Graph build issue: {result}"))
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'  Neo4j graph build skipped (Neo4j not available): {e}'))

        # ── Summary ──────────────────────────────────────────────────
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  AI Training Complete!')
        self.stdout.write('=' * 60)
        self.stdout.write(f'  Total behaviors in DB: {UserBehavior.objects.count()}')
        self.stdout.write(f'  Total view events:     {ViewEvent.objects.count()}')
        self.stdout.write(f'  Total purchase events: {PurchaseEvent.objects.count()}')
        self.stdout.write('')
