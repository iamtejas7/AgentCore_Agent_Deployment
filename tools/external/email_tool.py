"""
tools/external/email_tool.py — Send transactional emails via AWS SES
"""

import os
import json
import boto3
from botocore.exceptions import ClientError
from strands import tool


def _j(data) -> str:
    return json.dumps(data, indent=2)


@tool
def send_customer_email(
    to_email: str,
    subject: str,
    body: str,
) -> str:
    """
    Send a transactional email to a customer using AWS SES.
    Use this to confirm cancellations, send RMA labels, share order updates,
    or follow up on resolved support tickets.

    Args:
        to_email: Customer's email address
        subject:  Email subject line
        body:     Plain-text email body

    Returns:
        JSON with send status and SES message ID
    """
    sender = os.environ.get("SES_SENDER_EMAIL", "")
    region = os.environ.get("AWS_REGION", "us-east-1")

    if not sender:
        return _j({"error": "SES_SENDER_EMAIL not configured in environment."})

    try:
        client = boto3.client("ses", region_name=region)
        response = client.send_email(
            Source=sender,
            Destination={"ToAddresses": [to_email]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": body, "Charset": "UTF-8"},
                    "Html": {
                        "Data": f"""
                        <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto">
                          <div style="background:#f5f5f5;padding:20px;border-radius:8px">
                            <h2 style="color:#2c3e50">AcmeCo Support</h2>
                            <div style="background:white;padding:20px;border-radius:6px">
                              {'<br>'.join(body.split(chr(10)))}
                            </div>
                            <p style="color:#888;font-size:12px;margin-top:16px">
                              AcmeCo Customer Service · support@acmeco.com
                            </p>
                          </div>
                        </body></html>
                        """,
                        "Charset": "UTF-8",
                    },
                },
            },
        )
        return _j({
            "success":    True,
            "message_id": response["MessageId"],
            "to":         to_email,
            "subject":    subject,
            "note":       "Email sent successfully via AWS SES.",
        })
    except ClientError as e:
        code = e.response["Error"]["Code"]
        msg  = e.response["Error"]["Message"]
        return _j({"error": f"SES error [{code}]: {msg}"})
    except Exception as exc:
        return _j({"error": f"Failed to send email: {str(exc)}"})
