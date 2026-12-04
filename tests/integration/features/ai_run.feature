Feature: AI run without tools
  In order to get a model answer without mesh side effects
  As a mesh client
  I want a session to kontiki-ai
  so that ai.run.requested on that session calls the LLM
  and ai.run.completed or ai.run.failed returns on the same session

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
          profiles:
            local:
              base_url: http://127.0.0.1:11434/v1
              model: qwen2.5
              tools: []
              max_tool_calls: 0
              max_run_seconds: 60
            concise:
              base_url: http://127.0.0.1:11434/v1
              model: qwen2.5-coder
              tools: []
              max_tool_calls: 0
              max_run_seconds: 60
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
          ]
        }
      }
      """
    Then the service publishes the ai.run.completed event on the session with the following payload
      """
      {
        "ref": "order-42",
        "result": "Order 42 totals 12."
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
        "result": "OK"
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
        "result": "Ready"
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
        "message": "Unknown profile: does_not_exist"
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
        "code": "RUN_FAILED",
        "message": "upstream failed"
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
        "result": "Hello world"
      }
      """
