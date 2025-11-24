import uncurl
import json
from io import StringIO
import contextlib

import shlex

def sanitize_curl(curl_command):
    import re
    try:
        tokens = shlex.split(curl_command)
    except ValueError:
        # If shlex fails (e.g. unclosed quotes), uncurl might fall back to simple splitting.
        # We should still try to replace known flags using regex so uncurl has a better chance.
        # Replace --header with -H, --request with -X, etc.
        # Use simple regex that looks for space-surrounded flags
        command = curl_command
        command = re.sub(r'(^|\s)--header(\s)', r'\1-H\2', command)
        command = re.sub(r'(^|\s)--request(\s)', r'\1-X\2', command)
        command = re.sub(r'(^|\s)--data(\s)', r'\1-d\2', command)
        command = re.sub(r'(^|\s)--data-raw(\s)', r'\1-d\2', command)
        command = re.sub(r'(^|\s)--data-ascii(\s)', r'\1-d\2', command)
        command = re.sub(r'(^|\s)--user(\s)', r'\1-u\2', command) 
        
        return command
        
    new_tokens = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        clean_token = token.strip()
        
        if not clean_token:
            # Skip whitespace-only tokens (e.g. newlines from shlex)
            i += 1
            continue
        
        # Skip flags that don't take arguments and are unsupported/unnecessary
        if clean_token in ['--location', '-L', '--compressed']:
            i += 1
            continue
            
        # Map long flags to short flags
        if clean_token == '--request':
            new_tokens.append('-X')
            i += 1
            continue
            
        if clean_token == '--header':
            new_tokens.append('-H')
            i += 1
            continue
            
        if clean_token in ['--data', '--data-raw', '--data-ascii']:
            new_tokens.append('-d')
            i += 1
            continue
            
        if clean_token == '--user':
            # --user is supported by uncurl? Usage says [--user USER].
            # If so, keep it.
            new_tokens.append(token) # Keep original token just in case, or clean_token? 
            # Actually, if we strip it, we might lose the newline if we reconstruct.
            # But shlex.join will handle spacing.
            # Let's append the clean token if we are keeping it as a flag?
            # Actually, for --user we just keep it.
            new_tokens.append(clean_token)
            i += 1
            continue

        if clean_token == '--url':
            # Remove --url flag, keep the value as positional
            i += 1
            continue
            
        new_tokens.append(token) # Keep original token for values to preserve formatting if needed?
        # But wait, if token was "\n--header", we replaced it.
        # If token is a value "some value", strip might be bad?
        # shlex tokens usually don't have surrounding whitespace unless it was part of the token (quoted).
        # But here shlex produced "\n--header" because of the backslash newline handling in the input string?
        # If I have "value", strip is fine.
        # If I have " val ue ", strip is bad?
        # shlex.split should handle quotes.
        # If I have ' val ue ', token is " val ue ". Strip removes leading/trailing spaces INSIDE the quotes?
        # Yes, token.strip() on " val ue " becomes "val ue".
        # WAIT. shlex tokens are the VALUES.
        # If the user input was: curl ... " val ue "
        # token is: val ue
        # If I strip it, I change the data.
        # So I should ONLY strip for the CHECK, but append the original token if it's NOT a flag?
        # But if it IS a flag like "\n--header", I want to append "-H".
        # So:
        # check clean_token.
        # if match, append replacement.
        # if no match, append ORIGINAL token.
        
        i += 1
        
    return shlex.join(new_tokens)

def curl_to_robot(curl_command):
    try:
        # Sanitize the command first
        curl_command = sanitize_curl(curl_command)
        
        # uncurl.parse_context returns an object with attributes like url, method, headers, data, etc.
        # Capture stderr to avoid printing usage to console and to get the error message
        stderr_capture = StringIO()
        with contextlib.redirect_stderr(stderr_capture):
            try:
                context = uncurl.parse_context(curl_command)
            except SystemExit:
                return f"Error parsing cURL: {stderr_capture.getvalue()}"
        
        url = context.url
        method = context.method.upper()
        headers = context.headers
        data = context.data
        cookies = context.cookies
        
        # Split URL into Base URL and Endpoint
        from urllib.parse import urlparse
        parsed_url = urlparse(url)
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
        endpoint = parsed_url.path
        if parsed_url.query:
            endpoint += f"?{parsed_url.query}"

        robot_code = "*** Settings ***\n"
        robot_code += "Library    RequestsLibrary\n\n"
        
        robot_code += "*** Variables ***\n"
        robot_code += f"${{BASE_URL}}    {base_url}\n"
        robot_code += f"${{ENDPOINT}}    {endpoint}\n"
        
        # Handle Headers
        header_vars = {}
        if headers:
            robot_code += "&{HEADERS}    "
            first = True
            for k, v in headers.items():
                if not first:
                    robot_code += "    "
                robot_code += f"{k}={v}"
                first = False
            robot_code += "\n"

        # Handle Data
        data_var_name = None
        if data:
            if isinstance(data, str):
                try:
                    # Try to pretty print JSON
                    json_data = json.loads(data)
                    robot_code += "&{BODY}    "
                    first = True
                    for k, v in json_data.items():
                        if not first:
                            robot_code += "    "
                        # Handle values that might need quoting or are complex
                        # For simplicity in this variable format, we might stick to simple key=value
                        # But if value has spaces, it needs care. 
                        # Let's just use the string representation for now if it's simple, 
                        # or maybe just keep it as a JSON string variable if it's complex.
                        # Actually, &{BODY} implies a dictionary.
                        robot_code += f"{k}={v}" 
                        first = False
                    robot_code += "\n"
                    data_var_name = "${BODY}"
                except json.JSONDecodeError:
                    # Raw string
                    robot_code += f"${{BODY}}    {data}\n"
                    data_var_name = "${BODY}"
            else:
                 # It might be already a dict if uncurl parsed it so
                 pass

        robot_code += "\n*** Test Cases ***\n"
        robot_code += "Generated Test Case\n"
        robot_code += "    [Documentation]    Test case generated from cURL\n"
        robot_code += "    Create Session    mysession    ${BASE_URL}    verify=True\n"
        
        # Prepare arguments for the request
        args = []
        if headers:
            args.append("headers=${HEADERS}")
        
        if data_var_name:
            # Check if we created a dictionary or a string
            # If we created &{BODY}, we pass json=${BODY} (RequestsLibrary handles dict as json)
            # or data=${BODY}
            # If it was JSON, we likely want json=${BODY}
            if "&{BODY}" in robot_code:
                 args.append("json=${BODY}")
            else:
                 args.append("data=${BODY}")

        robot_code += f"    ${{response}}=    {method} On Session    mysession    ${{ENDPOINT}}"
        for arg in args:
            robot_code += f"    {arg}"
        robot_code += "\n"
        
        robot_code += "    Status Should Be    200    ${response}\n"
        robot_code += "    Log    ${response.content}\n"
        
        return robot_code

    except Exception as e:
        return f"Error parsing cURL: {str(e)}"
