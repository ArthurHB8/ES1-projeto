from contextlib import closing

from src.database.connection import get_connection
from src.model.entities.demanda import Demanda


# «dao» DemandaDAO: grava a demanda registrada no UC02
class DemandaDAO:
    # RN-5: demanda e itens numa transação só — ou grava a relação inteira, ou nada (rollback automático do "with conn")
    def inserir(self, demanda: Demanda) -> None:
        with closing(get_connection()) as conn:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO demanda
                        (quantidade_estacoes, data_hora, mes_ano, status, revisao_bom_id, usuario_id, observacoes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        demanda.quantidade_estacoes,
                        demanda.data_hora.isoformat(timespec="seconds"),
                        demanda.mes_ano,
                        demanda.status.value,
                        demanda.get_revisao_bom().id,
                        demanda.usuario.id,
                        demanda.observacoes,
                    ),
                )
                novo_id = cursor.lastrowid
                conn.executemany(
                    "INSERT INTO item_demanda (demanda_id, peca_id, quantidade_necessaria) VALUES (?, ?, ?)",
                    [
                        (novo_id, item.get_peca().id, item.get_quantidade_necessaria())
                        for item in demanda.get_itens()
                    ],
                )
        # só recebe o id depois do commit: se a transação falhar, a demanda continua "não salva"
        demanda.id = novo_id
