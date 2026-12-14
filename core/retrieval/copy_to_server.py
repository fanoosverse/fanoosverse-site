from qdrant_client import QdrantClient, models
from retrieval.service import create_payload_indexes

src = QdrantClient(path="./qdrant_local")
dst = QdrantClient(url="http://localhost:6333")
dst.create_collection(
    "jobs",
    vectors_config={"dense": models.VectorParams(size=768, distance=models.Distance.COSINE)},
    sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)})
points, _ = src.scroll("jobs", limit=1000, with_payload=True, with_vectors=True)
dst.upsert("jobs", points=[
    models.PointStruct(id=p.id, vector=p.vector, payload=p.payload) for p in points])
create_payload_indexes(dst)
print("copied:", dst.count("jobs").count)