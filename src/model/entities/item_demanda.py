from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.model.entities.peca import Peca


# «entity» ItemDemanda: uma linha da relação consolidada (peça + quantidade necessária para o lote)
class ItemDemanda:
    def __init__(self, peca: "Peca", quantidade_necessaria: float):
        self.peca = peca
        self.quantidade_necessaria = quantidade_necessaria

    def get_peca(self) -> "Peca":
        return self.peca

    def get_quantidade_necessaria(self) -> float:
        return self.quantidade_necessaria
