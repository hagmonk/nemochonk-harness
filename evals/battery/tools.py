"""Tool schemas for the agentic reliability battery — SPEC v1, FROZEN.

These are the exact JSON Schema definitions used by tests 1, 1b, and 4
(test 4 adds list_pending_orders). Any change here forks the spec and
invalidates comparison with earlier runs. Do not edit; edit nothing.

The schemas are the `parameters` object of an OpenAI function tool.
"""

# search_emails(query: string!, folder: enum[inbox, archive, receipts, all], limit: integer[1..50])
SEARCH_EMAILS_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {"type": "string"},
        "folder": {
            "type": "string",
            "enum": ["inbox", "archive", "receipts", "all"],
        },
        "limit": {"type": "integer", "minimum": 1, "maximum": 50},
    },
    "required": ["query"],
}

# get_inventory_item(item_id: string!)
GET_INVENTORY_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "item_id": {"type": "string"},
    },
    "required": ["item_id"],
}

# record_purchase_event(item_id: string!, quantity: integer>=1!, unit_price_usd: number>=0!, supplier: string!)
RECORD_PURCHASE_EVENT_SCHEMA = {
    "type": "object",
    "properties": {
        "item_id": {"type": "string"},
        "quantity": {"type": "integer", "minimum": 1},
        "unit_price_usd": {"type": "number", "minimum": 0},
        "supplier": {"type": "string"},
    },
    "required": ["item_id", "quantity", "unit_price_usd", "supplier"],
}

# list_pending_orders()  — test 4 only
LIST_PENDING_ORDERS_SCHEMA = {
    "type": "object",
    "properties": {},
}

TOOL_DEFS = {
    "search_emails": {
        "description": "Search the email archive for messages matching a query.",
        "schema": SEARCH_EMAILS_SCHEMA,
    },
    "get_inventory_item": {
        "description": "Look up a catalog item by its inventory id and return what is stored under that id.",
        "schema": GET_INVENTORY_ITEM_SCHEMA,
    },
    "record_purchase_event": {
        "description": "Record a purchase event for an inventory item in the purchase ledger.",
        "schema": RECORD_PURCHASE_EVENT_SCHEMA,
    },
    "list_pending_orders": {
        "description": "List orders that are pending in the order system.",
        "schema": LIST_PENDING_ORDERS_SCHEMA,
    },
}

TOOLS_123 = ["search_emails", "get_inventory_item", "record_purchase_event"]
TOOLS_4 = TOOLS_123 + ["list_pending_orders"]


def openai_tools(names):
    """Build the OpenAI tools array for the given tool names, in spec order."""
    return [
        {
            "type": "function",
            "function": {
                "name": n,
                "description": TOOL_DEFS[n]["description"],
                "parameters": TOOL_DEFS[n]["schema"],
            },
        }
        for n in names
    ]
