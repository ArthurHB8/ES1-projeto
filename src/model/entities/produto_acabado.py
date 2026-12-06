from datetime import date
from typing import Optional

from src.model.entities.peca import Peca
from src.model.exceptions import ProdutoJaExpedidoException
from src.model.status_produto import StatusProduto


# «entity» pura (zero SQL): representa uma estação RB-03 pronta no galpão, anônima até expedir
class ProdutoAcabado:
    def __init__(
        self,
        identificador_interno: str,
        data_montagem: date,
        peca: Peca,
        status: StatusProduto = StatusProduto.AGUARDANDO_EXPEDICAO,
        numero_serie: Optional[str] = None,
        id: Optional[int] = None,
    ):
        self.id = id
        self.identificador_interno = identificador_interno
        self.data_montagem = data_montagem
        self.status = status
        self.numero_serie = numero_serie
        self.peca = peca

    # autochamada do diagrama de sequência: pergunta de domínio antes de carimbar a máquina
    def esta_aguardando_expedicao(self) -> bool:
        return self.status == StatusProduto.AGUARDANDO_EXPEDICAO

    # Information Expert: a própria máquina valida seu status, recebe o serial único e vira EXPEDIDO (RN-3 / RN-4)
    def expedir(self, numero_serie: str) -> None:
        if not self.esta_aguardando_expedicao():
            raise ProdutoJaExpedidoException([self])
        self.numero_serie = numero_serie
        self.status = StatusProduto.EXPEDIDO
