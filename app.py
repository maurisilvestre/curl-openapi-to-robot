import streamlit as st
from converter import curl_to_robot
from openapi_handler import parse_openapi, generate_robot_tests
import json

st.set_page_config(page_title="cURL/OpenAPI to Robot Framework Converter", layout="wide")

st.title("cURL/OpenAPI to Robot Framework Converter")

tab1, tab2 = st.tabs(["cURL", "OpenAPI"])

with tab1:
    st.markdown("Paste your cURL command below to generate a Robot Framework test case.")
    
    # Input area
    curl_input = st.text_area("cURL Command", height=150, placeholder="curl -X POST https://api.example.com/data -d '{\"key\":\"value\"}'")
    
    if st.button("Convert cURL"):
        if curl_input:
            with st.spinner("Converting..."):
                robot_code = curl_to_robot(curl_input)
                
                if robot_code.startswith("Error"):
                    st.error(robot_code)
                else:
                    st.subheader("Generated Robot Framework Code")
                    st.code(robot_code, language="robotframework")
        else:
            st.warning("Please enter a cURL command.")

with tab2:
    st.markdown("Upload or paste an OpenAPI (Swagger) JSON file to generate tests.")
    
    uploaded_file = st.file_uploader("Upload OpenAPI JSON", type=["json"])
    json_input = st.text_area("Or paste JSON content here", height=150)
    
    include_options = st.checkbox("Include OPTIONS methods", value=False)
    
    if 'endpoints' not in st.session_state:
        st.session_state.endpoints = []
        
    if st.button("Parse OpenAPI"):
        content = None
        if uploaded_file is not None:
            content = uploaded_file.getvalue().decode("utf-8")
        elif json_input:
            content = json_input
            
        if content:
            with st.spinner("Parsing..."):
                result = parse_openapi(content, include_options=include_options)
                if isinstance(result, list):
                    st.session_state.endpoints = result
                    st.success(f"Found {len(result)} endpoints.")
                else:
                    st.error(result)
        else:
            st.warning("Please upload a file or paste JSON content.")
            
    if st.session_state.endpoints:
        st.subheader("Select Endpoints")
        
        # Create a list of labels for the multiselect
        endpoint_labels = [f"{e['method']} {e['path']} - {e['summary']}" for e in st.session_state.endpoints]
        
        selected_indices = []
        
        # Use a multiselect for better UX with many endpoints
        selected_labels = st.multiselect(
            "Choose endpoints to generate tests for:",
            options=endpoint_labels,
            default=endpoint_labels # Select all by default? Maybe too many. Let's select none or all.
        )
        
        if st.button("Generate Tests"):
            if selected_labels:
                # Map back labels to endpoints
                selected_endpoints = [e for e in st.session_state.endpoints if f"{e['method']} {e['path']} - {e['summary']}" in selected_labels]
                
                robot_code = generate_robot_tests(selected_endpoints)
                st.subheader("Generated Robot Framework Code")
                st.code(robot_code, language="robotframework")
            else:
                st.warning("Please select at least one endpoint.")

st.markdown("---")
st.markdown("Built with ❤️ using Streamlit and uncurl.")
