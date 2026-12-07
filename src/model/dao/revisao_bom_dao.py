from contextlib import closing
from datetime import datetime
from typing import Optional

from src.database.connection import get_connection
from src.model.entities.revisao_bom import RevisaoBOM


# «dao» RevisaoBOMDAO: isola o SQL da revisão da BOM
class RevisaoBOMDAO:
    # RN-3: a relação usa a revisão vigente, que é a de maior número
    def buscar_vigente(self) -> Optional[RevisaoBOM]:
        with closing(get_connection()) as conn:
            r = conn.execute(
                """
                SELECT id, numero, data_hora, justificativa
                FROM revisao_bom
                ORDER BY numero DESC
                LIMIT 1
                """
            ).fetchone()
        if r is None:
            return None
        return RevisaoBOM(
            numero=r["numero"],
            data_hora=datetime.fromisoformat(r["data_hora"]),
            justificativa=r["justificativa"],
            id=r["id"],
        )
