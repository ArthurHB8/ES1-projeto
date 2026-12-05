from typing import List, Optional
from src.database.connection import get_connection


class Fornecedor:
    def __init__(self, id: int, razao_social: str, cnpj: str, ativo: bool = True):
        self.id = id
        self.razao_social = razao_social
        self.cnpj = cnpj
        self.ativo = ativo

    @staticmethod
    def listar_ativos() -> List["Fornecedor"]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM fornecedor WHERE ativo = 1 ORDER BY razao_social"
            ).fetchall()
        return [Fornecedor(r["id"], r["razao_social"], r["cnpj"], bool(r["ativo"])) for r in rows]

    @staticmethod
    def buscar_por_id(id: int) -> Optional["Fornecedor"]:
        with get_connection() as conn:
            r = conn.execute("SELECT * FROM fornecedor WHERE id = ?", (id,)).fetchone()
        return Fornecedor(r["id"], r["razao_social"], r["cnpj"], bool(r["ativo"])) if r else None