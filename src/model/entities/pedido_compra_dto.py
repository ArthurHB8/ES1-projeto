from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional


@dataclass
class ItemPedidoDTO:
    codigo_peca: str
    quantidade: float


@dataclass
class PedidoCompraDTO:
    id_fornecedor: Optional[int]
    data_prevista_entrega: Optional[date]
    observacoes: str = ""
    id_demanda: Optional[int] = None
    itens: List[ItemPedidoDTO] = field(default_factory=list)