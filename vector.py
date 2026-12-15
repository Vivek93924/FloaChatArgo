# store_metadata_embeddings.py
import pandas as pd
from sqlalchemy import create_engine
import urllib.parse
import chromadb
from chromadb.utils import embedding_functions

# -----------------------------
# PostgreSQL connection
# -----------------------------
DB_HOST = "localhost"
DB_NAME = "argo_data3"
DB_USER = "postgres"
DB_PASSWORD = "Vivek@07"
DB_PORT = "5432"

encoded_password = urllib.parse.quote(DB_PASSWORD)
connection_string = f"postgresql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(connection_string)

# -----------------------------
# ChromaDB setup
# -----------------------------
client = chromadb.PersistentClient(path="chroma_store")
embedding_fn = embedding_functions.DefaultEmbeddingFunction()

# Reset collection to avoid duplicates
try:
    client.delete_collection("argo_metadata")
except:
    pass

collection = client.create_collection(
    name="argo_metadata",
    metadata={"description": "Embeddings for Argo metadata (not measurements)"}
)

# -----------------------------
# Load metadata from PostgreSQL
# -----------------------------
df = pd.read_sql("SELECT * FROM argo_metadata", engine)

# -----------------------------
# Build embeddings per column
# -----------------------------
docs, ids, metadatas = [], [], []

for _, row in df.iterrows():
    for col in df.columns:
        if col == "metadata_id":  # skip PK
            continue
        value = str(row[col]) if pd.notnull(row[col]) else ""
        if value.strip() == "":
            continue
        docs.append(value)
        ids.append(f"{row['metadata_id']}_{col}")
        metadatas.append({
            "metadata_id": int(row["metadata_id"]),
            "column": col,
            "value": value
        })

collection.add(
    documents=docs,
    ids=ids,
    metadatas=metadatas,
    embeddings=embedding_fn(docs)
)

print(f"✅ Inserted {len(docs)} embeddings into ChromaDB for {len(df)} metadata rows")