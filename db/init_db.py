"""
db/init_db.py — Create tables + seed sample data (runs once automatically)
SQLite syntax — no external DB server needed.
"""

import sqlite3
import os

def _get_db_path():
    if os.path.isdir("/var/task"):
        return "/tmp/acmeco.db"
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "acmeco.db")

DB_PATH = _get_db_path()

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT UNIQUE NOT NULL,
    phone      TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    price       REAL NOT NULL,
    stock       INTEGER DEFAULT 0,
    rating      REAL DEFAULT 0.0,
    description TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL,
    product_id  INTEGER NOT NULL,
    status      TEXT CHECK(status IN ('Processing','Shipped','Delivered','Cancelled')) DEFAULT 'Processing',
    total       REAL NOT NULL,
    eta         TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (customer_id) REFERENCES customers(id),
    FOREIGN KEY (product_id)  REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS returns (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    rma_id     TEXT UNIQUE NOT NULL,
    order_id   TEXT NOT NULL,
    reason     TEXT NOT NULL,
    status     TEXT CHECK(status IN ('Pending','Approved','Received','Refunded','Rejected')) DEFAULT 'Approved',
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

CREATE TABLE IF NOT EXISTS policies (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_type TEXT UNIQUE NOT NULL,
    content     TEXT NOT NULL,
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS promotions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT UNIQUE NOT NULL,
    description TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    active      INTEGER DEFAULT 1
);
"""

SEED = """
INSERT OR IGNORE INTO customers (name, email, phone) VALUES
  ('Alice Johnson',  'alice@example.com',   '+1-555-0101'),
  ('Bob Smith',      'bob@example.com',     '+1-555-0102'),
  ('Charlie Brown',  'charlie@example.com', '+1-555-0103');

INSERT OR IGNORE INTO products (slug, name, price, stock, rating, description) VALUES
  ('wireless-headphones', 'Wireless Headphones Pro',  89.99,  42, 4.7, 'Premium noise-cancelling over-ear headphones with 30-hr battery life.'),
  ('mechanical-keyboard', 'Mechanical Keyboard TKL', 149.00,  15, 4.5, 'Tenkeyless mechanical keyboard with Cherry MX Brown switches and RGB backlight.'),
  ('usb-c-hub',           'USB-C 7-in-1 Hub',         39.99,  88, 4.6, '7-port USB-C hub: HDMI 4K, 3x USB-A, SD/MicroSD, 100W PD charging.'),
  ('gaming-mouse',        'Gaming Mouse Pro 12K',      59.99,   0, 4.8, 'High-precision 12,000 DPI optical gaming mouse, 6 programmable buttons.');

INSERT OR IGNORE INTO orders (order_id, customer_id, product_id, status, total, eta) VALUES
  ('ORD-1001', 1, 1, 'Shipped',    89.99,  '2025-06-05'),
  ('ORD-1002', 2, 2, 'Processing', 149.00, '2025-06-07'),
  ('ORD-1003', 1, 3, 'Delivered',  39.99,  '2025-06-01'),
  ('ORD-1004', 3, 4, 'Cancelled',  59.99,  NULL);

INSERT OR IGNORE INTO policies (policy_type, content) VALUES
  ('returns',  'AcmeCo Return Policy: Items can be returned within 30 days of delivery for a full refund. Items must be in original condition. Electronics must include all original accessories. Final sale items are non-returnable. Free return shipping on defective items.'),
  ('shipping', 'AcmeCo Shipping Policy: Standard shipping (5-7 days) is free on orders over $50. Express shipping (2 days) is $9.99. Overnight shipping is $24.99. Orders placed before 2 PM EST ship same day. International shipping available to 30+ countries.'),
  ('warranty', 'AcmeCo Warranty: All electronics include a 1-year manufacturer warranty. Extended 3-year protection plans available at checkout. Covers manufacturing defects; does not cover accidental damage.'),
  ('privacy',  'AcmeCo Privacy Policy: We never sell your personal data. Data is used only for order fulfillment and improving your shopping experience. You can request data deletion at privacy@acmeco.com.');

INSERT OR IGNORE INTO promotions (code, description, expires_at, active) VALUES
  ('SAVE10',    '10% off orders over $75',                 '2025-06-30', 1),
  ('FREESHIP',  'Free express shipping on any order',      '2025-06-15', 1),
  ('NEWCUST20', '20% off first order (new customers only)','2025-12-31', 1);
"""


def init_db():
    """Create tables and seed data if the DB doesn't exist yet."""
    already_exists = os.path.exists(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    if not already_exists:
        conn.executescript(SEED)
        print(f"✅ Database created and seeded: {DB_PATH}")
    else:
        print(f"✅ Database ready: {DB_PATH}")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()