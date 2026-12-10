Feature: AI run without tools
  In order to get a model answer without mesh side effects
  As a mesh client
  I want a session to kontiki-ai
  so that ai.run.requested on that session calls the LLM
  and ai.run.completed or ai.run.failed returns on the same session

  The terminal event carries usage. duration_ms is the measured run time
  and is present on the payload. The examples leave it out.

  Background:
    Given the kontiki-ai service is running with the following configuration
      """
      kontiki:
        amqp:
          url: amqp://guest:guest@localhost/
        shutdown:
          grace_seconds: 1
      logging:
        version: 1
        disable_existing_loggers: false
        formatters:
          default:
            format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            datefmt: "%Y-%m-%d %H:%M:%S"
        handlers:
          file:
            class: logging.FileHandler
            formatter: default
            filename: /tmp/kontiki-ai.log
            level: INFO
        root:
          level: DEBUG
          handlers:
            - file
      app:
        ai:
          default_profile: local
          providers:
            local:
              base_url: http://127.0.0.1:11434/v1
              api_key: null
          defaults:
            provider: local
            max_tool_calls: 0
            max_run_seconds: 60
          profiles:
            local:
              model: qwen2.5
            concise:
              model: qwen2.5-coder
      """

  @llm_text_order42
  Scenario: A run completes with the model output and echoes ref
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "order-42",
        "instructions": "Summarize this order for an ops agent.",
        "input": {
          "id": "order-42",
          "total": 12
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Summarize this order for an ops agent."
          },
          {
            "role": "user",
            "content": "{\"id\": \"order-42\", \"total\": 12}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "Order 42 totals 12."
              },
              "finish_reason": "stop"
            }
          ],
          "usage": {
            "prompt_tokens": 11,
            "completion_tokens": 2,
            "total_tokens": 13,
            "prompt_tokens_details": {
              "cached_tokens": 4
            }
          }
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "order-42",
        "result": "Order 42 totals 12.",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": 11,
            "output": 2,
            "total": 13,
            "cached": 4
          }
        }
      }
      """

  @llm_usage_partial
  Scenario: A token field the model did not report stays null
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "usage-partial",
        "instructions": "Reply with OK.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply with OK."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-usage-partial",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "OK"
              },
              "finish_reason": "stop"
            }
          ],
          "usage": {
            "prompt_tokens": 11,
            "completion_tokens": 2
          }
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "usage-partial",
        "result": "OK",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": 11,
            "output": 2,
            "total": null,
            "cached": null
          }
        }
      }
      """

  @llm_usage_zero
  Scenario: A zero reported by the model stays zero
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "usage-zero",
        "instructions": "Reply with OK.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply with OK."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-usage-zero",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "OK"
              },
              "finish_reason": "stop"
            }
          ],
          "usage": {
            "prompt_tokens": 11,
            "completion_tokens": 2,
            "total_tokens": 13,
            "prompt_tokens_details": {
              "cached_tokens": 0
            }
          }
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "usage-zero",
        "result": "OK",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": 11,
            "output": 2,
            "total": 13,
            "cached": 0
          }
        }
      }
      """

  @llm_text_ok
  Scenario: A run without ref still completes
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "instructions": "Reply with OK.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply with OK."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "OK"
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "result": "OK",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": null,
            "output": null,
            "total": null,
            "cached": null
          }
        }
      }
      """

  @llm_text_ready
  Scenario: An explicit profile selects that profile model
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "job-7",
        "profile": "concise",
        "instructions": "One word.",
        "input": {
          "topic": "status"
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5-coder",
        "messages": [
          {
            "role": "system",
            "content": "One word."
          },
          {
            "role": "user",
            "content": "{\"topic\": \"status\"}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-3",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "Ready"
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "job-7",
        "result": "Ready",
        "usage": {
          "provider": "local",
          "model": "qwen2.5-coder",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": null,
            "output": null,
            "total": null,
            "cached": null
          }
        }
      }
      """

  Scenario: An unknown profile fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "job-missing",
        "profile": "does_not_exist",
        "instructions": "Ignore.",
        "input": {
          "x": 1
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "job-missing",
        "code": "PROFILE_UNKNOWN",
        "message": "Unknown profile: does_not_exist",
        "usage": {
          "provider": null,
          "model": null,
          "model_calls": 0,
          "tool_calls": 0,
          "tokens": {
            "input": null,
            "output": null,
            "total": null,
            "cached": null
          }
        }
      }
      """

  @llm_http_500
  Scenario: A provider error fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "order-99",
        "instructions": "Summarize this order.",
        "input": {
          "id": "order-99"
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Summarize this order."
          },
          {
            "role": "user",
            "content": "{\"id\": \"order-99\"}"
          }
        ]
      }
      """
    When the external HTTP API returns status 500 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "error": {
            "message": "upstream failed"
          }
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "order-99",
        "code": "LLM_HTTP_ERROR",
        "message": "HTTP 500: upstream failed",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 0,
          "tool_calls": 0,
          "tokens": {
            "input": null,
            "output": null,
            "total": null,
            "cached": null
          }
        }
      }
      """

  @llm_empty_body
  Scenario: An empty LLM HTTP body fails with LLM_EMPTY_RESPONSE
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "empty-body",
        "instructions": "Reply briefly.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply briefly."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": null
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "empty-body",
        "code": "LLM_EMPTY_RESPONSE",
        "message": "Empty LLM response (HTTP 200)"
      }
      """

  @llm_non_json_body
  Scenario: A non-JSON LLM HTTP body fails with LLM_INVALID_RESPONSE
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "non-json-body",
        "instructions": "Reply briefly.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply briefly."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": "not-json"
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "non-json-body",
        "code": "LLM_INVALID_RESPONSE",
        "message": "Non-JSON LLM response (HTTP 200)"
      }
      """

  @llm_content_blocks
  Scenario: A content list with thinking blocks is flattened to text
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "blocks-1",
        "instructions": "Reply briefly.",
        "input": {
          "ping": true
        }
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Reply briefly."
          },
          {
            "role": "user",
            "content": "{\"ping\": true}"
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-blocks-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": [
                  {
                    "type": "thinking",
                    "thinking": "internal reasoning"
                  },
                  {
                    "type": "text",
                    "text": "Hello "
                  },
                  {
                    "type": "text",
                    "text": "world"
                  }
                ]
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "blocks-1",
        "result": "Hello world",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 0,
          "tokens": {
            "input": null,
            "output": null,
            "total": null,
            "cached": null
          }
        }
      }
      """
