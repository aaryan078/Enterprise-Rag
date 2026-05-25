from dotenv import load_dotenv
import os

# Must be set BEFORE importing huggingface_hub to disable SSL verification
os.environ['REQUESTS_CA_BUNDLE'] = ''
os.environ['CURL_CA_BUNDLE'] = ''

import warnings
warnings.filterwarnings('ignore')

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Monkey-patch requests to disable SSL verification
import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.ssl_ import create_urllib3_context

_original_send = requests.Session.send

def _patched_send(self, request, **kwargs):
    kwargs['verify'] = False
    return _original_send(self, request, **kwargs)

requests.Session.send = _patched_send

from huggingface_hub import InferenceClient

load_dotenv()

hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")

# Initialize HuggingFace Inference Client with nomic-embed-text-v1
client = InferenceClient(
    model="nomic-ai/nomic-embed-text-v1",
    token=hf_token,
)


def generate_embeddings(chunks):
    """
    Generate semantic embeddings using nomic-embed-text-v1 from HuggingFace
    Returns 768-dimensional vectors for each chunk
    
    This model excels at semantic search and handles synonyms, similar concepts
    """
    try:
        if not chunks:
            return []
        
        embeddings = []
        for chunk in chunks:
            try:
                # Use feature_extraction to get semantic embeddings
                embedding = client.feature_extraction(chunk)
                
                # Convert to list if needed
                if hasattr(embedding, 'tolist'):
                    embeddings.append(embedding.tolist())
                else:
                    embeddings.append(list(embedding))
                    
            except Exception as e:
                print(f"Error embedding chunk: {e}")
                # Return zero vector on error to keep structure intact
                embeddings.append([0.0] * 768)
        
        return embeddings
    except Exception as e:
        print(f"Error generating embeddings: {e}")
        raise


def encode_query(query: str):
    """
    Encode a single query for semantic search
    Returns a 768-dimensional vector
    """
    try:
        embedding = client.feature_extraction(query)
        
        if hasattr(embedding, 'tolist'):
            return embedding.tolist()
        else:
            return list(embedding)
            
    except Exception as e:
        print(f"Error encoding query: {e}")
        # Return zero vector on error
        return [0.0] * 768