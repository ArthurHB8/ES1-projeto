from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from src.model.entities.produto_acabado import ProdutoAcabado


# «exception» base para violações de regra de negócio (usada no E1 — campos obrigatórios)
class RegraDeNegocioException(Exception):
    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem

    def get_message(self) -> str:
        return self.mensagem


# herança (generalização no diagrama): E2 também é erro de regra, mas carrega as máquinas já expedidas
class ProdutoJaExpedidoException(RegraDeNegocioException):
    def __init__(self, produtos: List["ProdutoAcabado"], mensagem: str = ""):
        self.produtos = produtos
        if not mensagem:
            codigos = ", ".join(p.identificador_interno for p in produtos)
            mensagem = f"As máquinas a seguir já foram expedidas por outro usuário: {codigos}."
        super().__init__(mensagem)


# «exception» de persistência lançada pelo DAO quando a transação falha e sofre rollback (E3)
class PersistenciaException(Exception):
    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem
