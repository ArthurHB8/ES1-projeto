from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from src.database.connection import get_connection
from src.model.entities.item_demanda import ItemDemanda
from src.model.entities.item_pedido_compra import ItemPedidoCompra
from src.model.entities.peca import Peca
from src.model.exceptions import RegraDeNegocioException
from src.model.status_demanda import StatusDemanda

if TYPE_CHECKING:
    from src.model.entities.revisao_bom import RevisaoBOM
    from src.model.entities.usuario import Usuario


# «entity» Demanda (planejamento do lote do mês). Nasce no UC02 (gerar relação) e é consumida no UC04 (compras).
class Demanda:
    # UC02: «create» Demanda(mesAno, quantidadeEstacoes, revisaoBOM) — já valida a quantidade (E1)
    def __init__(
        self,
        mes_ano: str,
        quantidade_estacoes: int,
        revisao_bom: Optional["RevisaoBOM"],
        id: Optional[int] = None,
    ):
        self._validar_quantidade(quantidade_estacoes)
        self.id = id
        self.mes_ano = mes_ano
        self.quantidade_estacoes = quantidade_estacoes
        self.observacoes: Optional[str] = None
        self.data_hora: Optional[datetime] = None
        self.status: Optional[StatusDemanda] = None
        self.revisao_bom = revisao_bom
        self.usuario: Optional["Usuario"] = None
        self.itens: List[ItemDemanda] = []

    # identificação exibida no UC04 (ex.: "DEM-001 (02/2026)")
    @property
    def codigo(self) -> str:
        numero = f"{self.id:03d}" if self.id is not None else "NOVA"
        return f"DEM-{numero} ({self.mes_ano})"

    # --- UC02: Gerar relação de peças da demanda ---

    # RN-2 / E1: a quantidade de estações deve ser um inteiro maior que zero (bool é int em Python, por isso a exclusão)
    def _validar_quantidade(self, quantidade_estacoes: int) -> None:
        if (
            isinstance(quantidade_estacoes, bool)
            or not isinstance(quantidade_estacoes, int)
            or quantidade_estacoes <= 0
        ):
            raise RegraDeNegocioException(
                "Quantidade inválida: informe um número inteiro de estações maior que zero."
            )

    # RN-3: explode a BOM a partir da raiz e consolida em itens; relação vazia é o E2
    def gerar_relacao(self, raiz: Optional[Peca]) -> None:
        necessidades = (
            raiz.explodir(self.quantidade_estacoes)
            if raiz is not None and self.revisao_bom is not None
            else {}
        )
        # arredonda só para tirar o resíduo de ponto flutuante (ex.: 2,065 m × 10 = 20,650000000000002)
        self.itens = [ItemDemanda(peca, round(quantidade, 6)) for peca, quantidade in necessidades.items()]
        if not self.itens:
            raise RegraDeNegocioException(
                "Não há BOM para calcular a relação: a estação RB-03 não tem componentes ativos. "
                "Cadastre as peças da BOM (UC01) antes de gerar a demanda."
            )

    # RN-5: congela a relação exibida como demanda "Em aberto", com data/hora e usuário
    def registrar(self, observacoes: str, usuario: "Usuario") -> None:
        self.observacoes = observacoes.strip() if observacoes and observacoes.strip() else None
        self.usuario = usuario
        self.data_hora = datetime.now()
        self.status = StatusDemanda.EM_ABERTO

    def get_itens(self) -> List[ItemDemanda]:
        return self.itens

    def get_revisao_bom(self) -> Optional["RevisaoBOM"]:
        return self.revisao_bom

    # --- UC04: Criar pedido de compra a partir da demanda ---

    def buscar_itens_faltantes_compra(self) -> List[ItemPedidoCompra]:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    p.id, p.codigo, p.descricao, p.categoria, p.unidade,
                    (id_item.quantidade_necessaria - id_item.quantidade_comprada) AS faltante
                FROM item_demanda id_item
                JOIN peca p ON p.id = id_item.peca_id
                WHERE id_item.demanda_id = ?
                  AND p.categoria IN ('B', 'SB')
                  AND (id_item.quantidade_necessaria - id_item.quantidade_comprada) > 0
                """,
                (self.id,),
            ).fetchall()

        return [
            ItemPedidoCompra(
                peca=Peca(r["id"], r["codigo"], r["descricao"], r["categoria"], r["unidade"]),
                quantidade=r["faltante"],
            )
            for r in rows
        ]

    def atualizar_pendencia_compra(self, itens: List[ItemPedidoCompra]) -> None:
        with get_connection() as conn:
            for item in itens:
                conn.execute(
                    """
                    UPDATE item_demanda
                    SET quantidade_comprada = quantidade_comprada + ?
                    WHERE demanda_id = ? AND peca_id = ?
                    """,
                    (item.quantidade, self.id, item.peca.id),
                )

    # monta a Demanda a partir de uma linha do banco (o construtor revalida a quantidade, que o CHECK já garante)
    @staticmethod
    def _de_registro(r) -> "Demanda":
        demanda = Demanda(r["mes_ano"], r["quantidade_estacoes"], None, id=r["id"])
        demanda.status = StatusDemanda(r["status"])
        return demanda

    @staticmethod
    def listar_demandas_em_aberto() -> List["Demanda"]:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, mes_ano, quantidade_estacoes, status FROM demanda
                WHERE status = 'EM_ABERTO' ORDER BY id
                """
            ).fetchall()
        return [Demanda._de_registro(r) for r in rows]

    @staticmethod
    def buscar_por_id(id: int) -> Optional["Demanda"]:
        with get_connection() as conn:
            r = conn.execute(
                "SELECT id, mes_ano, quantidade_estacoes, status FROM demanda WHERE id = ?", (id,)
            ).fetchone()
        return Demanda._de_registro(r) if r else None
