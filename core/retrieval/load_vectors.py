"""Load the embedding service output (vectors.jsonl) into Qdrant, adding the
sparse vector that lexical search needs and the payload indexes.
Collection layout: `structured` + `text` (dense, cosine) and `sparse` (BM25).
Run from core/:
    python -m retrieval.load_vectors out/vectors.jsonl          
                  # ./qdrant_local
    python -m retrieval.load_vectors out/vectors.jsonl --url http://localhost:6333
An existing collection is kept; pass --recreate to delete and rebuild it."""

import argparse
import json 
from qdrant_client import QdrantClient, models
from .lexical import avg_doc_len, doc_sparse, document_text
from .service import create_payload_indexes
 
def read_records(path: str) -> list[dict]:
    by_id = {}  # several lines for one point_id: the last one wins
    for line in open(path, encoding="utf-8"):
        if line.strip():
            record = json.loads(line)
            by_id[record["point_id"]] = record
    return list(by_id.values())
 
def load(client: QdrantClient, path: str, collection: str = "jobs",
         recreate: bool = False) -> int:
    records = read_records(path)
    if not records:
        raise SystemExit("no records in " + path)
    names = list(records[0]["vectors"])  # e.g. ["structured", "text"]
    size = len(records[0]["vectors"][names[0]])
    texts = [document_text(r["payload"]) for r in records]
    avgdl = avg_doc_len(texts)
    if client.collection_exists(collection):
        if not recreate:
            raise SystemExit(
                f"collection '{collection}' already exists; use --recreate to delete and rebuild it")
        client.delete_collection(collection)
    client.create_collection(
        collection,
        vectors_config={
            name: models.VectorParams(size=size, distance=models.Distance.COSINE, on_disk=True)
            for name in names},
        sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)})
    client.upsert(collection, points=[
        models.PointStruct(
            id=r["point_id"],
            vector={**r["vectors"], "sparse": doc_sparse(t, avgdl)},
            payload=r["payload"])
        for r, t in zip(records, texts)])
    create_payload_indexes(client, collection)
    return len(records)
 
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--url")
    parser.add_argument("--db", default="./qdrant_local")
    parser.add_argument("--collection", default="jobs")
    parser.add_argument("--recreate", action="store_true",
                        help="delete the existing collection first")
    args = parser.parse_args()
    client = QdrantClient(url=args.url) if args.url else QdrantClient(path=args.db)
    print("loaded:", load(client, args.file, args.collection, args.recreate))
 
if __name__ == "__main__":
    main()