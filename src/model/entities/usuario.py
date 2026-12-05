from typing import Optional
from src.database.connection import get_connection


class Usuario:
    def __init__(self, id: int, nome: str, perfil: str, login: str = ""):
        self.id = id
        self.nome = nome
        self.perfil = perfil
        self.login = login

    def is_compras(self) -> bool:
        return self.perfil == "COMPRAS"

    @staticmethod
    def buscar_por_id(id: int) -> Optional["Usuario"]:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM usuario WHERE id = ?", (id,)).fetchone()
        return Usuario(row["id"], row["nome"], row["perfil"], row["login"]) if row else None