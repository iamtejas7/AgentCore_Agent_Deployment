"""
tools/internal/order_tools.py — SQLite-backed tools for orders, products, returns, policies, promotions.
"""

import json
import uuid
from strands import tool
from db.connection import get_db


def _j(data) -> str:
    return json.dumps(data, indent=2)


@tool
def get_order_status(order_id: str) -> str:
    """
    Look up an order by its order ID and return its current status, total, ETA, and customer info.

    Args:
        order_id: The order identifier (e.g. 'ORD-1001')

    Returns:
        JSON with order details or an error message if not found
    """
    with get_db() as cur:
        cur.execute(
            """
            SELECT o.order_id, o.status, o.total, o.eta, o.created_at,
                   c.name AS customer_name, c.email AS customer_email,
                   p.name AS product_name
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            JOIN products p  ON o.product_id  = p.id
            WHERE o.order_id = ?
            """,
            (order_id,),
        )
        row = cur.fetchone()

    if not row:
        return _j({"error": f"Order '{order_id}' not found."})
    return _j(row)


@tool
def cancel_order(order_id: str) -> str:
    """
    Cancel an order if it is still in 'Processing' status.

    Args:
        order_id: The order identifier (e.g. 'ORD-1002')

    Returns:
        JSON confirmation or error message
    """
    with get_db() as cur:
        cur.execute("SELECT status FROM orders WHERE order_id = ?", (order_id,))
        row = cur.fetchone()

        if not row:
            return _j({"error": f"Order '{order_id}' not found."})
        if row["status"] != "Processing":
            return _j({"error": f"Cannot cancel — order is already '{row['status']}'."})

        cur.execute(
            "UPDATE orders SET status = 'Cancelled' WHERE order_id = ?",
            (order_id,),
        )

    return _j({"success": True, "order_id": order_id, "new_status": "Cancelled"})


@tool
def get_product_info(product_slug: str) -> str:
    """
    Get details for a product by its slug (URL-friendly name).

    Args:
        product_slug: Product slug (e.g. 'wireless-headphones', 'gaming-mouse')

    Returns:
        JSON with product name, price, stock, rating, and description
    """
    with get_db() as cur:
        cur.execute("SELECT * FROM products WHERE slug = ?", (product_slug,))
        row = cur.fetchone()

    if not row:
        return _j({"error": f"Product '{product_slug}' not found."})
    return _j(row)


@tool
def list_all_products() -> str:
    """
    List every product in the AcmeCo catalog with name, price, stock, and rating.

    Returns:
        JSON array of all products
    """
    with get_db() as cur:
        cur.execute("SELECT slug, name, price, stock, rating FROM products ORDER BY name")
        rows = cur.fetchall()

    return _j(rows)


@tool
def initiate_return(order_id: str, reason: str) -> str:
    """
    Initiate a return/RMA for a delivered order.

    Args:
        order_id: The order identifier (e.g. 'ORD-1003')
        reason:   Customer's reason for the return

    Returns:
        JSON with the new RMA ID and status, or an error
    """
    with get_db() as cur:
        cur.execute("SELECT status FROM orders WHERE order_id = ?", (order_id,))
        row = cur.fetchone()

        if not row:
            return _j({"error": f"Order '{order_id}' not found."})
        if row["status"] != "Delivered":
            return _j({"error": f"Returns only accepted for 'Delivered' orders (current: '{row['status']}')."})

        cur.execute("SELECT rma_id FROM returns WHERE order_id = ?", (order_id,))
        existing = cur.fetchone()
        if existing:
            return _j({"error": f"Return already exists for this order.", "rma_id": existing["rma_id"]})

        rma_id = f"RMA-{uuid.uuid4().hex[:6].upper()}"
        cur.execute(
            "INSERT INTO returns (rma_id, order_id, reason) VALUES (?, ?, ?)",
            (rma_id, order_id, reason),
        )

    return _j({"success": True, "rma_id": rma_id, "order_id": order_id, "status": "Approved"})


@tool
def check_return_status(rma_id: str) -> str:
    """
    Check the current status of a return by its RMA ID.

    Args:
        rma_id: The return identifier (e.g. 'RMA-ABC123')

    Returns:
        JSON with return details or an error
    """
    with get_db() as cur:
        cur.execute(
            "SELECT rma_id, order_id, reason, status, created_at FROM returns WHERE rma_id = ?",
            (rma_id,),
        )
        row = cur.fetchone()

    if not row:
        return _j({"error": f"Return '{rma_id}' not found."})
    return _j(row)


@tool
def get_store_policy(policy_type: str) -> str:
    """
    Retrieve a specific AcmeCo store policy.

    Args:
        policy_type: One of 'returns', 'shipping', 'warranty', 'privacy'

    Returns:
        JSON with the policy content or an error
    """
    with get_db() as cur:
        cur.execute("SELECT policy_type, content, updated_at FROM policies WHERE policy_type = ?", (policy_type,))
        row = cur.fetchone()

    if not row:
        available = ["returns", "shipping", "warranty", "privacy"]
        return _j({"error": f"Policy '{policy_type}' not found. Available: {available}"})
    return _j(row)


@tool
def get_current_promotions() -> str:
    """
    List all currently active promotions and discount codes.

    Returns:
        JSON array of active promotions with code, description, and expiry
    """
    with get_db() as cur:
        cur.execute(
            "SELECT code, description, expires_at FROM promotions WHERE active = 1 ORDER BY expires_at",
        )
        rows = cur.fetchall()

    if not rows:
        return _j({"message": "No active promotions at this time."})
    return _j(rows)