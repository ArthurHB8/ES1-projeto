from typing import Optional
from src.model.entities.peca import Peca


class ItemPedidoCompra:
    def __init__(self, peca: Peca, quantidade: float, id: Optional[int] = None):
        self.id = id
        self.peca = peca
        self.quantidade = quantidade

    def validar_quantidade(self) -> bool:
        return self.quantidade is not None and self.quantidade > 0