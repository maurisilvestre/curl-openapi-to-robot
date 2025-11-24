from converter import curl_to_robot

def test_simple_get():
    curl = "curl https://api.example.com/users"
    print(f"--- Testing: {curl} ---")
    result = curl_to_robot(curl)
    print(result)
    assert "*** Variables ***" in result
    assert "${BASE_URL}    https://api.example.com" in result
    assert "${ENDPOINT}    /users" in result

def test_post_json():
    curl = "curl -X POST https://api.example.com/users -H 'Content-Type: application/json' -d '{\"name\": \"John\", \"age\": 30}'"
    print(f"\n--- Testing: {curl} ---")
    result = curl_to_robot(curl)
    print(result)
    assert "*** Variables ***" in result
    assert "&{HEADERS}" in result
    assert "Content-Type=application/json" in result
    assert "&{BODY}" in result
    assert "name=John" in result
    assert "age=30" in result
    assert "json=${BODY}" in result

def test_post_raw_string():
    curl = "curl -X POST https://api.example.com/data -d 'raw data'"
    print(f"\n--- Testing: {curl} ---")
    result = curl_to_robot(curl)
    print(result)
    assert "${BODY}    raw data" in result
    assert "data=${BODY}" in result

if __name__ == "__main__":
    try:
        test_simple_get()
        test_post_json()
        test_post_raw_string()
        print("\nAll tests passed!")
    except AssertionError as e:
        print(f"\nTest failed: {e}")
    except Exception as e:
        print(f"\nAn error occurred: {e}")
