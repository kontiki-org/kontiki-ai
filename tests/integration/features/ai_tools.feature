Feature: AI run tools and mesh gate
  In order to let a model act on the mesh under a fixed policy
  As an operator of kontiki-ai
  I want each profile allowlist to define which RPCs are exposed as tools
  and kontiki-ai to gate every tool_call before Messenger.call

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
        },
        {
          "service": "orders",
          "rpc": "get_order",
          "description": "Return an order by id",
          "parameters": [
            {
              "name": "order_id",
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
          default_profile: ops_agent
          providers:
            local:
              base_url: http://127.0.0.1:11434/v1
              api_key: null
          defaults:
            provider: local
            model: qwen2.5
          profiles:
            local:
              max_tool_calls: 0
              max_run_seconds: 60
            ops_agent:
              max_tool_calls: 8
              max_run_seconds: 120
              tools:
                inventory: [get_stock]
                orders: [get_order]
            bare_tools:
              max_tool_calls: 8
              max_run_seconds: 120
              tools:
                inventory: [ping]
            broken_tools:
              max_tool_calls: 8
              max_run_seconds: 60
              tools:
                inventory: [missing_rpc]
      """

  @llm_tool_then_text
  Scenario: An allowlisted tool_call is executed then the run completes
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "stock-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-tool-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\"}"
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
        "sku": "SKU-9"
      }
      """
    When the inventory service returns the following result for get_stock
      """
      {
        "sku": "SKU-9",
        "quantity": 4
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_1",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": "{\"sku\": \"SKU-9\", \"quantity\": 4}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-tool-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "SKU-9 has 4 units in stock."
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
        "ref": "stock-1",
        "result": "SKU-9 has 4 units in stock."
      }
      """

  @llm_disallowed_tool_then_text
  Scenario: A tool_call outside the profile allowlist is refused
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "stock-2",
        "profile": "ops_agent",
        "instructions": "Cancel order ORD-1.",
        "input": {
          "order_id": "ORD-1"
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
            "content": "Cancel order ORD-1."
          },
          {
            "role": "user",
            "content": "{\"order_id\": \"ORD-1\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-deny-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_deny",
                    "type": "function",
                    "function": {
                      "name": "orders.cancel",
                      "arguments": "{\"order_id\": \"ORD-1\"}"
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
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "Cancel order ORD-1."
          },
          {
            "role": "user",
            "content": "{\"order_id\": \"ORD-1\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_deny",
                "type": "function",
                "function": {
                  "name": "orders.cancel",
                  "arguments": "{\"order_id\": \"ORD-1\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_deny",
            "content": "{\"error\": \"TOOL_NOT_ALLOWED\", \"message\": \"Tool not allowed: orders.cancel\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-deny-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "I cannot cancel orders."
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
        "ref": "stock-2",
        "result": "I cannot cancel orders."
      }
      """

  @llm_invalid_arg_missing_then_text
  Scenario: A tool_call with a missing required argument is refused locally
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "arg-missing-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-arg-missing-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_arg_missing",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{}"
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
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_arg_missing",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_arg_missing",
            "content": "{\"error\": \"INVALID_ARGUMENT\", \"message\": \"Missing required argument: sku\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-arg-missing-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "I need a SKU to look up stock."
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
        "ref": "arg-missing-1",
        "result": "I need a SKU to look up stock."
      }
      """

  @llm_invalid_arg_unknown_then_text
  Scenario: A tool_call with an unknown argument is refused locally
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "arg-unknown-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-arg-unknown-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_arg_unknown",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\", \"limit\": 10}"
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
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_arg_unknown",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\", \"limit\": 10}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_arg_unknown",
            "content": "{\"error\": \"INVALID_ARGUMENT\", \"message\": \"Unknown argument: limit\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-arg-unknown-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "Stock lookup does not take a limit."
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
        "ref": "arg-unknown-1",
        "result": "Stock lookup does not take a limit."
      }
      """

  @llm_text_ok
  Scenario: An empty tool allowlist sends no tools to the provider
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "plain-1",
        "profile": "local",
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
          "id": "chatcmpl-plain",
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
        "ref": "plain-1",
        "result": "OK"
      }
      """

  @llm_text_stock_ready
  Scenario: An entrypoint without a docstring exposes an empty tool description
    Given the following mesh RPC contracts are available
      """
      [
        {
          "service": "inventory",
          "rpc": "ping"
        }
      ]
      """
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "stock-3",
        "profile": "bare_tools",
        "instructions": "Check stock.",
        "input": {
          "sku": "SKU-1"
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
            "content": "Check stock."
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-1\"}"
          }
        ],
        "tools": [
          {
            "type": "function",
            "function": {
              "name": "inventory.ping",
              "description": "",
              "parameters": {
                "type": "object",
                "properties": {}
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
          "id": "chatcmpl-override",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "Ready to look up stock."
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
        "ref": "stock-3",
        "result": "Ready to look up stock."
      }
      """

  Scenario: A missing allowlisted entrypoint fails the run
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "broken-1",
        "profile": "broken_tools",
        "instructions": "Look up stock.",
        "input": {
          "sku": "SKU-1"
        }
      }
      """
    Then the service publishes the ai.run.failed event on the session with the following payload
      """
      {
        "ref": "broken-1",
        "code": "TOOL_UNRESOLVED",
        "message": "Unknown entrypoint: inventory.missing_rpc"
      }
      """

  @llm_content_blocks_tool
  Scenario: Thinking content blocks are dropped before the tool loop continues
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "blocks-tool-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-blocks-tool-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": [
                  {
                    "type": "thinking",
                    "thinking": "I should call get_stock"
                  },
                  {
                    "type": "text",
                    "text": "Looking up stock."
                  }
                ],
                "tool_calls": [
                  {
                    "id": "call_blocks",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\"}"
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
        "sku": "SKU-9"
      }
      """
    When the inventory service returns the following result for get_stock
      """
      {
        "sku": "SKU-9",
        "quantity": 4
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": "Looking up stock.",
            "tool_calls": [
              {
                "id": "call_blocks",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_blocks",
            "content": "{\"sku\": \"SKU-9\", \"quantity\": 4}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-blocks-tool-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "SKU-9 has 4 units in stock."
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
        "ref": "blocks-tool-1",
        "result": "SKU-9 has 4 units in stock."
      }
      """

  @llm_rpc_client_error
  Scenario: An RPC client error is returned to the model and the run continues
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "rpc-client-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-rpc-client-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_rpc_client",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\"}"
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
        "sku": "SKU-9"
      }
      """
    When the inventory service returns the following client error for get_stock
      """
      {
        "code": "INVALID_PATH",
        "message": "Invalid path."
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_rpc_client",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_rpc_client",
            "content": "{\"error\": \"INVALID_PATH\", \"message\": \"Invalid path.\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-rpc-client-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "The stock lookup failed for that path."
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
        "ref": "rpc-client-1",
        "result": "The stock lookup failed for that path."
      }
      """

  @llm_rpc_server_error
  Scenario: An RPC server error is returned to the model and the run continues
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "rpc-server-1",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-rpc-server-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_rpc_server",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\"}"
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
        "sku": "SKU-9"
      }
      """
    When the inventory service returns the following server error for get_stock
      """
      {
        "code": "INTERNAL_ERROR",
        "message": "store unavailable"
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_rpc_server",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_rpc_server",
            "content": "{\"error\": \"INTERNAL_ERROR\", \"message\": \"store unavailable\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-rpc-server-2",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": "The stock service is unavailable."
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
        "ref": "rpc-server-1",
        "result": "The stock service is unavailable."
      }
      """

  @llm_usage_kept
  Scenario: A failure after a response keeps that response in the usage
    When I open a session to the service and publish the ai.run.requested event with the following payload
      """
      {
        "ref": "usage-kept",
        "profile": "ops_agent",
        "instructions": "How many units of SKU-9 are in stock?",
        "input": {
          "sku": "SKU-9"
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
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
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
          "id": "chatcmpl-usage-kept-1",
          "choices": [
            {
              "index": 0,
              "message": {
                "role": "assistant",
                "content": null,
                "tool_calls": [
                  {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                      "name": "inventory.get_stock",
                      "arguments": "{\"sku\": \"SKU-9\"}"
                    }
                  }
                ]
              },
              "finish_reason": "tool_calls"
            }
          ],
          "usage": {
            "prompt_tokens": 40,
            "completion_tokens": 15,
            "total_tokens": 55
          }
        }
      }
      """
    Then the service calls the get_stock method on inventory with the following parameters
      """
      {
        "sku": "SKU-9"
      }
      """
    When the inventory service returns the following result for get_stock
      """
      {
        "sku": "SKU-9",
        "quantity": 4
      }
      """
    Then the service sends a POST request to http://127.0.0.1:11434/v1/chat/completions with the following request
      """
      {
        "model": "qwen2.5",
        "messages": [
          {
            "role": "system",
            "content": "How many units of SKU-9 are in stock?"
          },
          {
            "role": "user",
            "content": "{\"sku\": \"SKU-9\"}"
          },
          {
            "role": "assistant",
            "content": null,
            "tool_calls": [
              {
                "id": "call_1",
                "type": "function",
                "function": {
                  "name": "inventory.get_stock",
                  "arguments": "{\"sku\": \"SKU-9\"}"
                }
              }
            ]
          },
          {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": "{\"sku\": \"SKU-9\", \"quantity\": 4}"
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
          },
          {
            "type": "function",
            "function": {
              "name": "orders.get_order",
              "description": "Return an order by id",
              "parameters": {
                "type": "object",
                "properties": {
                  "order_id": {
                    "type": "string"
                  }
                },
                "required": [
                  "order_id"
                ]
              }
            }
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
        "ref": "usage-kept",
        "code": "LLM_HTTP_ERROR",
        "message": "HTTP 500: upstream failed",
        "usage": {
          "provider": "local",
          "model": "qwen2.5",
          "model_calls": 1,
          "tool_calls": 1,
          "tokens": {
            "input": 40,
            "output": 15,
            "total": 55,
            "cached": null
          }
        }
      }
      """
