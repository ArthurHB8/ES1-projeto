from datetime import datetime
from typing import Optional


# «entity» RevisaoBOM: versão da lista de materiais; a demanda guarda a revisão usada (BOM congelada — RN-5)
class RevisaoBOM:
    def __init__(
        self,
        numero: int,
        data_hora: datetime,
        justificativa: str,
        id: Optional[int] = None,
    ):
        self.id = id
        self.numero = numero
        self.data_hora = data_hora
        self.justificativa = justificativa

    def get_numero(self) -> int:
        return self.numero
