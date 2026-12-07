Feature: AI run consumption
  In order to see what the provider last reported
  As a mesh client
  I want quotas from the consumption RPC

  Each quota carries observed_at, the instant the headers were read.
  It is present on the payload. The examples leave it out.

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
          default_profile: chat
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
            chat: {}
            ops: {}
      """

  @llm_quota_replace
  Scenario: Recognized rate-limit headers replace the quotas and unrecognized ones leave them
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": null,
            "profiles": ["chat", "ops"]
          }
        }
      }
      """
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-1",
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
        "headers": {
          "x-ratelimit-limit-tokens-minute": "5000000",
          "x-ratelimit-remaining-tokens-minute": "4980000",
          "x-ratelimit-limit-req-minute": "720",
          "x-ratelimit-remaining-req-minute": "717"
        },
        "body": {
          "id": "chatcmpl-quota-1",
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
        "ref": "quota-1",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "tokens",
                "window": "minute",
                "limit": 5000000,
                "remaining": 4980000,
                "reset_at": null
              },
              {
                "metric": "requests",
                "window": "minute",
                "limit": 720,
                "remaining": 717,
                "reset_at": null
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-2",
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
          "id": "chatcmpl-quota-2",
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
        "ref": "quota-2",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "tokens",
                "window": "minute",
                "limit": 5000000,
                "remaining": 4980000,
                "reset_at": null
              },
              {
                "metric": "requests",
                "window": "minute",
                "limit": 720,
                "remaining": 717,
                "reset_at": null
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-3",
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
        "headers": {
          "x-ratelimit-limit-tokens-minute": "5000000",
          "x-ratelimit-remaining-tokens-minute": "1000"
        },
        "body": {
          "id": "chatcmpl-quota-3",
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
        "ref": "quota-3",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "tokens",
                "window": "minute",
                "limit": 5000000,
                "remaining": 1000,
                "reset_at": null
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """

  @llm_quota_openai
  Scenario: An OpenAI rate-limit header has no window and keeps an absolute reset
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-openai",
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
        "headers": {
          "x-ratelimit-limit-tokens": "100000",
          "x-ratelimit-remaining-tokens": "90000",
          "x-ratelimit-reset-tokens": "2026-12-07T10:00:00+00:00"
        },
        "body": {
          "id": "chatcmpl-quota-openai",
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
        "ref": "quota-openai",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "tokens",
                "window": null,
                "limit": 100000,
                "remaining": 90000,
                "reset_at": "2026-12-07T10:00:00+00:00"
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """

  @llm_quota_duration
  Scenario: A duration reset does not become a date
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-duration",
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
        "headers": {
          "x-ratelimit-limit-requests": "500",
          "x-ratelimit-remaining-requests": "499",
          "x-ratelimit-reset-requests": "6m0s"
        },
        "body": {
          "id": "chatcmpl-quota-duration",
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
        "ref": "quota-duration",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "requests",
                "window": null,
                "limit": 500,
                "remaining": 499,
                "reset_at": null
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """

  @llm_quota_anthropic
  Scenario: Anthropic input and output limits are two quotas
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "quota-anthropic",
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
        "headers": {
          "anthropic-ratelimit-input-tokens-limit": "100000",
          "anthropic-ratelimit-input-tokens-remaining": "90000",
          "anthropic-ratelimit-output-tokens-limit": "20000",
          "anthropic-ratelimit-output-tokens-remaining": "19000"
        },
        "body": {
          "id": "chatcmpl-quota-anthropic",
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
        "ref": "quota-anthropic",
        "result": "OK"
      }
      """
    When I call the consumption RPC
    Then the RPC response is
      """
      {
        "local": {
          "qwen2.5": {
            "quotas": [
              {
                "metric": "input_tokens",
                "window": null,
                "limit": 100000,
                "remaining": 90000,
                "reset_at": null
              },
              {
                "metric": "output_tokens",
                "window": null,
                "limit": 20000,
                "remaining": 19000,
                "reset_at": null
              }
            ],
            "profiles": ["chat", "ops"]
          }
        }
      }
      """
