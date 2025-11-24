import unittest
from openapi_handler import parse_openapi, generate_robot_tests
import json

class TestOpenAPI(unittest.TestCase):
    def setUp(self):
        self.sample_openapi = {
            "openapi": "3.0.0",
            "info": {
                "title": "Sample API",
                "version": "1.0.0"
            },
            "servers": [
                {
                    "url": "https://api.example.com/v1"
                }
            ],
            "paths": {
                "/users": {
                    "get": {
                        "summary": "List users",
                        "responses": {
                            "200": {
                                "description": "OK"
                            }
                        }
                    },
                    "post": {
                        "summary": "Create user",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "name": {"type": "string"}
                                        }
                                    }
                                }
                            }
                        },
                        "responses": {
                            "201": {
                                "description": "Created"
                            }
                        }
                    }
                }
            }
        }
        self.json_content = json.dumps(self.sample_openapi)

    def test_parse_openapi(self):
        # Default: exclude OPTIONS
        endpoints = parse_openapi(self.json_content)
        self.assertEqual(len(endpoints), 2)
        
        get_endpoint = next(e for e in endpoints if e['method'] == 'GET')
        self.assertEqual(get_endpoint['path'], '/users')
        self.assertEqual(get_endpoint['base_url'], 'https://api.example.com/v1')
        
        post_endpoint = next(e for e in endpoints if e['method'] == 'POST')
        self.assertEqual(post_endpoint['summary'], 'Create user')

    def test_parse_openapi_with_options(self):
        # Add an OPTIONS method to the sample
        sample_with_options = self.sample_openapi.copy()
        sample_with_options['paths']['/users']['options'] = {
            "summary": "Options for users",
            "responses": {"200": {"description": "OK"}}
        }
        json_content = json.dumps(sample_with_options)
        
        # Test exclusion (default)
        endpoints = parse_openapi(json_content, include_options=False)
        self.assertEqual(len(endpoints), 2)
        
        # Test inclusion
        endpoints = parse_openapi(json_content, include_options=True)
        self.assertEqual(len(endpoints), 3)
        self.assertTrue(any(e['method'] == 'OPTIONS' for e in endpoints))

    def test_generate_robot_tests(self):
        endpoints = parse_openapi(self.json_content)
        robot_code = generate_robot_tests(endpoints)
        
        self.assertIn("*** Settings ***", robot_code)
        self.assertIn("Library    RequestsLibrary", robot_code)
        self.assertIn("${BASE_URL}    https://api.example.com/v1", robot_code)
        
        self.assertIn("GET _users - List users", robot_code)
        self.assertIn("GET On Session", robot_code)
        
        self.assertIn("POST _users - Create user", robot_code)
        self.assertIn("POST On Session", robot_code)
        self.assertIn("json=${BODY}", robot_code)
        self.assertIn("Create Dictionary", robot_code)

    def test_resolve_schema(self):
        # Test with a schema containing a ref
        spec = {
            "components": {
                "schemas": {
                    "User": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "integer"},
                            "name": {"type": "string"}
                        }
                    }
                }
            }
        }
        schema = {"$ref": "#/components/schemas/User"}
        from openapi_handler import resolve_schema
        resolved = resolve_schema(schema, spec)
        self.assertEqual(resolved, {"id": 0, "name": "string"})

if __name__ == '__main__':
    unittest.main()
