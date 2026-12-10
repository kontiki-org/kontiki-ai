Feature: AI run structured response_schema
  In order to get a typed result for a use case
  As a mesh client
  I want an optional response_schema on ai.run.requested
  so that ai.run.completed.result matches that schema
  or the run fails when the model output does not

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
            model: qwen2.5
            max_tool_calls: 0
            max_run_seconds: 60
          profiles:
            local: {}
      """

  @llm_schema_valid
  Scenario: A result matching response_schema completes as an object
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "summary-1",
        "instructions": "Return a short order summary.",
        "input": {
          "id": "order-42",
          "total": 12
        },
        "response_schema": {
          "type": "object",
          "properties": {
            "summary": {
              "type": "string"
            },
            "total": {
              "type": "number"
            }
          },
          "required": [
            "summary",
            "total"
          ],
          "additionalProperties": false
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
            "content": "Return a short order summary."
          },
          {
            "role": "user",
            "content": "{\"id\": \"order-42\", \"total\": 12}"
          }
        ],
        "response_format": {
          "type": "json_schema",
          "json_schema": {
            "name": "result",
            "strict": true,
            "schema": {
              "type": "object",
              "properties": {
                "summary": {
                  "type": "string"
                },
                "total": {
                  "type": "number"
                }
              },
              "required": [
                "summary",
                "total"
              ],
              "additionalProperties": false
            }
          }
        }
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-schema-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "{\"summary\": \"Order 42 totals 12.\", \"total\": 12}"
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
        "ref": "summary-1",
        "result": {
          "summary": "Order 42 totals 12.",
          "total": 12
        }
      }
      """

  @llm_schema_invalid
  Scenario: A result that violates response_schema fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "summary-2",
        "instructions": "Return a short order summary.",
        "input": {
          "id": "order-42",
          "total": 12
        },
        "response_schema": {
          "type": "object",
          "properties": {
            "summary": {
              "type": "string"
            },
            "total": {
              "type": "number"
            }
          },
          "required": [
            "summary",
            "total"
          ],
          "additionalProperties": false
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
            "content": "Return a short order summary."
          },
          {
            "role": "user",
            "content": "{\"id\": \"order-42\", \"total\": 12}"
          }
        ],
        "response_format": {
          "type": "json_schema",
          "json_schema": {
            "name": "result",
            "strict": true,
            "schema": {
              "type": "object",
              "properties": {
                "summary": {
                  "type": "string"
                },
                "total": {
                  "type": "number"
                }
              },
              "required": [
                "summary",
                "total"
              ],
              "additionalProperties": false
            }
          }
        }
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-schema-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "{\"summary\": \"Order 42 totals 12.\"}"
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "summary-2",
        "code": "RESPONSE_SCHEMA_INVALID",
        "message": "Model output does not match response_schema"
      }
      """

  @llm_schema_empty_content
  Scenario: Empty model content with response_schema fails as LLM_EMPTY_RESPONSE
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "summary-empty",
        "instructions": "Return a summary object.",
        "input": {
          "order_id": "42"
        },
        "response_schema": {
          "type": "object",
          "properties": {
            "summary": {
              "type": "string"
            }
          },
          "required": [
            "summary"
          ],
          "additionalProperties": false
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
            "content": "Return a summary object."
          },
          {
            "role": "user",
            "content": "{\"order_id\": \"42\"}"
          }
        ],
        "response_format": {
          "type": "json_schema",
          "json_schema": {
            "name": "result",
            "strict": true,
            "schema": {
              "type": "object",
              "properties": {
                "summary": {
                  "type": "string"
                }
              },
              "required": [
                "summary"
              ],
              "additionalProperties": false
            }
          }
        }
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-schema-empty",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": ""
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "summary-empty",
        "code": "LLM_EMPTY_RESPONSE",
        "message": "Model returned empty content"
      }
      """

  @llm_schema_non_json_content
  Scenario: Non-JSON model content with response_schema fails as LLM_INVALID_RESPONSE
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "summary-text",
        "instructions": "Return a summary object.",
        "input": {
          "order_id": "42"
        },
        "response_schema": {
          "type": "object",
          "properties": {
            "summary": {
              "type": "string"
            }
          },
          "required": [
            "summary"
          ],
          "additionalProperties": false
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
            "content": "Return a summary object."
          },
          {
            "role": "user",
            "content": "{\"order_id\": \"42\"}"
          }
        ],
        "response_format": {
          "type": "json_schema",
          "json_schema": {
            "name": "result",
            "strict": true,
            "schema": {
              "type": "object",
              "properties": {
                "summary": {
                  "type": "string"
                }
              },
              "required": [
                "summary"
              ],
              "additionalProperties": false
            }
          }
        }
      }
      """
    When the external HTTP API returns status 200 for POST http://127.0.0.1:11434/v1/chat/completions with the following response
      """
      {
        "headers": {},
        "body": {
          "id": "chatcmpl-schema-text",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "not json"
              },
              "finish_reason": "stop"
            }
          ]
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "summary-text",
        "code": "LLM_INVALID_RESPONSE",
        "message": "Model content is not JSON"
      }
      """
