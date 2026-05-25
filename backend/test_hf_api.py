import os
import ssl
import warnings
import urllib3
from urllib.request import ssl_wrap_socket

# BEFORE importing anything else, disable SSL verification
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
os.environ['REQUESTS_CA_BUNDLE'] = ''
os.environ['CURL_CA_BUNDLE'] = ''

# Monkey patch ssl
ssl._create_default_https_context = ssl._create_unverified_context

from dotenv import load_dotenv
from huggingface_hub import InferenceClient
import requests

# Disable SSL verification in requests
requests.packages.urllib3.disable_warnings()
requests.adapters.HTTPAdapter().init_poolmanager(
    ssl_version=ssl.PROTOCOL_TLS,
    cert_reqs=ssl.CERT_NONE,
    ca_certs=None,
    ca_cert_dir=None,
    ssl_context=ssl._create_unverified_context()
)

# Load environment variables
load_dotenv()
print("Environment loaded from .env file")
print(f"HUGGINGFACEHUB_API_TOKEN exists: {'HUGGINGFACEHUB_API_TOKEN' in os.environ}")
print()

# Initialize the Inference Client
model = "BAAI/bge-large-en-v1.5"
api_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")
print(f"Initializing InferenceClient with model: {model}")
client = InferenceClient(api_key=api_token)
print("Client initialized successfully")
print()

# Test feature extraction
text = "Hello world"
print(f"Testing feature extraction with text: '{text}'")
try:
    result = client.feature_extraction(text, model=model)
    print()

    # Print type, shape, and first few values
    print(f"Type of result: {type(result)}")
    print(f"Result shape: {result.shape if hasattr(result, 'shape') else 'N/A'}")
    print(f"Result length: {len(result) if hasattr(result, '__len__') else 'N/A'}")
    print()

    # Print first few values
    if hasattr(result, '__getitem__'):
        print(f"First 5 values of result: {result[:5]}")
    else:
        print(f"Result: {result}")
    print()

    # Try tolist() conversion
    print("Testing embedding.tolist():")
    if hasattr(result, 'tolist'):
        result_list = result.tolist()
        print(f"Type after tolist(): {type(result_list)}")
        print(f"Length of list: {len(result_list) if hasattr(result_list, '__len__') else 'N/A'}")
        print(f"First 5 values as list: {result_list[:5]}")
    else:
        print("Result does not have tolist() method")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
