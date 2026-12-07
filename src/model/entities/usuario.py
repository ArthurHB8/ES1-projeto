from typing import List, Optional
from src.database.connection import get_connection
from src.model.perfil import Perfil


class Usuario:
    def __init__(self, id: int, nome: str, perfil: str, login: str = ""):
        self.id = id
        self.nome = nome
        self.perfil = perfil
        self.login = login

    def is_compras(self) -> bool:
        return self.perfil == "COMPRAS"

    # filtro de rota do UC02 / RNG-1 (só Engenharia gera e registra demanda)
    def is_engenharia(self) -> bool:
        return self.perfil == Perfil.ENGENHARIA

    # checagem da pré-condição PC-1 do UC08 / RNG-1 (só perfil Produção expede estação)
    def is_producao(self) -> bool:
        return self.perfil == "PRODUCAO"

    @staticmethod
    def buscar_por_id(id: int) -> Optional["Usuario"]:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM usuario WHERE id = ?", (id,)).fetchone()
        return Usuario(row["id"], row["nome"], Perfil(row["perfil"]), row["login"]) if row else None

    @staticmethod
    def listar_todos() -> List["Usuario"]:
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM usuario ORDER BY id").fetchall()
        return [Usuario(r["id"], r["nome"], Perfil(r["perfil"]), r["login"]) for r in rows]
