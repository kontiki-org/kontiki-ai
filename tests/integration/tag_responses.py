"""HTTP (and RPC) fixtures preloaded by scenario tags — kontiki-telegram style."""


def _chat(response_id, headers=None, usage=None):
    body = {
        "id": response_id,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "OK"},
                "finish_reason": "stop",
            }
        ],
    }
    if usage is not None:
        body["usage"] = usage
    return {
        "kind": "status",
        "status": 200,
        "headers": headers or {},
        "body": body,
    }


_TAG_FIXTURES = {
    "llm_text_order42": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "Order 42 totals 12.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 11,
                        "completion_tokens": 2,
                        "total_tokens": 13,
                        "prompt_tokens_details": {"cached_tokens": 4},
                    },
                },
            }
        ],
    },
    "llm_text_ok": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "OK",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_text_ready": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-3",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "Ready",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_http_500": {
        "http": [
            {
                "kind": "status",
                "status": 500,
                "headers": {},
                "body": {
                    "error": {
                        "message": "upstream failed",
                    }
                },
            }
        ],
    },
    "llm_empty_body": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": None,
            }
        ],
    },
    "llm_non_json_body": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": "not-json",
            }
        ],
    },
    "llm_schema_valid": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-schema-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": (
                                    '{"summary": "Order 42 totals 12.", "total": 12}'
                                ),
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_schema_invalid": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-schema-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": '{"summary": "Order 42 totals 12."}',
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_schema_empty_content": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-schema-empty",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_schema_non_json_content": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-schema-text",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "not json",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_text_stock_ready": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-override",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "Ready to look up stock.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_tool_then_text": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-tool-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-9"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-tool-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "SKU-9 has 4 units in stock.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
        "rpc": [
            (
                "inventory",
                {
                    "sku": "SKU-9",
                    "quantity": 4,
                },
            )
        ],
    },
    "llm_disallowed_tool_then_text": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-deny-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_deny",
                                        "type": "function",
                                        "function": {
                                            "name": "orders.cancel",
                                            "arguments": '{"order_id": "ORD-1"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-deny-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "I cannot cancel orders.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
    },
    "llm_invalid_arg_missing_then_text": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-arg-missing-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_arg_missing",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": "{}",
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-arg-missing-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "I need a SKU to look up stock.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
    },
    "llm_invalid_arg_unknown_then_text": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-arg-unknown-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_arg_unknown",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": (
                                                '{"sku": "SKU-9", "limit": 10}'
                                            ),
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-arg-unknown-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "Stock lookup does not take a limit.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
    },
    "llm_two_tool_rounds": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-lim-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_a",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-1"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-lim-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_b",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-2"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-lim-3",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": (
                                    "SKU-1 has 2 units. SKU-2 was not looked up."
                                ),
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
        "rpc": [
            (
                "inventory",
                {
                    "sku": "SKU-1",
                    "quantity": 2,
                },
            )
        ],
    },
    "llm_delayed": {
        "http": [
            {
                "kind": "unreachable",
                "sleep_seconds": 1.5,
            }
        ],
    },
    "llm_content_blocks": {
        "http": [
            {
                "kind": "status",
                "status": 200,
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
                                        "thinking": "internal reasoning",
                                    },
                                    {
                                        "type": "text",
                                        "text": "Hello ",
                                    },
                                    {
                                        "type": "text",
                                        "text": "world",
                                    },
                                ],
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            }
        ],
    },
    "llm_content_blocks_tool": {
        "http": [
            {
                "kind": "status",
                "status": 200,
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
                                        "thinking": "I should call get_stock",
                                    },
                                    {
                                        "type": "text",
                                        "text": "Looking up stock.",
                                    },
                                ],
                                "tool_calls": [
                                    {
                                        "id": "call_blocks",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-9"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-blocks-tool-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": "SKU-9 has 4 units in stock.",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
        "rpc": [
            (
                "inventory",
                {
                    "sku": "SKU-9",
                    "quantity": 4,
                },
            )
        ],
    },
    "llm_rpc_client_error": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-rpc-client-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_rpc_client",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-9"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-rpc-client-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": ("The stock lookup failed for that path."),
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
        "rpc": [
            (
                "inventory",
                {
                    "__rpc_client_error__": True,
                    "code": "INVALID_PATH",
                    "message": "Invalid path.",
                },
            )
        ],
    },
    "llm_rpc_server_error": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-rpc-server-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_rpc_server",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-9"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                },
            },
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-rpc-server-2",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": ("The stock service is unavailable."),
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            },
        ],
        "rpc": [
            (
                "inventory",
                RuntimeError("store unavailable"),
            )
        ],
    },
    "llm_usage_partial": {
        "http": [
            _chat(
                "chatcmpl-usage-partial",
                usage={
                    "prompt_tokens": 11,
                    "completion_tokens": 2,
                },
            )
        ],
    },
    "llm_usage_zero": {
        "http": [
            _chat(
                "chatcmpl-usage-zero",
                usage={
                    "prompt_tokens": 11,
                    "completion_tokens": 2,
                    "total_tokens": 13,
                    "prompt_tokens_details": {"cached_tokens": 0},
                },
            )
        ],
    },
    "llm_usage_kept": {
        "http": [
            {
                "kind": "status",
                "status": 200,
                "headers": {},
                "body": {
                    "id": "chatcmpl-usage-kept-1",
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "inventory.get_stock",
                                            "arguments": '{"sku": "SKU-9"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": "tool_calls",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 40,
                        "completion_tokens": 15,
                        "total_tokens": 55,
                    },
                },
            },
            {
                "kind": "status",
                "status": 500,
                "headers": {},
                "body": {"error": {"message": "upstream failed"}},
            },
        ],
        "rpc": [
            (
                "inventory",
                {"sku": "SKU-9", "quantity": 4},
            )
        ],
    },
    "llm_quota_replace": {
        "http": [
            _chat(
                "chatcmpl-quota-1",
                headers={
                    "x-ratelimit-limit-tokens-minute": "5000000",
                    "x-ratelimit-remaining-tokens-minute": "4980000",
                    "x-ratelimit-limit-req-minute": "720",
                    "x-ratelimit-remaining-req-minute": "717",
                },
            ),
            _chat("chatcmpl-quota-2"),
            _chat(
                "chatcmpl-quota-3",
                headers={
                    "x-ratelimit-limit-tokens-minute": "5000000",
                    "x-ratelimit-remaining-tokens-minute": "1000",
                },
            ),
        ],
    },
    "llm_quota_openai": {
        "http": [
            _chat(
                "chatcmpl-quota-openai",
                headers={
                    "x-ratelimit-limit-tokens": "100000",
                    "x-ratelimit-remaining-tokens": "90000",
                    "x-ratelimit-reset-tokens": "2026-12-07T10:00:00+00:00",
                },
            )
        ],
    },
    "llm_quota_duration": {
        "http": [
            _chat(
                "chatcmpl-quota-duration",
                headers={
                    "x-ratelimit-limit-requests": "500",
                    "x-ratelimit-remaining-requests": "499",
                    "x-ratelimit-reset-requests": "6m0s",
                },
            )
        ],
    },
    "llm_quota_anthropic": {
        "http": [
            _chat(
                "chatcmpl-quota-anthropic",
                headers={
                    "anthropic-ratelimit-input-tokens-limit": "100000",
                    "anthropic-ratelimit-input-tokens-remaining": "90000",
                    "anthropic-ratelimit-output-tokens-limit": "20000",
                    "anthropic-ratelimit-output-tokens-remaining": "19000",
                },
            )
        ],
    },
}


def fixture_for_tag(tag):
    return _TAG_FIXTURES.get(tag)
