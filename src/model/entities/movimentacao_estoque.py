from datetime import datetime
from typing import Optional

from src.model.entities.peca import Peca
from src.model.entities.usuario import Usuario


# «entity» pura de histórico de estoque: registra a saída do RB-03 na expedição (RN-4)
class MovimentacaoEstoque:
    def __init__(
        self,
        data_hora: datetime,
        tipo: str,
        quantidade: int,
        documento_origem: str,
        peca: Peca,
        usuario: Usuario,
        id: Optional[int] = None,
    ):
        self.id = id
        self.data_hora = data_hora
        self.tipo = tipo
        self.quantidade = quantidade
        self.documento_origem = documento_origem
        self.peca = peca
        self.usuario = usuario
