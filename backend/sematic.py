
import urllib.parse
import pandas as pd
import re
import json
import subprocess
import chromadb

from pathlib import Path
from sqlalchemy import create_engine, text, inspect
from chromadb.utils import embedding_functions


# =====================================================
# 1. POSTGRESQL CONNECTION
# =====================================================

DB_HOST = "localhost"
DB_NAME = "argo_data3"
DB_USER = "postgres"
DB_PASSWORD = "YOUR_NEW_PASSWORD"  # Enter your new PostgreSQL password
DB_PORT = "5432"

encoded_password = urllib.parse.quote_plus(DB_PASSWORD)

connection_string = (
    f"postgresql+psycopg2://{DB_USER}:{encoded_password}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(
    connection_string,
    pool_pre_ping=True
)


# =====================================================
# 2. OLLAMA CONFIGURATION
# =====================================================

OLLAMA_MODEL = "phi3"


# =====================================================
# 3. CHROMADB CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent
CHROMA_PATH = BASE_DIR / "chroma_store"

client = chromadb.PersistentClient(
    path=str(CHROMA_PATH)
)

embedding_fn = embedding_functions.DefaultEmbeddingFunction()

collection = client.get_or_create_collection(
    name="argo_metadata",
    embedding_function=embedding_fn,
    metadata={"hnsw:space": "cosine"}
)


# =====================================================
# 4. DATABASE TABLE INFORMATION
# =====================================================

def get_table_columns(table_name):
    """
    Returns the column names of a PostgreSQL table.
    """

    inspector = inspect(engine)

    if not inspector.has_table(table_name):
        raise Exception(
            f"Table '{table_name}' does not exist in database '{DB_NAME}'."
        )

    return [
        column["name"]
        for column in inspector.get_columns(table_name)
    ]


# =====================================================
# 5. INDEX ARGO METADATA INTO CHROMADB
# =====================================================

def index_argo_metadata():
    """
    Reads ARGO metadata from PostgreSQL
    and stores it in ChromaDB for semantic search.
    """

    try:
        columns = get_table_columns("argo_metadata")

        if "metadata_id" not in columns:
            raise Exception(
                "metadata_id column is missing from argo_metadata."
            )

        df = pd.read_sql(
            text('SELECT * FROM "argo_metadata"'),
            engine
        )

        if df.empty:
            print("No ARGO metadata records found.")
            return

        documents = []
        ids = []
        metadatas = []

        for _, row in df.iterrows():

            metadata_id = row["metadata_id"]

            if pd.isna(metadata_id):
                continue

            document = " ".join(
                f"{column}: {value}"
                for column, value in row.items()
                if pd.notna(value)
            )

            ids.append(str(metadata_id))
            documents.append(document)

            # ChromaDB metadata values must be scalar values.
            metadatas.append({
                "metadata_id": str(metadata_id)
            })

        # Batch insertion
        batch_size = 500

        for start in range(0, len(ids), batch_size):

            end = start + batch_size

            collection.upsert(
                ids=ids[start:end],
                documents=documents[start:end],
                metadatas=metadatas[start:end]
            )

        print(
            f"Successfully indexed {len(ids)} ARGO metadata records."
        )

    except Exception as e:
        print("Metadata indexing error:", str(e))


# =====================================================
# 6. SEMANTIC SEARCH USING CHROMADB
# =====================================================

def semantic_search(query_text, top_k=2):
    """
    Searches ARGO metadata using natural-language queries.
    """

    try:
        if collection.count() == 0:
            index_argo_metadata()

        if collection.count() == 0:
            return []

        results = collection.query(
            query_texts=[query_text],
            n_results=top_k
        )

        metadata_ids = results.get("ids", [[]])[0]

        return metadata_ids

    except Exception as e:
        print("ChromaDB search error:", str(e))
        return []


# =====================================================
# 7. FETCH ARGO MEASUREMENTS FROM POSTGRESQL
# =====================================================

def fetch_measurements(metadata_id, cycle_number=None):
    """
    Retrieves measurements for a particular ARGO float.
    """

    try:
        columns = get_table_columns("argo_measurements")

        if "metadata_id" not in columns:
            raise Exception(
                "metadata_id column is missing from argo_measurements."
            )

        # Quote actual database column names safely.
        preparer = engine.dialect.identifier_preparer

        selected_columns = ", ".join(
            preparer.quote(column) for column in columns
        )

        sql = (
            f"SELECT {selected_columns} "
            f"FROM {preparer.quote('argo_measurements')} "
            f"WHERE {preparer.quote('metadata_id')} = :metadata_id"
        )

        params = {
            "metadata_id": metadata_id
        }

        if (
            cycle_number is not None
            and "cycle_number" in columns
        ):
            sql += (
                f" AND {preparer.quote('cycle_number')} "
                f"= :cycle_number"
            )

            params["cycle_number"] = cycle_number

        sql += " LIMIT 100"

        df = pd.read_sql(
            text(sql),
            engine,
            params=params
        )

        return df

    except Exception as e:
        print("Measurement retrieval error:", str(e))
        return pd.DataFrame()


# =====================================================
# 8. EXTRACT NUMERIC VALUES
# =====================================================

def get_average(df, possible_columns):
    """
    Finds a matching column and calculates its average.
    """

    column_lookup = {
        column.lower(): column
        for column in df.columns
    }

    for candidate in possible_columns:

        actual_column = column_lookup.get(candidate.lower())

        if actual_column:

            values = pd.to_numeric(
                df[actual_column],
                errors="coerce"
            ).dropna()

            if not values.empty:
                return round(float(values.mean()), 3)

    return None


# =====================================================
# 9. GENERATE ANSWER USING OLLAMA
# =====================================================

def call_ollama(prompt):
    """
    Sends the retrieved ARGO data to Ollama Phi-3.
    """

    try:
        result = subprocess.run(
            ["ollama", "run", OLLAMA_MODEL],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=180
        )

        if result.returncode != 0:
            print("Ollama error:", result.stderr)
            return None

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        print("Ollama request timed out.")
        return None

    except FileNotFoundError:
        print("Ollama is not installed or not available in PATH.")
        return None

    except Exception as e:
        print("Ollama execution error:", str(e))
        return None


# =====================================================
# 10. MAIN ARGO QUESTION ANSWERING FUNCTION
# =====================================================

def ask_argo(query_text, top_k=2):
    """
    Main FloatChat function.

    Workflow:
    1. Receive user question.
    2. Identify metadata ID or cycle number if provided.
    3. Otherwise perform ChromaDB semantic search.
    4. Retrieve ARGO measurements from PostgreSQL.
    5. Generate natural-language answers using Ollama.
    6. Return results to FastAPI.
    """

    try:

        print("\nUser Question:", query_text)

        # ---------------------------------------------
        # Extract metadata ID
        # ---------------------------------------------

        metadata_match = re.search(
            r"(?:metadata[\s_-]*id|float[\s_-]*id)"
            r"\s*(?:is|=|:)?\s*(\d+)",
            query_text,
            re.IGNORECASE
        )

        metadata_id = (
            metadata_match.group(1)
            if metadata_match
            else None
        )

        # ---------------------------------------------
        # Extract cycle number
        # ---------------------------------------------

        cycle_match = re.search(
            r"cycle(?:[\s_-]*number)?"
            r"\s*(?:is|=|:)?\s*(\d+)",
            query_text,
            re.IGNORECASE
        )

        cycle_number = (
            int(cycle_match.group(1))
            if cycle_match
            else None
        )

        # ---------------------------------------------
        # Direct metadata lookup or semantic search
        # ---------------------------------------------

        if metadata_id is not None:

            metadata_ids = [metadata_id]

        else:

            metadata_ids = semantic_search(
                query_text,
                top_k
            )

        if not metadata_ids:

            return [{
                "answer": (
                    "No matching ARGO metadata found. "
                    "Please try another question."
                ),
                "metadata_id": None,
                "column": None,
                "temperature": None,
                "salinity": None,
                "depth": None
            }]

        final_results = []

        # ---------------------------------------------
        # Retrieve measurements for each float
        # ---------------------------------------------

        for current_id in metadata_ids:

            df = fetch_measurements(
                current_id,
                cycle_number
            )

            if df.empty:
                continue

            temperature = get_average(
                df,
                ["temp", "temperature"]
            )

            salinity = get_average(
                df,
                ["psal", "salinity"]
            )

            # Do not treat pressure as depth.
            depth = get_average(
                df,
                ["depth"]
            )

            # -----------------------------------------
            # Convert measurements to JSON
            # -----------------------------------------

            measurement_data = df.head(20).to_dict(
                orient="records"
            )

            measurement_json = json.dumps(
                measurement_data,
                indent=2,
                default=str
            )

            # -----------------------------------------
            # Prepare prompt for Ollama
            # -----------------------------------------

            prompt = f"""
You are FloatChat, an AI assistant specialized
in ARGO oceanographic data analysis.

Answer the user's question using only the
retrieved database information below.

If the data does not contain the answer,
clearly mention that it is unavailable.

Do not invent measurements or values.

USER QUESTION:
{query_text}

ARGO FLOAT ID:
{current_id}

CYCLE NUMBER:
{cycle_number}

AVERAGE TEMPERATURE:
{temperature}

AVERAGE SALINITY:
{salinity}

AVERAGE DEPTH:
{depth}

RETRIEVED MEASUREMENTS:
{measurement_json}

Provide a clear, simple and informative answer.
"""

            # -----------------------------------------
            # Generate AI answer
            # -----------------------------------------

            answer = call_ollama(prompt)

            if not answer:

                answer = (
                    f"Retrieved data for ARGO float {current_id}. "
                    f"Average temperature: {temperature}. "
                    f"Average salinity: {salinity}. "
                    f"Average depth: {depth}."
                )

            # -----------------------------------------
            # Store final result
            # -----------------------------------------

            final_results.append({

                "answer": answer,

                "metadata_id": str(current_id),

                "column": list(df.columns),

                "temperature": temperature,

                "salinity": salinity,

                "depth": depth

            })

        if not final_results:

            return [{
                "answer": (
                    "Matching metadata was found, "
                    "but no measurements were available."
                ),
                "metadata_id": None,
                "column": None,
                "temperature": None,
                "salinity": None,
                "depth": None
            }]

        return final_results

    except Exception as e:

        print("FloatChat error:", str(e))

        return [{
            "answer": f"Error processing ARGO query: {str(e)}",
            "metadata_id": None,
            "column": None,
            "temperature": None,
            "salinity": None,
            "depth": None
        }]


# =====================================================
# 11. TESTING
# =====================================================

if __name__ == "__main__":

    print("===================================")
    print("       FLOATCHAT AI SYSTEM")
    print("===================================")

    # Check PostgreSQL connection
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        print("PostgreSQL connected successfully.")

    except Exception as e:
        print("PostgreSQL connection failed:", str(e))
        raise SystemExit(1)

    # Index metadata if ChromaDB is empty
    if collection.count() == 0:
        index_argo_metadata()

    print("\nFloatChat is ready!")

    while True:

        user_query = input("\nAsk ARGO question: ")

        if user_query.lower() in ["exit", "quit", "stop"]:
            print("Exiting FloatChat...")
            break

        results = ask_argo(user_query)

        for result in results:
            print("\nAnswer:")
            print(result["answer"])
