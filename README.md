# AcmeCo Customer Service Agent

An AI-powered customer service agent built with **AWS Bedrock AgentCore**, **Strands Agents SDK**, and **Claude** (Anthropic). The agent ("Aria") handles order tracking, product inquiries, returns, store policies, promotions, and weather-based shipping delay alerts — all backed by a SQLite database and live APIs.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                             │
│                                                                 │
│   Browser / curl / App ──► API Gateway (REST, POST /chat)       │
│                                     │                           │
│                             ┌───────▼────────┐                  │
│                             │  AWS Lambda     │                  │
│                             │  (lambda_handler│                  │
│                             │   .py)          │                  │
│                             └───────┬────────┘                  │
│                                     │ invoke_agent_runtime()    │
└─────────────────────────────────────┼───────────────────────────┘
                                      │
┌─────────────────────────────────────┼───────────────────────────┐
│                  BEDROCK AGENTCORE RUNTIME                       │
│                                     │                           │
│                          ┌──────────▼──────────┐                │
│                          │     agent.py         │                │
│                          │  (Uvicorn on :8080)  │                │
│                          │                      │                │
│                          │  @app.entrypoint     │                │
│                          │  def invoke(payload)  │               │
│                          └──────────┬──────────┘                │
│                                     │                           │
│                     ┌───────────────┼───────────────┐           │
│                     ▼               ▼               ▼           │
│              ┌────────────┐  ┌────────────┐  ┌────────────┐     │
│              │ Claude LLM │  │  SQLite DB │  │ Weather API│     │
│              │ (Bedrock)  │  │ (acmeco.db)│  │(OpenWeather│     │
│              └────────────┘  └────────────┘  │   Map)     │     │
│                                              └────────────┘     │
└─────────────────────────────────────────────────────────────────┘
```

### Request Flow

1. **Client** sends a prompt (e.g., "What's the status of ORD-1001?")
2. **API Gateway** receives the HTTP POST and forwards it to **Lambda**
3. **Lambda** (`lambda_handler.py`) calls `invoke_agent_runtime()` via the Bedrock AgentCore SDK
4. **AgentCore Runtime** routes the request to the containerized `agent.py` at `/invocations`
5. **Agent** (Strands + Claude) interprets the prompt, selects and calls the appropriate **tools**
6. **Tools** query the SQLite database or external APIs and return structured data
7. **Claude** formats a natural-language response and returns it back through the chain

---

## Project Structure

```
agentcore_agent/
├── agent.py                  # Main agent — AgentCore entrypoint + CLI mode
├── lambda_handler.py         # AWS Lambda to invoke the deployed agent
├── requirements.txt          # Python dependencies
├── .env                      # Local environment variables (not committed)
├── db/
│   ├── __init__.py
│   ├── init_db.py            # Schema creation + seed data
│   └── connection.py         # SQLite connection helper
├── tools/
│   ├── __init__.py
│   ├── internal/
│   │   └── order_tools.py    # 8 tools: orders, products, returns, policies, promotions
│   └── external/
│       └── weather_tool.py   # Weather lookup via OpenWeatherMap API
└── venv/                     # Python virtual environment (local only)
```

---

## Agent Capabilities (Tools)

### Internal Tools (SQLite Database)

| Tool | Description |
|------|-------------|
| `get_order_status` | Look up order by ID — returns status, total, ETA, customer info |
| `cancel_order` | Cancel an order (only if status is "Processing") |
| `get_product_info` | Get product details by slug |
| `list_all_products` | List entire product catalog with prices and stock |
| `initiate_return` | Start a return/RMA for a delivered order |
| `check_return_status` | Check status of an existing return by RMA ID |
| `get_store_policy` | Retrieve store policies (returns, shipping, warranty, privacy) |
| `get_current_promotions` | List all active promo codes and discounts |

### External Tools (Live APIs)

| Tool | Description |
|------|-------------|
| `get_weather_for_city` | Current weather via OpenWeatherMap — used for shipping delay context |

---

## Prerequisites

- **Python** 3.10+
- **AWS CLI** v2 configured with credentials
- **AWS Account** with access to:
  - Amazon Bedrock (Claude model enabled)
  - Bedrock AgentCore
  - Lambda, API Gateway, IAM
- **AgentCore CLI** installed (`pip install bedrock-agentcore`)
- (Optional) **OpenWeatherMap API key** for the weather tool

---

## Setup & Installation

### 1. Clone and Create Virtual Environment

```bash
# Navigate to the project
cd agentcore_agent

# Create virtual environment
python -m venv venv

# Activate it
# Linux/macOS:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Create a `.env` file in the project root:

```env
AWS_REGION=us-east-2
BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0
AGENTCORE_WORKLOAD_NAME=acmeco_customer_service
AGENTCORE_DEFAULT_USER_ID=developer@example.com
OPENWEATHER_API_KEY=your_openweathermap_key_here

# Optional — memory features
AGENTCORE_MEMORY_ENABLED=0
AGENTCORE_MEMORY_ID=
```

### 3. Initialize the Database

The database is created automatically on first run, but you can also initialize it manually:

```bash
python -m db.init_db
```

This creates `acmeco.db` with sample customers, products, orders, policies, and promotions.

---

## Running Locally

### Interactive CLI Mode

Chat with the agent directly in your terminal:

```bash
python agent.py --cli
```

```
=================================================================
  AcmeCo Customer Service Agent
  Bedrock Claude + SQLite + External Tools
  Type 'quit' to exit
=================================================================

You: What products do you have?

Aria: Here's what we have in stock at AcmeCo:
  1. Wireless Headphones Pro — $89.99 (42 in stock)
  2. Mechanical Keyboard TKL — $149.00 (15 in stock)
  ...
```

### HTTP Server Mode

Start the agent as an HTTP server (same as how AgentCore runs it):

```bash
python agent.py
```

Output:
```
Starting AcmeCo Agent server on 0.0.0.0:8080 ...
INFO:     Uvicorn running on http://0.0.0.0:8080
```

Then in another terminal:

```bash
# Health check
curl http://localhost:8080/ping

# Send a prompt
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is your return policy?"}'
```

---

## Deploying to AWS Bedrock AgentCore

### Step 1 — Deploy the Agent

```bash
agentcore deploy
```

This packages your code, builds an ARM64 container, pushes it to ECR, and creates an AgentCore Runtime. Note the **Agent Runtime ARN** from the output.

### Step 2 — Test with AgentCore CLI

```bash
agentcore invoke --prompt "What products do you have?"
```

### Key Deployment Notes

- AgentCore runs your code at `/var/task/` (read-only filesystem)
- The SQLite database is automatically created at `/tmp/acmeco.db` in the deployed environment
- The server binds to `0.0.0.0:8080` as required by AgentCore
- Agent initialization is lazy — the LLM model and database are only loaded on first invocation to keep startup fast

---

## Setting Up the Lambda Function

The Lambda function acts as a bridge between API Gateway and the deployed AgentCore agent.

### Step 1 — Create the Lambda

1. Go to **AWS Lambda Console** > **Create function**
2. Function name: `acmeco_agent_invocation`
3. Runtime: **Python 3.12**
4. Architecture: **x86_64**
5. Upload `lambda_handler.py` as the code (no extra dependencies needed — it only uses boto3)
6. Set handler to: `lambda_handler.lambda_handler`

### Step 2 — Configure

1. **Environment variables:**

   | Key | Value |
   |-----|-------|
   | `AGENT_RUNTIME_ARN` | `arn:aws:bedrock-agentcore:us-east-2:<account>:runtime/<agent-id>/runtime-endpoint/DEFAULT` |

2. **General configuration:**
   - Timeout: **60 seconds** (agent responses can take 5–15s)
   - Memory: 128 MB (sufficient)

### Step 3 — IAM Permissions

Add this inline policy to the Lambda execution role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "bedrock-agentcore:InvokeAgentRuntime",
      "Resource": "arn:aws:bedrock-agentcore:us-east-2:<account>:runtime/<agent-id>/*"
    }
  ]
}
```

### Step 4 — Test

In the Lambda console, create a test event:

```json
{
  "prompt": "What products do you have?"
}
```

Expected response:

```json
{
  "result": "Here's what we have in stock at AcmeCo: ...",
  "session_id": "auto-generated-uuid"
}
```

---

## Setting Up API Gateway

API Gateway exposes the Lambda as a public REST endpoint.

### Step 1 — Create the API

1. Go to **API Gateway Console** > **Create API**
2. Choose **REST API** > **Build**
3. API name: `AcmeCo-Agent-API`
4. Endpoint type: **Regional**

### Step 2 — Create Resource and Method

1. Click **Create Resource**
   - Resource name: `chat`
   - Enable **CORS**
2. Select `/chat` > **Create Method**
   - Method: **POST**
   - Integration type: **Lambda Function**
   - Enable **Lambda Proxy Integration**
   - Select your Lambda: `acmeco_agent_invocation`

### Step 3 — Deploy

1. Click **Deploy API**
2. Stage: **New Stage** > name it `prod`
3. Copy the **Invoke URL**

### Step 4 — Test

```bash
curl -X POST https://<api-id>.execute-api.us-east-2.amazonaws.com/prod/chat \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is the status of order ORD-1001?"}'
```

Response:

```json
{
  "result": "Order ORD-1001 is currently Shipped, with an ETA of 2025-06-05...",
  "session_id": "abc123..."
}
```

### Session Management

Pass a `session_id` to maintain conversation context across multiple calls:

```bash
# First message
curl -X POST .../prod/chat \
  -d '{"prompt": "What products do you have?", "session_id": "user-session-abc-1234567890-xyz"}'

# Follow-up (same session_id)
curl -X POST .../prod/chat \
  -d '{"prompt": "Tell me more about the first one", "session_id": "user-session-abc-1234567890-xyz"}'
```

Note: `session_id` must be at least 33 characters. If omitted or too short, a valid one is auto-generated.

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `AWS_REGION` | `us-east-2` | AWS region for Bedrock and AgentCore |
| `BEDROCK_MODEL_ID` | `us.anthropic.claude-haiku-4-5-20251001-v1:0` | Claude model ID |
| `AGENTCORE_WORKLOAD_NAME` | `acmeco_customer_service` | AgentCore workload identity name |
| `AGENTCORE_DEFAULT_USER_ID` | `developer@example.com` | Default user for identity bootstrap |
| `OPENWEATHER_API_KEY` | _(empty)_ | OpenWeatherMap API key for weather tool |
| `AGENTCORE_MEMORY_ENABLED` | `0` | Set to `1` to enable memory features |
| `AGENTCORE_MEMORY_ID` | _(empty)_ | Memory store ID |
| `AGENT_RUNTIME_ARN` | _(required for Lambda)_ | AgentCore Runtime ARN |

---

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| `Runtime initialization time exceeded (30s)` | Server not reachable or slow startup | Ensure `host="0.0.0.0"` in `app.run()` and remove blocking calls before server start |
| `attempt to write a readonly database` | AgentCore filesystem is read-only at `/var/task/` | DB path auto-switches to `/tmp/acmeco.db` in deployed environment |
| `runtimeSessionId min length: 33` | Session ID too short | Auto-padded by `_ensure_session_id()` in Lambda |
| `AccessDeniedException: InvokeAgentRuntime` | Lambda role missing permissions | Add `bedrock-agentcore:InvokeAgentRuntime` policy to the Lambda execution role |
| Server hangs on Windows | Incompatible asyncio event loop | `WindowsSelectorEventLoopPolicy` is auto-applied on Windows |
| `Missing authentication token` in browser | Browser sends GET, only POST is configured | Use `curl` or Postman — this is expected for POST-only endpoints |
| Lambda times out (3s) | Default Lambda timeout too low | Set Lambda timeout to 60 seconds |
