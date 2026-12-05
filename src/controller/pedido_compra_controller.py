from typing import List
from src.model.entities.demanda import Demanda
from src.model.entities.fornecedor import Fornecedor
from src.model.entities.peca import Peca
from src.model.entities.pedido_compra import PedidoCompra
from src.model.entities.pedido_compra_dto import PedidoCompraDTO
from src.model.entities.usuario import Usuario


class PedidoCompraController:
    def __init__(self, view):
        self.view = view

    def iniciar_novo_pedido(self, usuario: Usuario) -> None:
        if not usuario.is_compras():
            self.view.exibir_erro_validacao(["Usuário sem perfil COMPRAS para criar pedidos."])
            return

        demandas = Demanda.listar_demandas_em_aberto()
        fornecedores = Fornecedor.listar_ativos()
        self.view.exibir_opcoes_criacao(demandas, fornecedores)

    def iniciar_pedido_avulso(self) -> None:
        pecas = Peca.listar_pecas_compra_bsb()
        self.view.exibir_catalogo_pecas(pecas)

    def selecionar_demanda(self, id_demanda: int) -> None:
        demanda = Demanda.buscar_por_id(id_demanda)
        if not demanda:
            self.view.exibir_erro_validacao(["Demanda não encontrada."])
            return

        itens_faltantes = demanda.buscar_itens_faltantes_compra()
        if not itens_faltantes:
            self.view.exibir_alerta_demanda_sem_pendencia(
                f"A demanda {demanda.codigo} não possui itens pendentes de compra. Deseja criar um pedido avulso?"
            )
        else:
            self.view.exibir_itens_para_pedido(itens_faltantes)

    def emitir_pedido(self, dto: PedidoCompraDTO, usuario: Usuario) -> None:
        erros: List[str] = []

        demanda = Demanda.buscar_por_id(dto.id_demanda) if dto.id_demanda is not None else None
        fornecedor = Fornecedor.buscar_por_id(dto.id_fornecedor) if dto.id_fornecedor is not None else None

        pedido = PedidoCompra(dto=dto, demanda=demanda, fornecedor=fornecedor, responsavel=usuario)

        for item_dto in dto.itens:
            peca = Peca.buscar_por_codigo(item_dto.codigo_peca)
            if not peca:
                erros.append(f"Peça não encontrada: {item_dto.codigo_peca}.")
                continue
            try:
                pedido.adicionar_item(peca, item_dto.quantidade)
            except ValueError as exc:
                erros.append(str(exc))

        if not pedido.validar_dados():
            if fornecedor is None:
                erros.append("Selecione um fornecedor ativo.")
            if dto.data_prevista_entrega is None:
                erros.append("Informe a data prevista de entrega.")
            elif not pedido.itens:
                erros.append("Adicione ao menos um item ao pedido.")
            else:
                erros.append("A data prevista de entrega não pode ser anterior à data atual.")

        if erros:
            self.view.exibir_erro_validacao(erros)
            return

        pedido.emitir()
        pedido_salvo = pedido.salvar()

        if demanda is not None:
            demanda.atualizar_pendencia_compra(pedido_salvo.itens)

        self.view.exibir_mensagem_sucesso(
            f"Pedido {pedido_salvo.numero} emitido com sucesso!", pedido_salvo
        )

    def exportar_pedido_pdf(self, id_pedido: int) -> None:
        pedido = PedidoCompra.buscar_por_id(id_pedido)
        if not pedido:
            self.view.exibir_erro_validacao(["Pedido não encontrado para exportação."])
            return

        arquivo_pdf = pedido.gerar_espelho_pdf()
        self.view.baixar_arquivo_pdf(arquivo_pdf)

    def cancelar_criacao(self) -> None:
        self.view.retornar_listagem()

    def cadastrar_nova_peca(
        self,
        codigo: str,
        descricao: str,
        categoria: str,
        unidade: str,
        estoque_minimo: float = 0.0,
    ):
        try:
            nova_peca = Peca.cadastrar(codigo, descricao, categoria, unidade, estoque_minimo)
        except ValueError as exc:
            self.view.exibir_erro_validacao([str(exc)])
            return None

        # Atualiza o catálogo exibido na View com a peça recém-criada
        pecas_atualizadas = Peca.listar_pecas_compra_bsb()
        self.view.exibir_catalogo_pecas(pecas_atualizadas)
        return nova_peca