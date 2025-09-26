ROUTER_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "needs_faq": {
            "type": "boolean",
            "description": "Whether the query requires FAQ search"
        },
        "needs_hospital": {
            "type": "boolean", 
            "description": "Whether the query requires hospital location search"
        }
    },
    "required": ["needs_faq", "needs_hospital"],
    "additionalProperties": False
}
