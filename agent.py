"""
agent.py — AcmeCo Customer Service Agent (AgentCore Deployment)

Structured per the AgentCore agent template:
  0) Imports & Global Setup
  1) Configuration (env-driven)
  2) Identity & Access Bootstrap
  3) Token-protected helpers
  4) Tools
  5) Agent Definition
  6) Runtime App & Output Normalization
  7) Public Entrypoint (invoke)
  8) Local Dev Entrypoint
"""

# -------------------------------------------------
# 0) Imports & Global Setup
# -------------------------------------------------

import os
import logging
from typing import Any, Dict, List
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

from strands import Agent
from strands.models.bedrock import BedrockModel

from bedrock_agentcore import BedrockAgentCoreApp
from bedrock_agentcore.runtime import BedrockAgentCoreContext
from bedrock_agentcore.services.identity import IdentityClient

from db.init_db import init_db
from tools.internal.order_tools import (
    get_order_status,
    cancel_order,
    get_product_info,
    list_all_products,
    initiate_return,
    check_return_status,
    get_store_policy,
    get_current_promotions,
)
from tools.external.weather_tool import get_weather_for_city

logger = logging.getLogger(__name__)

# -------------------------------------------------
# 1) Configuration (env-driven)
# -------------------------------------------------

REGION = os.getenv("AWS_REGION", "us-east-2")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
WORKLOAD_NAME = os.getenv("AGENTCORE_WORKLOAD_NAME", "acmeco_customer_service")
DEFAULT_USER_ID = os.getenv("AGENTCORE_DEFAULT_USER_ID", "developer@example.com")

MEMORY_ENABLED = os.getenv("AGENTCORE_MEMORY_ENABLED", "0") == "1"
MEMORY_ID = os.getenv("AGENTCORE_MEMORY_ID", "")
MEMORY_ACTOR_ID = os.getenv("AGENTCORE_MEMORY_ACTOR_ID", DEFAULT_USER_ID)
MEMORY_SESSION_ID = os.getenv("AGENTCORE_MEMORY_SESSION_ID", "default-session")

# -------------------------------------------------
# 2) Identity & Access Bootstrap (deferred)
# -------------------------------------------------

_identity_bootstrapped = False


def _bootstrap_identity():
    global _identity_bootstrapped
    if _identity_bootstrapped:
        return
    _identity_bootstrapped = True
    try:
        identity_client = IdentityClient(REGION)
        workload_access_token = identity_client.get_workload_access_token(
            workload_name=WORKLOAD_NAME,
            user_id=DEFAULT_USER_ID,
        ).get("workloadAccessToken")

        if workload_access_token:
            BedrockAgentCoreContext.set_workload_access_token(workload_access_token)
            logger.info("AgentCore identity bootstrapped successfully.")
        else:
            logger.warning("No workload access token returned; running without AgentCore identity.")
    except Exception as e:
        logger.warning("AgentCore identity bootstrap skipped (not in AgentCore runtime): %s", e)


# -------------------------------------------------
# 3) Memory helpers (deferred)
# -------------------------------------------------

memory_client = None


def _get_memory_client():
    global memory_client
    if not MEMORY_ENABLED:
        return None
    if memory_client is not None:
        return memory_client
    try:
        from bedrock_agentcore.memory import MemoryClient
        memory_client = MemoryClient()
    except Exception:
        logger.warning("Memory client not available; memory features disabled.")
    return memory_client


# -------------------------------------------------
# 4) Tools
# -------------------------------------------------

INTERNAL_TOOLS = [
    get_order_status,
    cancel_order,
    get_product_info,
    list_all_products,
    initiate_return,
    check_return_status,
    get_store_policy,
    get_current_promotions,
]

EXTERNAL_TOOLS = [
    get_weather_for_city,
]

# -------------------------------------------------
# 5) Agent Definition (lazy initialization)
# -------------------------------------------------

SYSTEM_PROMPT = """You are Aria, a senior customer service agent for AcmeCo — a premium e-commerce company.

## Personality
- Warm, empathetic, and professional
- Address customers by name when known
- Be concise — no walls of text, no jargon
- Proactive: anticipate follow-up needs

## Capabilities
You have access to two categories of tools:

### Internal Tools (live database)
- Order lookup, cancellation, tracking
- Product catalog and availability
- Return/RMA initiation and status
- Store policies and active promotions

### External Tools (live APIs)
- **Weather** — check conditions at a customer's city for shipping delay context

## Decision Rules
1. ALWAYS use tools — never guess order status, prices, or availability
2. After cancellations or return approvals → confirm the action to the customer
3. If a customer mentions weather/delivery delays → check get_weather_for_city
4. End every resolved conversation: "Is there anything else I can help you with?"

## Output Contract
- Provide the answer first
- Then propose next-best-actions if helpful
- Never leak secrets or internal identifiers
"""

_agent = None
_db_initialized = False


def _get_agent() -> Agent:
    global _agent, _db_initialized
    if _agent is not None:
        return _agent
    if not _db_initialized:
        init_db()
        _db_initialized = True
        try:
            from db.connection import get_db, DB_PATH
            logger.info("Verifying DB at %s ...", DB_PATH)
            with get_db() as cur:
                cur.execute("SELECT COUNT(*) as cnt FROM products")
                row = cur.fetchone()
                logger.info("DB verification: products count = %s", row)
        except Exception as e:
            logger.error("DB verification failed: %s", e, exc_info=True)
    _bootstrap_identity()
    model = BedrockModel(
        model_id=BEDROCK_MODEL_ID,
        region_name=REGION,
        temperature=0,
        max_tokens=1024,
    )
    _agent = Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT.strip(),
        tools=INTERNAL_TOOLS + EXTERNAL_TOOLS,
    )
    return _agent

# -------------------------------------------------
# 6) Runtime App & Output Normalization
# -------------------------------------------------

app = BedrockAgentCoreApp()


def _collect_text_blocks(obj: Any) -> List[str]:
    out: List[str] = []
    if obj is None:
        return out
    if isinstance(obj, str):
        t = obj.strip()
        if t:
            out.append(t)
        return out
    if isinstance(obj, dict):
        content = obj.get("content")
        if isinstance(content, list):
            for c in content:
                if isinstance(c, dict) and c.get("type") == "text":
                    out.append(str(c.get("text", "")).strip())
        if obj.get("result"):
            out.append(str(obj["result"]).strip())
        return out
    if isinstance(obj, list):
        for item in obj:
            out.extend(_collect_text_blocks(item))
        return out
    try:
        out.append(str(obj))
    except Exception:
        pass
    return out


def _to_text(result: Any) -> str:
    blocks = _collect_text_blocks(result)
    return "\n\n".join([b for b in blocks if b]) or ""


# -------------------------------------------------
# 7) Public Entrypoint for AgentCore
# -------------------------------------------------

@app.entrypoint
def invoke(payload: Dict[str, Any]) -> Dict[str, str]:
    """
    AgentCore calls this with:
      { "prompt": "...", "session_id": "..." }
    and expects:
      { "result": "..." }
    """
    prompt = payload.get("prompt") or payload.get("inputText") or payload.get("message")

    if not prompt and payload.get("messages"):
        for msg in payload.get("messages", []):
            if isinstance(msg, dict) and str(msg.get("role", "")).upper() == "USER":
                prompt = msg.get("text") or msg.get("content")
            elif isinstance(msg, (list, tuple)) and len(msg) >= 2:
                text, role = msg[0], msg[1]
                if str(role).upper() == "USER":
                    prompt = text

    if not prompt:
        return {"result": "Error: No prompt provided. Send {'prompt': '...'} in the payload."}

    agent = _get_agent()
    result = agent(prompt)
    output_text = _to_text(result)

    mc = _get_memory_client()
    if MEMORY_ENABLED and mc and MEMORY_ID:
        try:
            mc.create_event(
                memory_id=MEMORY_ID,
                actor_id=MEMORY_ACTOR_ID,
                session_id=MEMORY_SESSION_ID,
                event_timestamp=datetime.now(timezone.utc),
                conversational={
                    "content": [
                        {"role": "USER", "text": str(prompt)},
                        {"role": "ASSISTANT", "text": str(output_text)},
                    ]
                },
            )
        except Exception as e:
            logger.warning("Memory create_event failed: %s", e)

    return {"result": output_text}


# -------------------------------------------------
# 8) Local Dev Entrypoint
# -------------------------------------------------

def main():
    init_db()

    print()
    print("=" * 65)
    print("  AcmeCo Customer Service Agent")
    print("  Bedrock Claude + SQLite + External Tools")
    print("  Type 'quit' to exit")
    print("=" * 65)
    print()

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("\nAria: Thank you for contacting AcmeCo. Have a great day!")
            break

        print("\nAria: ", end="", flush=True)
        response = invoke({"prompt": user_input})
        print(response.get("result", ""))
        print()


if __name__ == "__main__":
    import sys
    import platform

    if platform.system() == "Windows":
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    if "--cli" in sys.argv:
        main()
    else:
        print("Starting AcmeCo Agent server on 0.0.0.0:8080 ...")
        print("Use --cli flag for interactive mode: python agent.py --cli")
        app.run(host="0.0.0.0", port=8080, log_level="info")