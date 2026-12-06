from datetime import date
from typing import List, Optional

from src.model.dao.expedicao_dao import ExpedicaoDAO
from src.model.dao.produto_acabado_dao import ProdutoAcabadoDAO
from src.model.entities.expedicao import Expedicao
from src.model.entities.produto_acabado import ProdutoAcabado
from src.model.entities.sequencia_numero_serie import SequenciaNumeroSerie
from src.model.entities.usuario import Usuario
from src.model.exceptions import (
    PersistenciaException,
    ProdutoJaExpedidoException,
    RegraDeNegocioException,
)
from src.model.status_produto import StatusProduto


# «controller» (GRASP Controlador): fachada do UC08 — recebe eventos da View e coordena Entidades e DAOs (sem SQL)
class ExpedicaoController:
    def __init__(
        self,
        usuario_logado: Usuario,
        produto_dao: Optional[ProdutoAcabadoDAO] = None,
        expedicao_dao: Optional[ExpedicaoDAO] = None,
        sequencia: Optional[SequenciaNumeroSerie] = None,
    ):
        self.usuario_logado = usuario_logado
        self.produto_dao = produto_dao or ProdutoAcabadoDAO()
        self.expedicao_dao = expedicao_dao or ExpedicaoDAO()
        self._sequencia_injetada = sequencia is not None
        self.sequencia = sequencia or self.expedicao_dao.carregar_sequencia()
        # mantém a expedição em andamento entre as operações 2 e 3 do DSS (estado de sessão)
        self.expedicao_em_andamento: Optional[Expedicao] = None

    # Operação de sistema 1 (DSS: acessarExpedicao): busca máquinas "Aguardando expedição"
    def listar_produtos_aguardando(self) -> List[ProdutoAcabado]:
        if not self.usuario_logado.is_producao():
            raise RegraDeNegocioException("Acesso restrito ao perfil Produção (PC-1 / RNG-1).")
        return self.produto_dao.listar_por_status(StatusProduto.AGUARDANDO_EXPEDICAO)

    # Operação de sistema 2 (DSS: informarExpedicao): cria «create» Expedicao, valida (E1) e segura em sessão
    def informar_expedicao(
        self,
        ids_produtos: List[int],
        destino: str,
        data_expedicao: Optional[date],
        observacoes: str = "",
    ) -> Expedicao:
        if not self.usuario_logado.is_producao():
            raise RegraDeNegocioException("Acesso restrito ao perfil Produção (PC-1 / RNG-1).")

        produtos = self.produto_dao.buscar_por_ids(ids_produtos)
        expedicao = Expedicao(
            produtos=produtos,
            destino_final=destino,
            data_expedicao=data_expedicao,
            observacoes=observacoes,
            usuario=self.usuario_logado,
        )
        # delega a validação dos campos obrigatórios para a entidade (Information Expert — E1)
        expedicao.validar()
        self.expedicao_em_andamento = expedicao
        return expedicao

    # Operação de sistema 3 (DSS: confirmarExpedicao): gera seriais, confirma na entidade e salva na transação do DAO
    def confirmar_expedicao(self) -> Expedicao:
        if self.expedicao_em_andamento is None:
            raise RegraDeNegocioException("Nenhuma expedição em andamento para confirmar.")

        expedicao = self.expedicao_em_andamento
        quantidade = expedicao.get_quantidade()
        if quantidade == 0:
            raise RegraDeNegocioException("Nenhuma máquina disponível na seleção atual.")

        # recarrega o contador do banco antes de gerar (evita serial defasado se outro usuário expediu antes)
        if not self._sequencia_injetada:
            self.sequencia = self.expedicao_dao.carregar_sequencia()

        # guarda o contador antes de gerar, para restaurar em memória caso o DAO dê rollback (E2 / E3)
        ultimo_anterior = self.sequencia.ultimo_numero
        numeros_serie = self.sequencia.gerar_proximos(quantidade)

        try:
            expedicao.confirmar(numeros_serie)
            self.expedicao_dao.salvar(expedicao, self.sequencia)
        except ProdutoJaExpedidoException as exc:
            # E2: retira as máquinas já expedidas, não consome seriais e mantém resumo aberto pra nova confirmação
            self.sequencia.ultimo_numero = ultimo_anterior
            expedicao.reabrir_sem_produtos(exc.produtos)
            raise
        except PersistenciaException:
            # E3: transação desfeita no banco — restaura contador e objetos em memória sem queimar serial
            self.sequencia.ultimo_numero = ultimo_anterior
            expedicao.reabrir_sem_produtos([])
            raise

        self.expedicao_em_andamento = None
        return expedicao

    # Fluxo alternativo A1 (desistência no resumo): descarta a expedição em andamento sem tocar no banco
    def desistir_expedicao(self) -> None:
        self.expedicao_em_andamento = None

    def listar_expedicoes_realizadas(self) -> List[Expedicao]:
        return self.expedicao_dao.listar_expedicoes()
