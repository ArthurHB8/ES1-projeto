from typing import Optional

from src.model.dao.demanda_dao import DemandaDAO
from src.model.dao.peca_dao import PecaDAO
from src.model.dao.revisao_bom_dao import RevisaoBOMDAO
from src.model.entities.demanda import Demanda
from src.model.entities.usuario import Usuario
from src.model.exceptions import RegraDeNegocioException


# «controller» (GRASP Controlador) do UC02: recebe os eventos da View e coordena Entidades e DAOs (sem SQL)
class GerarDemandaController:
    def __init__(
        self,
        usuario_logado: Usuario,
        revisao_bom_dao: Optional[RevisaoBOMDAO] = None,
        peca_dao: Optional[PecaDAO] = None,
        demanda_dao: Optional[DemandaDAO] = None,
    ):
        self.usuario_logado = usuario_logado
        self.revisao_bom_dao = revisao_bom_dao or RevisaoBOMDAO()
        self.peca_dao = peca_dao or PecaDAO()
        self.demanda_dao = demanda_dao or DemandaDAO()
        # guarda a relação calculada entre as duas operações de sistema: o que é salvo é exatamente o que foi exibido
        self.demanda_gerada: Optional[Demanda] = None

    # Operação de sistema 1 (DSS: gerarRelacao). Lança RegraDeNegocioException em E1 (quantidade) e E2 (BOM vazia).
    # A2 (ajustar quantidade): uma nova chamada substitui a relação anterior.
    def gerar_relacao(self, mes_ano: str, quantidade_estacoes: int) -> Demanda:
        revisao = self.revisao_bom_dao.buscar_vigente()
        raiz = self.peca_dao.buscar_raiz()
        demanda = Demanda(mes_ano, quantidade_estacoes, revisao)  # «create» + validarQuantidade (E1)
        demanda.gerar_relacao(raiz)  # explosão da BOM + E2
        self.demanda_gerada = demanda
        return demanda

    # Operação de sistema 2 (DSS: salvarDemanda): registra a relação exibida e persiste (RN-5)
    def salvar_demanda(self, observacoes: str) -> None:
        if self.demanda_gerada is None:
            raise RegraDeNegocioException("Gere a relação de peças antes de salvar a demanda.")
        self.demanda_gerada.registrar(observacoes, self.usuario_logado)
        self.demanda_dao.inserir(self.demanda_gerada)
