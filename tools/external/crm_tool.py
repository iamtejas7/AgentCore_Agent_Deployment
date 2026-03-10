"""
tools/external/crm_tool.py — CRM ticket management (SQLite-backed)
In production, swap the SQLite calls for calls to Zendesk / Salesforce / Freshdesk API.
"""

import json
import random
import string
import datetime
from strands import tool
from db.connection import get_db


def _j(data) -> str:
    return json.dumps(data, indent=2, default=str)


@tool
def create_support_ticket(
    customer_email: str,
    subject: str,
    description: str,
    order_id: str = "",
    priority: str = "medium",
) -> str:
    """
    Create a support ticket in the CRM system for issues that cannot be
    resolved immediately. Use when escalating complex problems, billing
    disputes, or cases that require human agent follow-up.

    Args:
        customer_email: Customer's email address
        subject:        Short summary of the issue
        description:    Full description of the problem
        order_id:       Related order ID (optional)
        priority:       Ticket priority — low | medium | high | critical

    Returns:
        JSON with ticket ID, priority, and expected response time
    """
    valid_priorities = ("low", "medium", "high", "critical")
    if priority not in valid_priorities:
        priority = "medium"

    ticket_id = "TKT-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    response_times = {"low": "48 hours", "medium": "24 hours", "high": "4 hours", "critical": "1 hour"}

    with get_db() as cur:
        cur.execute("""
            INSERT INTO support_tickets
              (ticket_id, order_id, customer_email, subject, description, priority, status)
            VALUES (?, ?, ?, ?, ?, ?, 'open')
        """, (ticket_id, order_id.upper() if order_id else None,
              customer_email, subject, description, priority))

    return _j({
        "success":             True,
        "ticket_id":           ticket_id,
        "customer_email":      customer_email,
        "subject":             subject,
        "priority":            priority,
        "status":              "open",
        "expected_response":   response_times[priority],
        "message":             (
            f"Ticket {ticket_id} created. A specialist will contact {customer_email} "
            f"within {response_times[priority]}."
        ),
    })


@tool
def get_ticket_status(ticket_id: str) -> str:
    """
    Look up the status of an existing support ticket.

    Args:
        ticket_id: Ticket ID like TKT-ABC123

    Returns:
        JSON with ticket status, priority, and creation time
    """
    with get_db() as cur:
        cur.execute("""
            SELECT ticket_id, order_id, customer_email, subject,
                   priority, status, created_at
            FROM support_tickets WHERE ticket_id = ?
        """, (ticket_id.upper(),))
        row = cur.fetchone()

    if not row:
        return _j({"error": f"Ticket '{ticket_id}' not found."})

    return _j(dict(row))


@tool
def list_customer_tickets(customer_email: str) -> str:
    """
    List all support tickets for a given customer email.

    Args:
        customer_email: Customer's email address

    Returns:
        JSON list of all tickets for this customer
    """
    with get_db() as cur:
        cur.execute("""
            SELECT ticket_id, subject, priority, status, created_at
            FROM support_tickets
            WHERE customer_email = ?
            ORDER BY created_at DESC
        """, (customer_email.lower(),))
        rows = cur.fetchall()

    return _j({
        "customer_email": customer_email,
        "tickets":        [dict(r) for r in rows],
        "total":          len(rows),
    })
