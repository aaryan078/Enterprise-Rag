from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)

import uuid

# In-memory mode - no server required, data lives in RAM while server is running
client = QdrantClient(":memory:")

COLLECTION_NAME = "enterprise_rag"


def create_collection():

    collections = client.get_collections().collections

    existing = [c.name for c in collections]

    if COLLECTION_NAME not in existing:

        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=768,   # nomic-embed-text-v1 dimension
                distance=Distance.COSINE
            )
        )


def store_embeddings(chunks, embeddings):

    points = []

    for chunk, embedding in zip(chunks, embeddings):

        points.append(
            PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={
                    "text": chunk
                }
            )
        )

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )