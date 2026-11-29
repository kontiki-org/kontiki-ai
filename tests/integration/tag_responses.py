"""HTTP (and RPC) fixtures preloaded by scenario tags — kontiki-telegram style."""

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
            }
        ],
        "rpc": [
            (
                "inventory",
                RuntimeError("store unavailable"),
            )
        ],
    },
}


def fixture_for_tag(tag):
    return _TAG_FIXTURES.get(tag)
