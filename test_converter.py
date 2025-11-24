from converter import curl_to_robot

curl_cmd = "curl -X POST https://httpbin.org/post -d '{\"key\":\"value\"}' -H 'Content-Type: application/json'"
print("Input cURL:", curl_cmd)
print("-" * 20)
print(curl_to_robot(curl_cmd))
