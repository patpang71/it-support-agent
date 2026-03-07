"""
IT Support Agent Lambda
-----------------------
Receives an incident message via API Gateway (POST /support), runs an agentic
loop powered by Amazon Bedrock (Claude), and returns a resolution summary.

Tool execution flow:
  1. get_server_health - checks CPU / memory metrics
  2. fetch_recent_logs - retrieves recent log lines
  3. restart_service    - restarts the service when resource usage is critical
  4. escalate_to_engineer - opens a ticket when automated fixes are not possible

The Bedrock Converse API is used instead of the OpenAI SDK so that no external
API keys are required; permissions are granted via the Lambda IAM role.
"""

import json
import os

import boto3

# ---------------------------------------------------------------------------
# Bedrock client
# ---------------------------------------------------------------------------
REGION = os.environ.get("AWS_REGION", "us-west-2")
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")

bedrock_client = boto3.client("bedrock-runtime", region_name=REGION)

# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def get_server_health(server_id: str) -> str:
    """Returns CPU and Memory usage for a given server."""
    print(f"-> TOOL: Checking health for {server_id}...")

    metrics = {
        # Scenario 1: High CPU (Needs Restart)
        "payment-server-01": {"cpu": "98%", "memory": "40%", "status": "Warning"},
        # Scenario 2: Healthy (No Action Needed)
        "db-node-02": {"cpu": "12%", "memory": "60%", "status": "Healthy"},
        # Scenario 3: High Memory Leak (Needs Restart or Escalation)
        "auth-service-03": {"cpu": "45%", "memory": "95%", "status": "Critical"},
        # Scenario 4: Network/Dependency Failure (Needs Escalation)
        "search-index-09": {"cpu": "10%", "memory": "15%", "status": "Error"},
        # Scenario 5: Completely Normal
        "frontend-node-04": {"cpu": "25%", "memory": "30%", "status": "Healthy"},
    }

    result = metrics.get(server_id, {"error": "Server not found. Check the ID."})
    return json.dumps(result)


def fetch_recent_logs(server_id: str, lines: int = 5) -> str:
    """Returns the last N lines of logs for the given server."""
    print(f"-> TOOL: Fetching last {lines} log lines for {server_id}...")

    log_database = {
        "payment-server-01": [
            "[INFO] Request received /pay/v1",
            "[WARN] CPU threshold exceeded 90%",
            "[WARN] Thread pool exhaustion",
            "[CRITICAL] Process hung, not accepting new connections",
            "[ERROR] Timeout waiting for thread",
        ],
        "db-node-02": [
            "[INFO] Backup started",
            "[INFO] Backup completed successfully",
            "[INFO] User query executed in 12ms",
            "[INFO] Health check: OK",
            "[INFO] Replication sync active",
        ],
        "auth-service-03": [
            "[INFO] Token validated user_882",
            "[WARN] Garbage collection taking too long (>5s)",
            "[ERROR] java.lang.OutOfMemoryError: Java heap space",
            "[CRITICAL] Application crashing due to memory leak",
            "[INFO] Restarting context...",
        ],
        "search-index-09": [
            "[INFO] Indexing started",
            "[ERROR] Connection refused: elastic-cluster-main:9200",
            "[ERROR] Failed to write document ID 4432",
            "[CRITICAL] Dependency Unreachable: Search Engine is down",
            "[ERROR] Retrying in 30s...",
        ],
        "frontend-node-04": [
            "[INFO] GET /home 200 OK",
            "[INFO] GET /assets/logo.png 200 OK",
            "[INFO] GET /login 200 OK",
            "[INFO] GET /api/v1/status 200 OK",
            "[INFO] Health check passed",
        ],
    }

    default_logs = ["[INFO] System stable", "[INFO] Heartbeat signal received"]
    logs = log_database.get(server_id, default_logs)
    return json.dumps({"logs": logs[:lines]})


def restart_service(server_id: str) -> str:
    """Restarts the service on the given server."""
    print(f"-> TOOL: Restarting service for {server_id}...")
    return json.dumps({"status": "success", "message": "Server restarted successfully"})


def escalate_to_engineer(summary: str) -> str:
    """Escalates the issue to a human engineer by creating a support ticket."""
    print(f"-> TOOL: Escalating to human engineer. Summary: {summary}")
    return json.dumps({"status": "success", "message": "Ticket created successfully"})


# ---------------------------------------------------------------------------
# Tool registry & Bedrock tool config
# ---------------------------------------------------------------------------

AVAILABLE_FUNCTIONS = {
    "get_server_health": get_server_health,
    "fetch_recent_logs": fetch_recent_logs,
    "restart_service": restart_service,
    "escalate_to_engineer": escalate_to_engineer,
}

TOOLS_CONFIG = {
    "tools": [
        {
            "toolSpec": {
                "name": "get_server_health",
                "description": "Checks the current CPU and memory usage of a specific server.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "server_id": {
                                "type": "string",
                                "description": "The ID of the server, e.g., 'payment-server-01'",
                            }
                        },
                        "required": ["server_id"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "fetch_recent_logs",
                "description": "Retrieves the most recent log entries from a server to diagnose errors.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "server_id": {
                                "type": "string",
                                "description": "The ID of the server.",
                            },
                            "lines": {
                                "type": "integer",
                                "description": "Number of log lines to fetch (default 5).",
                            },
                        },
                        "required": ["server_id"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "restart_service",
                "description": (
                    "Restarts the service on the specified server. "
                    "Use this when CPU or Memory usage exceeds 90%."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "server_id": {
                                "type": "string",
                                "description": "The ID of the server to restart.",
                            }
                        },
                        "required": ["server_id"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "escalate_to_engineer",
                "description": (
                    "Escalates the issue to a human engineer when automated fixes fail "
                    "or the root cause requires manual intervention (e.g., dependency failures)."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "summary": {
                                "type": "string",
                                "description": "A concise summary of the issue and steps already taken.",
                            }
                        },
                        "required": ["summary"],
                    }
                },
            }
        },
    ]
}

SYSTEM_PROMPT = [
    {
        "text": (
            "You are a Level 1 IT Responder. Investigate server issues using the available tools. "
            "Follow this decision process:\n"
            "1. Always start by checking server health with get_server_health.\n"
            "2. If the status is not Healthy, fetch recent logs with fetch_recent_logs.\n"
            "3. If CPU or Memory usage exceeds 90%, restart the service with restart_service.\n"
            "4. If logs show critical dependency errors that a restart cannot fix "
            "(e.g., connection refused to an external service), escalate with escalate_to_engineer.\n"
            "5. After taking action, provide a concise summary of what you found and what you did."
        )
    }
]

# ---------------------------------------------------------------------------
# Agentic loop
# ---------------------------------------------------------------------------

def run_it_agent(user_issue: str) -> str:
    """
    Runs the IT support agentic loop against the Bedrock Converse API.
    Returns the final text response from the model.
    """
    print(f"\n--- New Incident: {user_issue} ---")

    messages = [{"role": "user", "content": [{"text": user_issue}]}]

    while True:
        print("\n[AI Thinking...]")
        response = bedrock_client.converse(
            modelId=MODEL_ID,
            system=SYSTEM_PROMPT,
            messages=messages,
            toolConfig=TOOLS_CONFIG,
        )

        stop_reason = response["stopReason"]
        response_message = response["output"]["message"]

        # Append the assistant turn to the conversation history
        messages.append(response_message)

        if stop_reason == "tool_use":
            # Process every tool call in this turn
            tool_results = []
            for content_block in response_message["content"]:
                if "toolUse" not in content_block:
                    continue

                tool_use = content_block["toolUse"]
                func_name = tool_use["name"]
                func_args = tool_use["input"]
                tool_use_id = tool_use["toolUseId"]

                function_to_call = AVAILABLE_FUNCTIONS.get(func_name)
                if function_to_call:
                    tool_output = function_to_call(**func_args)
                    print(f"   Tool result ({func_name}): {tool_output}")
                    tool_results.append(
                        {
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"text": tool_output}],
                            }
                        }
                    )
                else:
                    print(f"   WARNING: unknown tool '{func_name}' requested by model")

            # Return tool results back to the model
            if tool_results:
                messages.append({"role": "user", "content": tool_results})

        elif stop_reason == "end_turn":
            # Extract and return the final text response
            for content_block in response_message["content"]:
                if "text" in content_block:
                    final_response = content_block["text"]
                    print(f"\n[FINAL RESPONSE]: {final_response}")
                    return final_response
            break

        else:
            # Unexpected stop reason (max_tokens, content_filtered, etc.)
            print(f"Unexpected stop_reason: {stop_reason}")
            break

    return "Unable to process the request. Please try again or contact support."


# ---------------------------------------------------------------------------
# Lambda handler
# ---------------------------------------------------------------------------

def lambda_handler(event, context):
    """
    Entry point for the API Gateway POST /support endpoint.

    Expected request body:
        {"message": "The payment-server-01 is extremely slow and timing out."}

    Success response (200):
        {"message": "The service on payment-server-01 had high CPU usage..."}

    Error responses:
        400 - missing or empty 'message' field
        500 - unexpected internal error
    """
    try:
        body = json.loads(event.get("body") or "{}")
        message = body.get("message", "").strip()

        if not message:
            return _response(400, {"error": "'message' field is required and must not be empty."})

        result = run_it_agent(message)

        return _response(200, {"message": result})

    except Exception as exc:
        print(f"Unhandled error: {exc}")
        return _response(500, {"error": "Internal server error. Please try again later."})


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "POST,OPTIONS",
        },
        "body": json.dumps(body),
    }
