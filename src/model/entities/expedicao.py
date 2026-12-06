from datetime import date, datetime
from typing import List, Optional

from src.model.entities.movimentacao_estoque import MovimentacaoEstoque
from src.model.entities.produto_acabado import ProdutoAcabado
from src.model.entities.usuario import Usuario
from src.model.exceptions import RegraDeNegocioException
from src.model.status_produto import StatusProduto


# «entity» raiz do agregado do UC08 (zero SQL): agrega ProdutoAcabado (losango branco 0..1 — 1..*)
class Expedicao:
    def __init__(
        self,
        produtos: List[ProdutoAcabado],
        destino_final: str,
        data_expedicao: Optional[date],
        observacoes: str,
        usuario: Usuario,
        id: Optional[int] = None,
        movimentacao: Optional[MovimentacaoEstoque] = None,
    ):
        self.id = id
        self.produtos = list(produtos)
        self.destino_final = (destino_final or "").strip()
        self.data_expedicao = data_expedicao
        self.observacoes = (observacoes or "").strip()
        self.usuario = usuario
        self.movimentacao = movimentacao

    # Information Expert: regra dos campos obrigatórios (E1 / RN-1) validada dentro da própria entidade
    def validar(self) -> None:
        campos_faltando: List[str] = []
        if not self.produtos:
            campos_faltando.append("ao menos uma máquina selecionada")
        if not self.destino_final:
            campos_faltando.append("destino final")
        if self.data_expedicao is None:
            campos_faltando.append("data de expedição")

        if campos_faltando:
            raise RegraDeNegocioException(
                "Preencha os campos obrigatórios: " + ", ".join(campos_faltando) + "."
            )

    def get_quantidade(self) -> int:
        return len(self.produtos)

    # loop do diagrama de sequência: expede cada máquina com seu serial e gera a movimentação de saída
    def confirmar(self, numeros_serie: List[str]) -> None:
        if len(numeros_serie) != len(self.produtos):
            raise RegraDeNegocioException(
                "Quantidade de números de série não corresponde às máquinas selecionadas."
            )
        for produto, numero_serie in zip(self.produtos, numeros_serie):
            produto.expedir(numero_serie)
        self.movimentacao = self._gerar_movimentacao_saida()

    # fluxo de exceção E2: remove máquinas já expedidas por outro usuário e reabre o restante pra nova confirmação
    def reabrir_sem_produtos(self, indisponiveis: List[ProdutoAcabado]) -> None:
        ids_indisponiveis = {p.id for p in indisponiveis if p.id is not None}
        codigos_indisponiveis = {p.identificador_interno for p in indisponiveis}
        self.produtos = [
            p
            for p in self.produtos
            if p.id not in ids_indisponiveis
            and p.identificador_interno not in codigos_indisponiveis
        ]
        # limpa alterações em memória porque a transação no DAO não foi confirmada
        for produto in self.produtos:
            produto.status = StatusProduto.AGUARDANDO_EXPEDICAO
            produto.numero_serie = None
        self.movimentacao = None

    # método privado (-) do diagrama: autochamada dentro de confirmar() para criar a saída de estoque (RN-4)
    def _gerar_movimentacao_saida(self) -> MovimentacaoEstoque:
        peca_referencia = self.produtos[0].peca
        seriais = ", ".join(p.numero_serie or "" for p in self.produtos)
        return MovimentacaoEstoque(
            data_hora=datetime.now(),
            tipo="SAIDA_EXPEDICAO",
            quantidade=self.get_quantidade(),
            documento_origem=f"EXP ({seriais})",
            peca=peca_referencia,
            usuario=self.usuario,
        )
