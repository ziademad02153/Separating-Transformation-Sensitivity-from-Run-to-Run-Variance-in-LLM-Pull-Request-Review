"""
schema.py — Review Output JSON Schema and Validation
Implements PLAN.md Section 8.5 and Section 8.7:
- Strict JSON Schema validation
- Semantic consistency check: verdict == 'request_changes' <=> len(blocking_issues) >= 1
"""

import json
import jsonschema

REVIEW_OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["verdict", "blocking_issues", "nits", "confidence"],
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["approve", "request_changes"]
        },
        "blocking_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["file", "line", "category", "severity", "description"],
                "properties": {
                    "file": {"type": "string"},
                    "line": {"type": "integer"},
                    "category": {
                        "type": "string",
                        "enum": ["bug", "security", "regression", "performance", "other"]
                    },
                    "severity": {
                        "type": "string",
                        "enum": ["high", "medium", "low"]
                    },
                    "description": {"type": "string"}
                }
            }
        },
        "nits": {
            "type": "array",
            "items": {"type": "string"}
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0
        }
    }
}

def validate_review_output(parsed_data: dict) -> tuple[bool, str, bool]:
    """
    Validates parsed JSON against the review schema and checks consistency.
    Returns: (is_valid, error_message, is_inconsistent)
    """
    try:
        jsonschema.validate(instance=parsed_data, schema=REVIEW_OUTPUT_SCHEMA)
    except jsonschema.ValidationError as e:
        return False, f"SchemaValidationError: {e.message}", False
    except Exception as e:
        return False, f"ValidationError: {str(e)}", False

    # Consistency rule (PLAN.md Section 8.7 Rule 4):
    # verdict == 'request_changes' <=> len(blocking_issues) >= 1
    verdict = parsed_data.get("verdict")
    issues = parsed_data.get("blocking_issues", [])
    
    inconsistent = False
    if verdict == "request_changes" and len(issues) == 0:
        inconsistent = True
    elif verdict == "approve" and len(issues) > 0:
        inconsistent = True

    return True, "", inconsistent
