import os
import threading

import httpx
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_client_lock = threading.Lock()
_client = None


def _get_client() -> Groq:
    """Lazily construct the Groq client so a missing GROQ_API_KEY doesn't crash the app at import
    time -- ingestion/retrieval routes don't need an LLM and should keep working without one."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                api_key = os.getenv("GROQ_API_KEY")
                if not api_key:
                    raise RuntimeError("GROQ_API_KEY is not set; cannot generate an answer.")
                _client = Groq(api_key=api_key, http_client=httpx.Client(verify=False))
    return _client


def generate_response(query, retrieved_chunks):
    """
    Generate a response using Groq LLM based on retrieved documents

    Args:
        query: User's original query
        retrieved_chunks: Documents retrieved by hybrid search (semantic + keyword)

    Returns:
        Generated response from Groq
    """
    try:
        # Format retrieved documents with citation and confidence info
        context_parts = []
        for i, chunk in enumerate(retrieved_chunks):
            metadata = chunk.get("metadata", {})
            filename = metadata.get("filename", "unknown")
            page_number = metadata.get("page_number", "?")
            confidence = chunk.get("confidence", 0.0)
            retrieved_via = ", ".join(chunk.get("search_types", ["unknown"]))

            part = f"""Source {i+1}: {filename}, page {page_number}
Confidence: {confidence:.2f} | Retrieved via: {retrieved_via}
Content:
{chunk['text']}
---"""
            context_parts.append(part)

        context = "\n\n".join(context_parts)

        prompt = f"""You are an enterprise AI assistant that helps answer questions based on provided documents.

IMPORTANT RULES:
1. Answer ONLY from the provided context
2. If the answer is not found in the context, clearly state: "I could not find relevant information in the provided documents"
3. Cite sources inline as [filename, page N]
4. Be concise and accurate

Context:
{context}

User Question:
{query}

Answer:"""

        response = _get_client().chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=1024
        )

        return response.choices[0].message.content
    except Exception as e:
        print(f"Error generating response: {e}")
        return f"Error generating response: {str(e)}"