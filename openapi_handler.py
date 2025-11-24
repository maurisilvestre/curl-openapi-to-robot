import json

def resolve_schema(schema, spec):
    """
    Resolves a schema, handling $ref and generating sample data.
    """
    if "$ref" in schema:
        ref_path = schema["$ref"]
        # Assuming #/components/schemas/Name format
        parts = ref_path.split("/")
        if len(parts) >= 4 and parts[0] == "#" and parts[1] == "components" and parts[2] == "schemas":
            schema_name = parts[3]
            resolved = spec.get("components", {}).get("schemas", {}).get(schema_name, {})
            return resolve_schema(resolved, spec)
        return {}
    
    if schema.get("type") == "object":
        properties = schema.get("properties", {})
        sample = {}
        for prop_name, prop_schema in properties.items():
            sample[prop_name] = resolve_schema(prop_schema, spec)
        return sample
    
    if schema.get("type") == "array":
        items_schema = schema.get("items", {})
        return [resolve_schema(items_schema, spec)]
    
    if schema.get("type") == "string":
        if "enum" in schema:
            return schema["enum"][0]
        if schema.get("format") == "uuid":
            return "00000000-0000-0000-0000-000000000000"
        return "string"
    
    if schema.get("type") == "integer":
        return 0
        
    if schema.get("type") == "boolean":
        return True
        
    return None

def parse_openapi(json_content, include_options=False):
    """
    Parses OpenAPI JSON content and returns a list of endpoints.
    Returns a list of dictionaries:
    [
        {
            "method": "GET",
            "path": "/users",
            "summary": "Get all users",
            "description": "...",
            "parameters": [...],
            "body": {...},
            "spec": {...} # Keep reference to full spec for resolution
        },
        ...
    ]
    """
    try:
        if isinstance(json_content, str):
            spec = json.loads(json_content)
        else:
            spec = json_content

        paths = spec.get("paths", {})
        endpoints = []
        
        base_url = spec.get("servers", [{}])[0].get("url", "http://localhost")

        for path, methods in paths.items():
            for method, details in methods.items():
                if method.lower() == 'options' and not include_options:
                    continue
                    
                if method.lower() not in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                    continue
                
                endpoint = {
                    "method": method.upper(),
                    "path": path,
                    "summary": details.get("summary", "No summary"),
                    "description": details.get("description", ""),
                    "parameters": details.get("parameters", []),
                    "body": details.get("requestBody", {}),
                    "base_url": base_url,
                    "spec": spec
                }
                endpoints.append(endpoint)
        
        return endpoints
    except Exception as e:
        return f"Error parsing OpenAPI: {str(e)}"

def generate_robot_tests(selected_endpoints):
    """
    Generates Robot Framework code for the selected endpoints.
    """
    if not selected_endpoints:
        return "No endpoints selected."

    robot_code = "*** Settings ***\n"
    robot_code += "Library    RequestsLibrary\n\n"
    
    first_base_url = selected_endpoints[0].get("base_url", "http://localhost")
    
    robot_code += "*** Variables ***\n"
    robot_code += f"${{BASE_URL}}    {first_base_url}\n\n"
    
    robot_code += "*** Test Cases ***\n"

    for i, endpoint in enumerate(selected_endpoints):
        method = endpoint['method']
        path = endpoint['path']
        summary = endpoint['summary']
        spec = endpoint.get('spec', {})
        
        test_name = f"{method} {path} - {summary}"
        test_name = test_name.replace("/", "_").replace(":", "").replace("{", "").replace("}", "").strip()
        
        robot_code += f"{test_name}\n"
        robot_code += f"    [Documentation]    {summary}\n"
        robot_code += f"    Create Session    session_{i}    ${{BASE_URL}}    verify=True\n"
        
        args = []
        
        # Handle Body
        body = endpoint.get("body", {})
        if body:
            content = body.get("content", {})
            json_content = content.get("application/json", {})
            schema = json_content.get("schema", {})
            
            if schema:
                sample_data = resolve_schema(schema, spec)
                if sample_data:
                    # Format as a dictionary variable or inline JSON
                    # For simplicity, let's use Create Dictionary or just pass as json argument
                    # But Robot's RequestsLibrary json= argument takes a python dict (which Robot handles)
                    # We can represent it as a dictionary in Robot syntax?
                    # Or just dump it as JSON string?
                    # RequestsLibrary `json` arg expects a dictionary.
                    
                    # We will create a dictionary variable for the body
                    robot_code += "    &{BODY}=    Create Dictionary"
                    
                    def flatten_dict(d, prefix=""):
                        items = []
                        for k, v in d.items():
                            if isinstance(v, dict):
                                # Nested dicts are tricky in simple Create Dictionary
                                # We might need to use nested Create Dictionary or just use dot notation if supported?
                                # Or better: use `json` library to Create Dictionary from JSON string?
                                # Let's try to keep it simple for now: only top level.
                                # If nested, we might want to use `Evaluate    json.loads('''...''')`
                                pass
                            else:
                                items.append(f"{k}={v}")
                        return items

                    # If the sample data is complex (nested), `Create Dictionary` key=value isn't enough.
                    # A robust way is to use a variable with the JSON content.
                    import json
                    json_str = json.dumps(sample_data)
                    # Escape ${} if present?
                    
                    # Let's use a simple approach:
                    # &{BODY}    key=value
                    # If nested, this fails.
                    
                    # Alternative:
                    # ${BODY}=    Evaluate    json.loads('''${json_string}''')    json
                    
                    # Let's stick to the user's request context: they showed a nested structure?
                    # "MODEL732f02" has properties.
                    
                    # Let's try to output it as a dictionary if flat, or just use `json` arg with a dict.
                    # For now, let's just dump the JSON string and use it.
                    
                    robot_code += f"    ${{BODY}}=    Evaluate    json.loads('''{json_str}''')    json\n"
                    args.append("json=${BODY}")

        robot_code += f"    ${{response}}=    {method} On Session    session_{i}    {path}"
        for arg in args:
            robot_code += f"    {arg}"
        robot_code += "\n"
        
        robot_code += "    Status Should Be    200    ${response}\n\n"

    return robot_code
