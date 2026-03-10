"""
lambda_handler.py — AWS Lambda function to invoke the AcmeCo AgentCore agent.

Works with:
  - Direct Lambda invocation (console / SDK / other services)
  - API Gateway (REST API proxy integration)

Environment variables (set in Lambda configuration):
  AGENT_RUNTIME_ARN  — Your AgentCore Runtime ARN
  AWS_REGION         — AWS region (auto-set by Lambda)
"""

import os
import json
import uuid
import boto3
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

AGENT_RUNTIME_ARN = os.environ["AGENT_RUNTIME_ARN"]
REGION = os.environ.get("AWS_REGION", "us-east-2")

agentcore_client = boto3.client("bedrock-agentcore", region_name=REGION)


def _ensure_session_id(raw_id):
    """Ensure session_id meets the 33-char minimum required by AgentCore."""
    sid = raw_id or str(uuid.uuid4())
    if len(sid) < 33:
        sid = sid + "-" + uuid.uuid4().hex[: 33 - len(sid) - 1]
    return sid


def _parse_prompt(event):
    """Extract prompt and session_id from direct invocation or API Gateway event."""
    # API Gateway proxy integration
    if "httpMethod" in event or "requestContext" in event:
        body = event.get("body", "{}")
        if isinstance(body, str):
            body = json.loads(body)
        prompt = body.get("prompt", "")
        session_id = _ensure_session_id(body.get("session_id"))
        return prompt, session_id

    # Direct invocation
    prompt = event.get("prompt", "")
    session_id = _ensure_session_id(event.get("session_id"))
    return prompt, session_id


def _build_api_gw_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    logger.info("Event: %s", json.dumps(event, default=str))

    prompt, session_id = _parse_prompt(event)
    is_api_gw = "httpMethod" in event or "requestContext" in event

    if not prompt:
        err = {"error": "No prompt provided. Send {'prompt': '...'} in the payload."}
        return _build_api_gw_response(400, err) if is_api_gw else err

    payload = json.dumps({"prompt": prompt}).encode()

    try:
        response = agentcore_client.invoke_agent_runtime(
            agentRuntimeArn=AGENT_RUNTIME_ARN,
            runtimeSessionId=session_id,
            payload=payload,
        )

        content_type = response.get("contentType", "")
        result_text = ""

        if "text/event-stream" in content_type:
            chunks = []
            for line in response["response"].iter_lines(chunk_size=10):
                if line:
                    decoded = line.decode("utf-8")
                    if decoded.startswith("data: "):
                        decoded = decoded[6:]
                    chunks.append(decoded)
            result_text = "\n".join(chunks)

        elif content_type == "application/json":
            raw = []
            for chunk in response.get("response", []):
                raw.append(chunk.decode("utf-8"))
            parsed = json.loads("".join(raw))
            result_text = parsed.get("result", json.dumps(parsed))

        else:
            raw = []
            for chunk in response.get("response", []):
                raw.append(chunk.decode("utf-8"))
            result_text = "".join(raw)

        body = {
            "result": result_text,
            "session_id": session_id,
        }
        logger.info("Response session_id=%s, length=%d", session_id, len(result_text))
        return _build_api_gw_response(200, body) if is_api_gw else body

    except Exception as e:
        logger.exception("InvokeAgentRuntime failed")
        err = {"error": str(e), "session_id": session_id}
        return _build_api_gw_response(500, err) if is_api_gw else err