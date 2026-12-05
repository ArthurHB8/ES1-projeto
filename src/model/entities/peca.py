import sqlite3
from typing import List, Optional
from src.database.connection import get_connection


class Peca:
    def __init__(
        self,
        id: int,
        codigo: str,
        descricao: str,
        categoria: str,
        unidade: str,
        estoque_minimo: float = 0.0,
    ):
        self.id = id
        self.codigo = codigo
        self.descricao = descricao
        self.categoria = categoria
        self.unidade = unidade
        self.estoque_minimo = estoque_minimo

    @staticmethod
    def cadastrar(
        codigo: str,
        descricao: str,
        categoria: str,
        unidade: str,
        estoque_minimo: float = 0.0,
    ) -> "Peca":
        codigo_limpo = codigo.strip().upper()
        descricao_limpa = descricao.strip()
        unidade_limpa = unidade.strip().upper()

        if not codigo_limpo or not descricao_limpa or not unidade_limpa:
            raise ValueError("Preencha código, descrição e unidade da nova peça.")
        if categoria not in ("B", "SB"):
            raise ValueError("A categoria para compra deve ser 'B' ou 'SB'.")
        if estoque_minimo < 0:
            raise ValueError("O estoque mínimo não pode ser negativo.")

        try:
            with get_connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO peca (codigo, descricao, categoria, unidade, estoque_minimo, ativa)
                    VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (codigo_limpo, descricao_limpa, categoria, unidade_limpa, estoque_minimo),
                )
                novo_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            raise ValueError(f"Já existe uma peça cadastrada com o código '{codigo_limpo}'.")

        return Peca(novo_id, codigo_limpo, descricao_limpa, categoria, unidade_limpa, estoque_minimo)

    @staticmethod
    def buscar_por_codigo(codigo: str) -> Optional["Peca"]:
        with get_connection() as conn:
            r = conn.execute(
                "SELECT * FROM peca WHERE codigo = ? AND ativa = 1", (codigo,)
            ).fetchone()
        return (
            Peca(r["id"], r["codigo"], r["descricao"], r["categoria"], r["unidade"], r["estoque_minimo"])
            if r
            else None
        )

    @staticmethod
    def listar_pecas_compra_bsb() -> List["Peca"]:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM peca
                WHERE categoria IN ('B', 'SB') AND ativa = 1
                ORDER BY codigo
                """
            ).fetchall()
        return [
            Peca(r["id"], r["codigo"], r["descricao"], r["categoria"], r["unidade"], r["estoque_minimo"])
            for r in rows
        ]