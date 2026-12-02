import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # Caminho absoluto do diretório raiz do projeto
DB_PATH = RAIZ / "data" / "erp.db"  # Caminho absoluto
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"  # Caminho absoluto do arquivo schema.sql

def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def criar_tabelas() -> None:
    conn = get_connection()
    try:
        read_schema = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(read_schema)
    finally:
        conn.close()
    
    
