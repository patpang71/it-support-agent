"""
Unit tests for the IT Support Agent Lambda (app.py).

Run with:
    python -m pytest lambdas/it-support-lambda/tests/ -v
or from within this directory:
    python -m pytest -v
"""

import json
import sys
import os
import unittest
from unittest.mock import MagicMock, patch

# Ensure the lambda source directory is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (
    get_server_health,
    fetch_recent_logs,
    restart_service,
    escalate_to_engineer,
    lambda_handler,
    run_it_agent,
    AVAILABLE_FUNCTIONS,
)


# ---------------------------------------------------------------------------
# Tool unit tests
# ---------------------------------------------------------------------------

class TestGetServerHealth(unittest.TestCase):
    def test_known_high_cpu_server(self):
        result = json.loads(get_server_health("payment-server-01"))
        self.assertEqual(result["cpu"], "98%")
        self.assertEqual(result["status"], "Warning")

    def test_known_healthy_server(self):
        result = json.loads(get_server_health("db-node-02"))
        self.assertEqual(result["status"], "Healthy")
        self.assertLess(int(result["cpu"].rstrip("%")), 50)

    def test_known_critical_memory_server(self):
        result = json.loads(get_server_health("auth-service-03"))
        self.assertEqual(result["status"], "Critical")
        self.assertEqual(result["memory"], "95%")

    def test_unknown_server_returns_error(self):
        result = json.loads(get_server_health("nonexistent-server-99"))
        self.assertIn("error", result)

    def test_returns_valid_json_string(self):
        raw = get_server_health("frontend-node-04")
        self.assertIsInstance(raw, str)
        parsed = json.loads(raw)
        self.assertIn("cpu", parsed)
        self.assertIn("memory", parsed)
        self.assertIn("status", parsed)


class TestFetchRecentLogs(unittest.TestCase):
    def test_returns_correct_number_of_lines(self):
        result = json.loads(fetch_recent_logs("payment-server-01", lines=3))
        self.assertEqual(len(result["logs"]), 3)

    def test_default_lines_is_five(self):
        result = json.loads(fetch_recent_logs("payment-server-01"))
        self.assertEqual(len(result["logs"]), 5)

    def test_known_server_logs_contain_entries(self):
        result = json.loads(fetch_recent_logs("db-node-02"))
        self.assertTrue(len(result["logs"]) > 0)
        for line in result["logs"]:
            self.assertIsInstance(line, str)

    def test_unknown_server_returns_default_logs(self):
        result = json.loads(fetch_recent_logs("unknown-server-xx"))
        self.assertIn("logs", result)
        self.assertTrue(len(result["logs"]) > 0)


class TestRestartService(unittest.TestCase):
    def test_returns_success_status(self):
        result = json.loads(restart_service("payment-server-01"))
        self.assertEqual(result["status"], "success")

    def test_returns_message(self):
        result = json.loads(restart_service("auth-service-03"))
        self.assertIn("message", result)
        self.assertIsInstance(result["message"], str)

    def test_returns_valid_json(self):
        raw = restart_service("any-server")
        parsed = json.loads(raw)
        self.assertIsInstance(parsed, dict)


class TestEscalateToEngineer(unittest.TestCase):
    def test_returns_success_status(self):
        result = json.loads(escalate_to_engineer("search-index-09 is unreachable"))
        self.assertEqual(result["status"], "success")

    def test_returns_ticket_confirmation(self):
        result = json.loads(escalate_to_engineer("Critical dependency failure"))
        self.assertIn("message", result)

    def test_returns_valid_json(self):
        raw = escalate_to_engineer("Any summary")
        parsed = json.loads(raw)
        self.assertIsInstance(parsed, dict)


class TestAvailableFunctions(unittest.TestCase):
    def test_all_tools_registered(self):
        expected_tools = {
            "get_server_health",
            "fetch_recent_logs",
            "restart_service",
            "escalate_to_engineer",
        }
        self.assertEqual(set(AVAILABLE_FUNCTIONS.keys()), expected_tools)

    def test_all_registered_values_are_callable(self):
        for name, func in AVAILABLE_FUNCTIONS.items():
            self.assertTrue(callable(func), f"{name} is not callable")


# ---------------------------------------------------------------------------
# Lambda handler tests
# ---------------------------------------------------------------------------

class TestLambdaHandler(unittest.TestCase):
    """Tests for lambda_handler using a mocked run_it_agent."""

    @patch("app.run_it_agent")
    def test_success_response(self, mock_agent):
        mock_agent.return_value = (
            "The service on payment-server-01 had high CPU usage at 98%. "
            "I have restarted the service, and it should be running more smoothly now."
        )
        event = {"body": json.dumps({"message": "payment-server-01 is slow"})}
        response = lambda_handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        body = json.loads(response["body"])
        self.assertIn("message", body)
        mock_agent.assert_called_once_with("payment-server-01 is slow")

    @patch("app.run_it_agent")
    def test_cors_headers_present(self, mock_agent):
        mock_agent.return_value = "OK"
        event = {"body": json.dumps({"message": "test"})}
        response = lambda_handler(event, None)

        self.assertIn("Access-Control-Allow-Origin", response["headers"])
        self.assertEqual(response["headers"]["Access-Control-Allow-Origin"], "*")

    def test_missing_message_returns_400(self):
        event = {"body": json.dumps({})}
        response = lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 400)
        body = json.loads(response["body"])
        self.assertIn("error", body)

    def test_empty_message_returns_400(self):
        event = {"body": json.dumps({"message": "   "})}
        response = lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 400)

    def test_empty_body_returns_400(self):
        event = {"body": "{}"}
        response = lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 400)

    def test_none_body_returns_400(self):
        event = {"body": None}
        response = lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 400)

    @patch("app.run_it_agent", side_effect=Exception("Bedrock unavailable"))
    def test_unexpected_exception_returns_500(self, _mock_agent):
        event = {"body": json.dumps({"message": "some issue"})}
        response = lambda_handler(event, None)
        self.assertEqual(response["statusCode"], 500)
        body = json.loads(response["body"])
        self.assertIn("error", body)


# ---------------------------------------------------------------------------
# Agentic loop integration tests (Bedrock mocked)
# ---------------------------------------------------------------------------

class TestRunItAgent(unittest.TestCase):
    """Tests for run_it_agent with the Bedrock client fully mocked."""

    def _make_end_turn_response(self, text: str) -> dict:
        """Helper: build a Bedrock Converse response that ends the conversation."""
        return {
            "stopReason": "end_turn",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": text}],
                }
            },
        }

    def _make_tool_use_response(self, tool_name: str, tool_args: dict, tool_use_id: str = "tu_001") -> dict:
        """Helper: build a Bedrock Converse response that requests a tool call."""
        return {
            "stopReason": "tool_use",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "toolUse": {
                                "toolUseId": tool_use_id,
                                "name": tool_name,
                                "input": tool_args,
                            }
                        }
                    ],
                }
            },
        }

    @patch("app.bedrock_client")
    def test_end_turn_on_first_response(self, mock_bedrock):
        final_text = "Everything looks healthy, no action needed."
        mock_bedrock.converse.return_value = self._make_end_turn_response(final_text)

        result = run_it_agent("Is db-node-02 healthy?")

        self.assertEqual(result, final_text)
        self.assertEqual(mock_bedrock.converse.call_count, 1)

    @patch("app.bedrock_client")
    def test_tool_use_then_end_turn(self, mock_bedrock):
        """Model calls get_server_health, then gives a final answer."""
        tool_response = self._make_tool_use_response(
            "get_server_health", {"server_id": "payment-server-01"}
        )
        final_text = "CPU was at 98%, service restarted."
        end_response = self._make_end_turn_response(final_text)

        mock_bedrock.converse.side_effect = [tool_response, end_response]

        result = run_it_agent("payment-server-01 is slow")

        self.assertEqual(result, final_text)
        self.assertEqual(mock_bedrock.converse.call_count, 2)

    @patch("app.bedrock_client")
    def test_unknown_tool_does_not_crash(self, mock_bedrock):
        """If the model hallucinates an unknown tool, the loop should not crash."""
        tool_response = self._make_tool_use_response(
            "nonexistent_tool", {"server_id": "any"}
        )
        final_text = "I could not complete the action."
        end_response = self._make_end_turn_response(final_text)

        mock_bedrock.converse.side_effect = [tool_response, end_response]

        result = run_it_agent("something")
        # Should still return the final response without raising
        self.assertEqual(result, final_text)


if __name__ == "__main__":
    unittest.main()
