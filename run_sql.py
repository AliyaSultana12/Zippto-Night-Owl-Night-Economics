
from pathlib import Path
import zipfile
import duckdb

ROOT = Path(__file__).parent

ZIP_PATH = ROOT / "data" / "zippto_night_owl_v1.1.zip"
RAW_DIR = ROOT / "data" / "raw"
SQL_FILE = ROOT / "sql" / "answer_queries.sql"

RAW_DIR.mkdir(parents=True, exist_ok=True)

if not ZIP_PATH.exists():
    raise FileNotFoundError(f"Dataset not found: {ZIP_PATH}")

if not SQL_FILE.exists():
    raise FileNotFoundError(f"SQL file not found: {SQL_FILE}")

# Extract original CSV files.
with zipfile.ZipFile(ZIP_PATH) as archive:
    archive.extractall(RAW_DIR)

# Connect to DuckDB.
con = duckdb.connect(database=":memory:")

sql_text = SQL_FILE.read_text(encoding="utf-8")

statements = sql_text.split(";")

query_number = 0

for statement in statements:

    # Remove SQL comments.
    lines = [
        line for line in statement.splitlines()
        if not line.strip().startswith("--")
    ]

    query = "\n".join(lines).strip()

    if not query:
        continue

    try:

        result = con.execute(query)

        if result.description is not None:

            query_number += 1

            print("\n" + "=" * 75)
            print(f"RESULT {query_number}")
            print("=" * 75)

            df = result.fetchdf()

            print(df.to_string(index=False))

    except Exception as error:

        print("\nSQL EXECUTION FAILED")
        print(query[:500])
        print("Error:", error)

        con.close()
        raise

con.close()

print("\nAll SQL statements executed successfully.")
