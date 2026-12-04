Feature: AI run execution limits
  In order to keep agent loops bounded on the mesh
  As an operator of kontiki-ai
  I want max_tool_calls and max_run_seconds on each profile
  to stop a run with ai.run.failed

  Background:
    Given the following mesh RPC contracts are available
      """
      [
        {
          "service": "inventory",
          "rpc": "get_stock",
          "description": "Return stock quantity for a SKU",
          "parameters": [
            {
              "name": "sku",
              "schema": {
                "type": "string"
              },
              "required": true
            }
          ]
        }
      ]
      """
    And the kontiki-ai service is running with the following configuration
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
          default_profile: bounded
          profiles:
            bounded:
              base_url: http://127.0.0.1:11434/v1
              model: qwen2.5
              max_tool_calls: 1
              max_run_seconds: 120
              tools:
                - service: inventory
                  rpc: get_stock
            tight_time:
              base_url: http://127.0.0.1:11434/v1
              model: qwen2.5
              tools: []
              max_tool_calls: 0
              max_run_seconds: 1
      """

  @llm_two_tool_rounds
  Scenario: Exceeding max_tool_calls fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "limit-tools",
        "profile": "bounded",
        "instructions": "Look up SKU-1 then SKU-2.",
        "input": {
          "skus": [
            "SKU-1",
            "SKU-2"
          ]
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
            "content": "Look up SKU-1 then SKU-2."
          },
          {
            "role": "user",
            "content": "{\"skus\": [\"SKU-1\", \"SKU-2\"]}"
          }
        ],
        "tools": [
          {
            "type": "function",
            "function": {
              "name": "inventory.get_stock",
              "description": "Return stock quantity for a SKU",
              "parameters": {
                "type": "object",
                "properties": {
                  "sku": {
                    "type": "string"
                  }
                },
                "required": [
                  "sku"
                ]
              }
            }
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-lim-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_a",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-1\"}"
                    }
                  }
                ]
              },
              "finish_reason": "tool_calls"
            }
          ]
        }
      }
      """
    Then the service calls the get_stock method on inventory with the following parameters
      """
      {
        "sku": "SKU-1"
      }
      """
    When the inventory service returns the following result for get_stock
      """
      {
        "sku": "SKU-1",
        "quantity": 2
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Look up SKU-1 then SKU-2."
          },
          {
            "role": "user",
            "content": "{\"skus\": [\"SKU-1\", \"SKU-2\"]}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_a",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-1\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_a",
            "content": "{\"sku\": \"SKU-1\", \"quantity\": 2}"
          }
        ],
        "tools": [
          {
            "type": "function",
            "function": {
              "name": "inventory.get_stock",
              "description": "Return stock quantity for a SKU",
              "parameters": {
                "type": "object",
                "properties": {
                  "sku": {
                    "type": "string"
                  }
                },
                "required": [
                  "sku"
                ]
              }
            }
          }
        ]
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-lim-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_b",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-2\"}"
                    }
                  }
                ]
              },
              "finish_reason": "tool_calls"
            }
          ]
        }
      }
      """
    Then the service does not call any RPC
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "limit-tools",
        "code": "MAX_TOOL_CALLS",
        "message": "Tool call limit exceeded: 1"
      }
      """

  @llm_delayed
  Scenario: Exceeding max_run_seconds fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "limit-time",
        "profile": "tight_time",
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
    When the external HTTP API exceeds the run time budget for POST http://127.0.0.1:11434/v1/chat/completions
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "limit-time",
        "code": "MAX_RUN_SECONDS",
        "message": "Run time limit exceeded: 1s"
      }
      """
