"""
seed_data.py - Seed all microservice databases via HTTP API calls.
Run: python seed_data.py
Requires all services to be running (python run_all_local.py)
"""
import requests
import sys

BASE = {
    'product':  'http://localhost:8004',
    'customer': 'http://localhost:8001',
    'staff':    'http://localhost:8002',
    'ship':     'http://localhost:8009',
}

OK  = '\033[92m[OK]\033[0m'
ERR = '\033[91m[ERR]\033[0m'
SKP = '\033[93m[SKIP]\033[0m'


def post(url, data, label=''):
    try:
        r = requests.post(url, json=data, timeout=10)
        if r.status_code in (200, 201):
            print(f"  {OK} {label}")
            return r.json()
        else:
            print(f"  {ERR} {label} => {r.status_code}: {r.text[:200]}")
            return None
    except Exception as e:
        print(f"  {ERR} {label} => {e}")
        return None


def get(url):
    try:
        r = requests.get(url, timeout=10)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


# ─── 1. PRODUCT-SERVICE: Categories ─────────────────────────────────────────
print("\n[1] Seeding Product-Service Categories...")

CATEGORIES = [
    # BOOK
    {'name': 'Fiction',        'domain': 'BOOK',        'description': 'Fiction books'},
    {'name': 'Science',        'domain': 'BOOK',        'description': 'Science books'},
    {'name': 'Technology',     'domain': 'BOOK',        'description': 'Tech & programming books'},
    # ELECTRONICS
    {'name': 'Smartphones',    'domain': 'ELECTRONICS', 'description': 'Mobile phones'},
    {'name': 'Laptops',        'domain': 'ELECTRONICS', 'description': 'Laptops & notebooks'},
    {'name': 'Audio',          'domain': 'ELECTRONICS', 'description': 'Headphones & speakers'},
    # FASHION
    {'name': "Men's Clothing", 'domain': 'FASHION',     'description': "Men's apparel"},
    {'name': "Women's Clothing",'domain': 'FASHION',    'description': "Women's apparel"},
    {'name': 'Accessories',    'domain': 'FASHION',     'description': 'Bags, belts, hats'},
]

cat_ids = {}
for c in CATEGORIES:
    res = post(f"{BASE['product']}/api/categories/", c, f"Category: {c['name']}")
    if res and 'category' in res:
        cat_ids[c['name']] = res['category']['id']
    elif res and 'id' in res:
        cat_ids[c['name']] = res['id']

# Fallback: load existing categories
if not cat_ids:
    data = get(f"{BASE['product']}/api/categories/")
    cats = data.get('categories', data) if isinstance(data, dict) else data
    for c in (cats if isinstance(cats, list) else []):
        cat_ids[c['name']] = c['id']

print(f"  Category IDs: {cat_ids}")


# ─── 2. PRODUCT-SERVICE: Books (10) ─────────────────────────────────────────
print("\n[2] Seeding Books (10)...")

def cat(name):
    return cat_ids.get(name, 1)

BOOKS = [
    {'name': 'Dune', 'description': 'Epic sci-fi saga', 'price': 185000, 'stock': 50, 'category_id': cat('Fiction'), 'author': 'Frank Herbert', 'publisher': 'Ace Books', 'isbn': '978-0441013593', 'pages': 412, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8353687-L.jpg'},
    {'name': '1984', 'description': 'Dystopian classic', 'price': 129000, 'stock': 60, 'category_id': cat('Fiction'), 'author': 'George Orwell', 'publisher': 'Secker & Warburg', 'isbn': '978-0451524935', 'pages': 328, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8575708-L.jpg'},
    {'name': 'The Great Gatsby', 'description': 'American dream tragedy', 'price': 115000, 'stock': 45, 'category_id': cat('Fiction'), 'author': 'F. Scott Fitzgerald', 'publisher': 'Scribner', 'isbn': '978-0743273565', 'pages': 180, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8178420-L.jpg'},
    {'name': 'To Kill a Mockingbird', 'description': 'Justice and morality', 'price': 135000, 'stock': 40, 'category_id': cat('Fiction'), 'author': 'Harper Lee', 'publisher': 'Lippincott', 'isbn': '978-0061935466', 'pages': 336, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8887616-L.jpg'},
    {'name': "Harry Potter and the Sorcerer's Stone", 'description': 'Magic and adventure', 'price': 165000, 'stock': 80, 'category_id': cat('Fiction'), 'author': 'J.K. Rowling', 'publisher': 'Bloomsbury', 'isbn': '978-0439708180', 'pages': 309, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/10110415-L.jpg'},
    {'name': 'A Brief History of Time', 'description': 'Cosmology explained', 'price': 145000, 'stock': 35, 'category_id': cat('Science'), 'author': 'Stephen Hawking', 'publisher': 'Bantam Books', 'isbn': '978-0553380163', 'pages': 212, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8091016-L.jpg'},
    {'name': 'Sapiens', 'description': 'A brief history of humankind', 'price': 175000, 'stock': 55, 'category_id': cat('Science'), 'author': 'Yuval Noah Harari', 'publisher': 'Harper', 'isbn': '978-0062316097', 'pages': 443, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8571119-L.jpg'},
    {'name': 'Clean Code', 'description': 'Agile software craftsmanship', 'price': 220000, 'stock': 30, 'category_id': cat('Technology'), 'author': 'Robert C. Martin', 'publisher': 'Prentice Hall', 'isbn': '978-0132350884', 'pages': 431, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8091016-L.jpg'},
    {'name': 'The Pragmatic Programmer', 'description': 'From journeyman to master', 'price': 210000, 'stock': 25, 'category_id': cat('Technology'), 'author': 'Andrew Hunt', 'publisher': 'Addison-Wesley', 'isbn': '978-0201616224', 'pages': 352, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8091016-L.jpg'},
    {'name': 'Design Patterns', 'description': 'GoF patterns book', 'price': 235000, 'stock': 20, 'category_id': cat('Technology'), 'author': 'Gang of Four', 'publisher': 'Addison-Wesley', 'isbn': '978-0201633610', 'pages': 395, 'language': 'English', 'image_url': 'https://covers.openlibrary.org/b/id/8091016-L.jpg'},
]

for b in BOOKS:
    post(f"{BASE['product']}/api/products/", b, f"Book: {b['name']}")


# ─── 3. PRODUCT-SERVICE: Electronics (10) ───────────────────────────────────
print("\n[3] Seeding Electronics (10)...")

ELECTRONICS = [
    {'name': 'iPhone 15 Pro', 'description': 'Apple flagship smartphone', 'price': 29990000, 'stock': 15, 'category_id': cat('Smartphones'), 'brand': 'Apple', 'warranty': 12, 'model_number': 'A3101', 'specs': {'ram': '8GB', 'storage': '256GB', 'display': '6.1 inch OLED'}, 'image_url': 'https://store.storeimages.cdn-apple.com/4982/as-images.apple.com/is/iphone-15-pro-finish-select-202309-6-7inch-naturaltitanium.jpg'},
    {'name': 'Samsung Galaxy S24', 'description': 'Samsung flagship phone', 'price': 22990000, 'stock': 20, 'category_id': cat('Smartphones'), 'brand': 'Samsung', 'warranty': 12, 'model_number': 'SM-S921B', 'specs': {'ram': '8GB', 'storage': '256GB', 'display': '6.2 inch AMOLED'}, 'image_url': 'https://images.samsung.com/is/image/samsung/p6pim/vn/2401/gallery/vn-galaxy-s24-s921-sm-s921bzadeub-thumb-539573505'},
    {'name': 'Xiaomi 14', 'description': 'Leica camera smartphone', 'price': 18990000, 'stock': 18, 'category_id': cat('Smartphones'), 'brand': 'Xiaomi', 'warranty': 12, 'model_number': 'Xiaomi 14', 'specs': {'ram': '12GB', 'storage': '256GB', 'display': '6.36 inch AMOLED'}, 'image_url': 'https://i01.appmifile.com/v1/MI_18455B3E4DA706226CF7535A58E875F0/pms_1706167605.71942084.png'},
    {'name': 'MacBook Pro 14 M3', 'description': 'Apple M3 pro laptop', 'price': 52990000, 'stock': 8, 'category_id': cat('Laptops'), 'brand': 'Apple', 'warranty': 12, 'model_number': 'MRX33SA/A', 'specs': {'cpu': 'M3 Pro', 'ram': '18GB', 'storage': '512GB SSD', 'display': '14.2 inch Liquid Retina XDR'}, 'image_url': 'https://store.storeimages.cdn-apple.com/4982/as-images.apple.com/is/mbp14-spacegray-select-202310.jpg'},
    {'name': 'Dell XPS 15', 'description': 'Premium Windows laptop', 'price': 38990000, 'stock': 10, 'category_id': cat('Laptops'), 'brand': 'Dell', 'warranty': 12, 'model_number': 'XPS15-9530', 'specs': {'cpu': 'Intel Core i9-13900H', 'ram': '32GB', 'storage': '1TB SSD', 'display': '15.6 inch OLED'}, 'image_url': 'https://i.dell.com/is/image/DellContent/content/dam/ss2/product-images/dell-client-products/notebooks/xps-notebooks/xps-15-9530/media-gallery/black/notebook-xps-15-9530-t-black-gallery-2.psd'},
    {'name': 'Asus ROG Zephyrus G14', 'description': 'Gaming laptop AMD', 'price': 35990000, 'stock': 12, 'category_id': cat('Laptops'), 'brand': 'Asus', 'warranty': 24, 'model_number': 'GA402XV', 'specs': {'cpu': 'AMD Ryzen 9 7940HS', 'ram': '16GB', 'storage': '1TB SSD', 'gpu': 'RTX 4060'}, 'image_url': 'https://dlcdnwebimgs.asus.com/gain/BCD28FF9-2AD9-4FAE-A9B0-C10DEE7B1B51/w800/fwebp'},
    {'name': 'Sony WH-1000XM5', 'description': 'Industry-leading noise cancelling headphones', 'price': 8490000, 'stock': 25, 'category_id': cat('Audio'), 'brand': 'Sony', 'warranty': 12, 'model_number': 'WH-1000XM5', 'specs': {'type': 'Over-ear', 'battery': '30h', 'anc': True, 'connection': 'Bluetooth 5.2'}, 'image_url': 'https://www.bhphotovideo.com/images/images2500x2500/sony_wh1000xm5_b_wh_1000xm5_wireless_noise_canceling_1668269.jpg'},
    {'name': 'Apple AirPods Pro 2', 'description': 'True wireless earbuds', 'price': 6290000, 'stock': 30, 'category_id': cat('Audio'), 'brand': 'Apple', 'warranty': 12, 'model_number': 'MTJV3ZA/A', 'specs': {'type': 'In-ear', 'battery': '6h+30h case', 'anc': True, 'chip': 'H2'}, 'image_url': 'https://store.storeimages.cdn-apple.com/4982/as-images.apple.com/is/MQD83.jpg'},
    {'name': 'JBL Charge 5', 'description': 'Portable waterproof speaker', 'price': 3590000, 'stock': 35, 'category_id': cat('Audio'), 'brand': 'JBL', 'warranty': 12, 'model_number': 'JBLCHARGE5', 'specs': {'battery': '20h', 'waterproof': 'IP67', 'power': '40W', 'connection': 'Bluetooth 5.1'}, 'image_url': 'https://www.jbl.com/dw/image/v2/AAUJ_PRD/on/demandware.static/-/Sites-masterCatalog_Harman/default/dwa3dc2b3e/JBL_CHARGE5_Hero_TealBlue_46912_x1.png'},
    {'name': 'Samsung Galaxy Tab S9', 'description': 'Premium Android tablet', 'price': 19990000, 'stock': 12, 'category_id': cat('Smartphones'), 'brand': 'Samsung', 'warranty': 12, 'model_number': 'SM-X710', 'specs': {'ram': '8GB', 'storage': '128GB', 'display': '11 inch AMOLED', 'stylus': 'S-Pen included'}, 'image_url': 'https://images.samsung.com/vn/smartphones/galaxy-tab-s9/buy/tab_s9_color_beige.jpg'},
]

for e in ELECTRONICS:
    post(f"{BASE['product']}/api/products/", e, f"Electronics: {e['name']}")


# ─── 4. PRODUCT-SERVICE: Fashion (10) ───────────────────────────────────────
print("\n[4] Seeding Fashion (10)...")

FASHION = [
    {'name': 'Classic White Oxford Shirt', 'description': "Men's formal shirt", 'price': 450000, 'stock': 100, 'category_id': cat("Men's Clothing"), 'size': 'M', 'color': 'White', 'material': '100% Cotton', 'gender': 'M', 'image_url': 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400'},
    {'name': 'Slim Fit Chino Pants', 'description': "Men's casual pants", 'price': 520000, 'stock': 80, 'category_id': cat("Men's Clothing"), 'size': 'L', 'color': 'Khaki', 'material': '98% Cotton 2% Elastane', 'gender': 'M', 'image_url': 'https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=400'},
    {'name': 'Polo T-Shirt', 'description': "Men's polo shirt", 'price': 380000, 'stock': 120, 'category_id': cat("Men's Clothing"), 'size': 'M', 'color': 'Navy Blue', 'material': 'Pique Cotton', 'gender': 'M', 'image_url': 'https://images.unsplash.com/photo-1589310243389-96a5483213a8?w=400'},
    {'name': 'Denim Jacket', 'description': "Men's denim jacket", 'price': 680000, 'stock': 60, 'category_id': cat("Men's Clothing"), 'size': 'L', 'color': 'Indigo', 'material': '100% Denim', 'gender': 'M', 'image_url': 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=400'},
    {'name': 'Floral Summer Dress', 'description': "Women's summer dress", 'price': 490000, 'stock': 90, 'category_id': cat("Women's Clothing"), 'size': 'S', 'color': 'Floral Pink', 'material': 'Chiffon', 'gender': 'F', 'image_url': 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=400'},
    {'name': 'High-Waist Skinny Jeans', 'description': "Women's skinny jeans", 'price': 580000, 'stock': 75, 'category_id': cat("Women's Clothing"), 'size': 'M', 'color': 'Dark Blue', 'material': 'Denim Stretch', 'gender': 'F', 'image_url': 'https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=400'},
    {'name': 'Knit Cardigan', 'description': "Women's cozy cardigan", 'price': 620000, 'stock': 55, 'category_id': cat("Women's Clothing"), 'size': 'M', 'color': 'Cream', 'material': 'Wool Blend', 'gender': 'F', 'image_url': 'https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=400'},
    {'name': 'Wrap Midi Dress', 'description': "Women's wrap dress", 'price': 550000, 'stock': 65, 'category_id': cat("Women's Clothing"), 'size': 'S', 'color': 'Burgundy', 'material': 'Viscose', 'gender': 'F', 'image_url': 'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=400'},
    {'name': 'Leather Belt', 'description': 'Genuine leather belt', 'price': 280000, 'stock': 200, 'category_id': cat('Accessories'), 'size': 'FREE', 'color': 'Brown', 'material': 'Genuine Leather', 'gender': 'U', 'image_url': 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400'},
    {'name': 'Canvas Tote Bag', 'description': 'Everyday canvas bag', 'price': 320000, 'stock': 150, 'category_id': cat('Accessories'), 'size': 'FREE', 'color': 'Natural', 'material': 'Canvas', 'gender': 'U', 'image_url': 'https://images.unsplash.com/photo-1544816155-12df9643f363?w=400'},
]

for f in FASHION:
    post(f"{BASE['product']}/api/products/", f, f"Fashion: {f['name']}")


# ─── 5. SHIP-SERVICE: Shipping Methods (PostgreSQL) ──────────────────────────
print("\n[5] Seeding Shipping Methods (ship-service / PostgreSQL)...")

SHIPPING_METHODS = [
    {'name': 'STANDARD', 'description': 'Giao hàng tiêu chuẩn 3-5 ngày', 'base_cost': 30000, 'estimated_days': 4, 'is_active': True},
    {'name': 'EXPRESS',  'description': 'Giao hàng nhanh 1-2 ngày',       'base_cost': 60000, 'estimated_days': 2, 'is_active': True},
    {'name': 'OVERNIGHT','description': 'Giao hàng hỏa tốc trong ngày',   'base_cost': 100000,'estimated_days': 1, 'is_active': True},
]

for m in SHIPPING_METHODS:
    post(f"{BASE['ship']}/api/shipping-methods/", m, f"ShippingMethod: {m['name']}")


# ─── 6. CUSTOMER-SERVICE: 1 Customer (MySQL) ─────────────────────────────────
print("\n[6] Seeding Customer (customer-service / MySQL)...")

post(f"{BASE['customer']}/api/customers/", {
    'name': 'Nguyen Van A',
    'email': 'nguyenvana@example.com',
    'password': 'password123',
    'phone': '0901234567',
    'address': '123 Nguyen Hue, District 1, Ho Chi Minh City'
}, "Customer: Nguyen Van A")


# ─── 7. STAFF-SERVICE: 1 Staff (MySQL) ───────────────────────────────────────
print("\n[7] Seeding Staff (staff-service / MySQL)...")

post(f"{BASE['staff']}/api/staff/", {
    'name': 'Tran Thi B',
    'email': 'tranthib@bookstore.com',
    'password': 'staffpass123',
    'role': 'SENIOR_STAFF'
}, "Staff: Tran Thi B")


print("\n" + "=" * 60)
print("Seed data complete!")
print("  MySQL  dbs: bookstore_customer, bookstore_staff, bookstore_book")
print("  PG dbs: bookstore_cart, bookstore_order, bookstore_pay,")
print("          bookstore_ship, bookstore_comment_rate")
print("=" * 60)
