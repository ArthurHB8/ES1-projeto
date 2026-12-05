from typing import List, Optional
from src.database.connection import get_connection
from src.model.entities.item_pedido_compra import ItemPedidoCompra
from src.model.entities.peca import Peca


class Demanda:
    def __init__(self, id: int, codigo: str, status: str):
        self.id = id
        self.codigo = codigo
        self.status = status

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

    @staticmethod
    def listar_demandas_em_aberto() -> List["Demanda"]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, mes_ano, status FROM demanda WHERE status = 'EM_ABERTO' ORDER BY id"
            ).fetchall()
        return [Demanda(r["id"], f"DEM-{r['id']:03d} ({r['mes_ano']})", r["status"]) for r in rows]

    @staticmethod
    def buscar_por_id(id: int) -> Optional["Demanda"]:
        with get_connection() as conn:
            r = conn.execute(
                "SELECT id, mes_ano, status FROM demanda WHERE id = ?", (id,)
            ).fetchone()
        return Demanda(r["id"], f"DEM-{r['id']:03d} ({r['mes_ano']})", r["status"]) if r else None