import os
import httpx
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

# Create HTTP client with SSL verification disabled (Windows development fix)
http_client = httpx.Client(verify=False)

# Initialize Groq client with SSL fix
client = Groq(
    api_key=os.getenv("GROQ_API_KEY"),
    http_client=http_client
)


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
        # Format retrieved documents with search type and score info
        context_parts = []
        for i, chunk in enumerate(retrieved_chunks):
            search_types = ", ".join(chunk.get("search_types", ["unknown"]))
            combined_score = chunk.get("combined_score", 0)
            semantic_score = chunk.get("semantic_score", 0)
            keyword_score = chunk.get("keyword_score", 0)
            
            part = f"""Document {i+1}:
Score: {combined_score:.2f} (Semantic: {semantic_score:.2f}, Keyword: {keyword_score:.2f})
Search Type: {search_types}
Content:
{chunk['text']}
---"""
            context_parts.append(part)
        
        context = "\n\n".join(context_parts)

        prompt = f"""You are an enterprise AI assistant that helps answer questions based on provided documents.

IMPORTANT RULES:
1. Answer ONLY from the provided context
2. If the answer is not found in the context, clearly state: "I could not find relevant information in the provided documents"
3. Cite which document(s) you're using for your answer
4. Be concise and accurate

Context:
{context}

User Question:
{query}

Answer:"""

        response = client.chat.completions.create(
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