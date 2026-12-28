"""Shared fake data for the API-engine tests."""


def fake(schema, name=""):
    t = schema.get("type")
    t = [x for x in t if x != "null"][0] if isinstance(t, list) else t
    if "enum" in schema:
        return schema["enum"][0]
    if t == "object":
        return {k: fake(v, k) for k, v in schema["properties"].items()}
    if t == "array":
        return [fake(schema["items"], name), fake(schema["items"], name)]
    if t == "number":
        return 4.2
    if t == "boolean":
        return True
    return f"{name} sample"
