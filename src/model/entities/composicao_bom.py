from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.model.entities.peca import Peca


# «entity» ComposicaoBOM: um vínculo da BOM — "o item pai leva N unidades deste componente".
# O pai é quem guarda a lista (Peca.componentes), por isso aqui só aparece o componente.
class ComposicaoBOM:
    def __init__(self, componente: "Peca", quantidade_por_unidade: float):
        self.componente = componente
        self.quantidade_por_unidade = quantidade_por_unidade

    def get_componente(self) -> "Peca":
        return self.componente

    def get_quantidade_por_unidade(self) -> float:
        return self.quantidade_por_unidade
