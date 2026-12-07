import sqlite3
from typing import TYPE_CHECKING, Dict, List, Optional
from src.database.connection import get_connection
from src.model.categoria_peca import CategoriaPeca

if TYPE_CHECKING:
    from src.model.entities.composicao_bom import ComposicaoBOM


class Peca:
    def __init__(
        self,
        id: int,
        codigo: str,
        descricao: str,
        categoria: str,
        unidade: str,
        estoque_minimo: float = 0.0,
        ativa: bool = True,
        componentes: Optional[List["ComposicaoBOM"]] = None,
    ):
        self.id = id
        self.codigo = codigo
        self.descricao = descricao
        self.categoria = categoria
        self.unidade = unidade
        self.estoque_minimo = estoque_minimo
        self.ativa = ativa
        # UC02: estrutura da BOM — vínculos "esta peça leva N unidades de cada componente"
        self.componentes: List["ComposicaoBOM"] = componentes if componentes is not None else []

    # Peca é chave do Map<Peca, Double> da explosão: duas instâncias com o mesmo código são a mesma peça
    def __eq__(self, other: object) -> bool:
        return isinstance(other, Peca) and self.codigo == other.codigo

    def __hash__(self) -> int:
        return hash(self.codigo)

    # --- UC02: explosão da BOM (Information Expert — a Peca conhece a própria estrutura) ---

    def get_codigo(self) -> str:
        return self.codigo

    def get_categoria(self) -> CategoriaPeca:
        return CategoriaPeca(self.categoria)

    def is_ativa(self) -> bool:
        return self.ativa

    # subconjunto (ou a própria estação): categoria A, montada a partir de outras peças (RNG-2)
    def is_montada(self) -> bool:
        return self.get_categoria() == CategoriaPeca.A

    # RN-3: quantidade de cada peça em todos os níveis, multiplicada pelo fator (quantidade de estações)
    def explodir(self, fator: float) -> Dict["Peca", float]:
        necessidades: Dict[Peca, float] = {}
        self._explodir_em(fator, necessidades)
        return necessidades

    # recursivo: desce em cada subconjunto ativo; uma peça inativa fica fora junto com a sua subárvore (RN-3)
    def _explodir_em(self, fator: float, necessidades: Dict["Peca", float]) -> None:
        for c in self.componentes:
            if c.get_componente().is_ativa():
                qtd = fator * c.get_quantidade_por_unidade()
                self._acumular(necessidades, c.get_componente(), qtd)
                if c.get_componente().is_montada():
                    c.get_componente()._explodir_em(qtd, necessidades)

    # soma as peças que aparecem em mais de um subconjunto (RN-3)
    def _acumular(self, necessidades: Dict["Peca", float], peca: "Peca", quantidade: float) -> None:
        necessidades[peca] = necessidades.get(peca, 0.0) + quantidade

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