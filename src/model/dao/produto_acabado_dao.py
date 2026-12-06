from datetime import date
from typing import List

from src.database.connection import get_connection
from src.model.entities.peca import Peca
from src.model.entities.produto_acabado import ProdutoAcabado
from src.model.status_produto import StatusProduto


# «dao» (Data Access Object): isola todo SQL de ProdutoAcabado fora da entidade e da View
class ProdutoAcabadoDAO:
    @staticmethod
    def _construir(row) -> ProdutoAcabado:
        peca = Peca(
            id=row["peca_id"],
            codigo=row["peca_codigo"],
            descricao=row["peca_descricao"],
            categoria=row["peca_categoria"],
            unidade=row["peca_unidade"],
            estoque_minimo=row["peca_estoque_minimo"],
        )
        return ProdutoAcabado(
            id=row["id"],
            identificador_interno=row["identificador_interno"],
            data_montagem=date.fromisoformat(row["data_montagem"]),
            status=StatusProduto(row["status"]),
            numero_serie=row["numero_serie"],
            peca=peca,
        )

    # operação 1 do diagrama de sequência: lista máquinas disponíveis ("Aguardando expedição")
    def listar_por_status(self, status: StatusProduto) -> List[ProdutoAcabado]:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT pa.id, pa.identificador_interno, pa.data_montagem, pa.status, pa.numero_serie,
                       p.id AS peca_id, p.codigo AS peca_codigo, p.descricao AS peca_descricao,
                       p.categoria AS peca_categoria, p.unidade AS peca_unidade,
                       p.estoque_minimo AS peca_estoque_minimo
                FROM produto_acabado pa
                JOIN peca p ON p.id = pa.peca_id
                WHERE pa.status = ?
                ORDER BY pa.id
                """,
                (status.value,),
            ).fetchall()
        return [self._construir(r) for r in rows]

    # operação 2 do diagrama de sequência: busca no banco apenas as máquinas selecionadas pelo usuário
    def buscar_por_ids(self, ids: List[int]) -> List[ProdutoAcabado]:
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with get_connection() as conn:
            rows = conn.execute(
                f"""
                SELECT pa.id, pa.identificador_interno, pa.data_montagem, pa.status, pa.numero_serie,
                       p.id AS peca_id, p.codigo AS peca_codigo, p.descricao AS peca_descricao,
                       p.categoria AS peca_categoria, p.unidade AS peca_unidade,
                       p.estoque_minimo AS peca_estoque_minimo
                FROM produto_acabado pa
                JOIN peca p ON p.id = pa.peca_id
                WHERE pa.id IN ({placeholders})
                ORDER BY pa.id
                """,
                tuple(ids),
            ).fetchall()
        return [self._construir(r) for r in rows]
