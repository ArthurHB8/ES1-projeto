from datetime import date
from typing import List, Optional
import streamlit as st

from src.model.entities.demanda import Demanda
from src.model.entities.fornecedor import Fornecedor
from src.model.entities.item_pedido_compra import ItemPedidoCompra
from src.model.entities.peca import Peca
from src.model.entities.pedido_compra import PedidoCompra
from src.model.entities.pedido_compra_dto import ItemPedidoDTO, PedidoCompraDTO
from src.model.entities.usuario import Usuario


class PedidoCompraView:
    def __init__(self):
        defaults = {
            "uc04_tela": "listagem",
            "uc04_demandas": [],
            "uc04_fornecedores": [],
            "uc04_origem": None,
            "uc04_id_demanda": None,
            "uc04_itens_demanda": [],
            "uc04_catalogo_pecas": [],
            "uc04_itens_avulsos": [],
            "uc04_alerta_sem_pendencia": None,
            "uc04_erros": [],
            "uc04_sucesso": None,
            "uc04_pedido_emitido": None,
            "uc04_pdf_bytes": None,
        }
        for k, v in defaults.items():
            if k not in st.session_state:
                st.session_state[k] = v

    # --- Métodos definidos no Diagrama de Classes ---

    def exibir_opcoes_criacao(
        self, demandas: List[Demanda], fornecedores: List[Fornecedor]
    ) -> None:
        st.session_state.uc04_tela = "criar"
        st.session_state.uc04_demandas = demandas
        st.session_state.uc04_fornecedores = fornecedores
        st.session_state.uc04_erros = []
        st.session_state.uc04_sucesso = None
        st.session_state.uc04_pedido_emitido = None
        st.session_state.uc04_pdf_bytes = None

    def exibir_itens_para_pedido(self, itens: List[ItemPedidoCompra]) -> None:
        st.session_state.uc04_origem = "demanda"
        st.session_state.uc04_itens_demanda = itens
        st.session_state.uc04_alerta_sem_pendencia = None
        st.session_state.uc04_erros = []

    def exibir_catalogo_pecas(self, pecas: List[Peca]) -> None:
        st.session_state.uc04_origem = "avulso"
        st.session_state.uc04_id_demanda = None
        st.session_state.uc04_catalogo_pecas = pecas
        st.session_state.uc04_alerta_sem_pendencia = None
        st.session_state.uc04_erros = []

    def exibir_alerta_demanda_sem_pendencia(self, msg: str) -> None:
        st.session_state.uc04_itens_demanda = []
        st.session_state.uc04_alerta_sem_pendencia = msg

    def exibir_erro_validacao(self, erros: List[str]) -> None:
        st.session_state.uc04_erros = erros

    def exibir_mensagem_sucesso(self, msg: str, pedido: PedidoCompra) -> None:
        st.session_state.uc04_erros = []
        st.session_state.uc04_sucesso = msg
        st.session_state.uc04_pedido_emitido = pedido
        st.session_state.uc04_tela = "emitido"

    def baixar_arquivo_pdf(self, arquivo: bytes) -> None:
        st.session_state.uc04_pdf_bytes = arquivo

    def retornar_listagem(self) -> None:
        st.session_state.uc04_tela = "listagem"
        st.session_state.uc04_origem = None
        st.session_state.uc04_id_demanda = None
        st.session_state.uc04_itens_demanda = []
        st.session_state.uc04_itens_avulsos = []
        st.session_state.uc04_alerta_sem_pendencia = None
        st.session_state.uc04_erros = []
        st.session_state.uc04_pdf_bytes = None

    # --- Renderização Streamlit ---

    def render(self, controller, usuario: Usuario) -> None:
        # Cabeçalho compacto com identificação do usuário
        h1, h2 = st.columns([3, 1], vertical_alignment="bottom")
        with h1:
            st.title("🛒 Gestão de Compras")
            st.caption("UC04 — Criar Pedido de Compra")
        with h2:
            st.markdown(
                f"<div style='text-align:right; opacity:0.8;'>👤 <b>{usuario.nome}</b><br><small>Perfil: {usuario.perfil}</small></div>",
                unsafe_allow_html=True,
            )

        st.divider()

        for erro in st.session_state.uc04_erros:
            st.error(erro)

        tela = st.session_state.uc04_tela

        if tela == "listagem":
            self._render_listagem(controller, usuario)
        elif tela == "criar":
            self._render_criacao(controller, usuario)
        elif tela == "emitido":
            self._render_sucesso(controller)

    def _render_listagem(self, controller, usuario: Usuario) -> None:
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.subheader("Pedidos de Compra Emitidos")
        with c2:
            if st.button("➕ Novo Pedido de Compra", type="primary", use_container_width=True):
                controller.iniciar_novo_pedido(usuario)
                st.rerun()

        pedidos = PedidoCompra.listar_todos()
        if not pedidos:
            st.info("Nenhum pedido emitido ainda. Clique em **Novo Pedido de Compra** para começar.")
        else:
            for p in pedidos:
                with st.container(border=True):
                    top1, top2, top3 = st.columns([2, 2, 1])
                    top1.markdown(f"**{p.numero}**")
                    top2.markdown(f"🏢 {p.fornecedor.razao_social}")
                    top3.markdown(f"`{p.status}`")
                    st.caption(
                        f"Entrega prevista: {p.data_prevista_entrega.strftime('%d/%m/%Y')} • "
                        f"Itens: {len(p.itens)}"
                    )
                    with st.expander("Ver itens do pedido"):
                        for it in p.itens:
                            st.write(f"- **[{it.peca.codigo}]** {it.peca.descricao} — `{it.quantidade:g} {it.peca.unidade}`")

    def _render_criacao(self, controller, usuario: Usuario) -> None:
        # --- CARD 1: ORIGEM DO PEDIDO ---
        with st.container(border=True):
            st.subheader("1. Origem do Pedido")
            col1, col2, col3 = st.columns([2, 3, 1.5], vertical_alignment="bottom")

            with col1:
                tipo_avulso = "primary" if st.session_state.uc04_origem == "avulso" else "secondary"
                if st.button("📦 Criar Pedido Avulso", type=tipo_avulso, use_container_width=True):
                    controller.iniciar_pedido_avulso()
                    st.rerun()

            with col2:
                demandas: List[Demanda] = st.session_state.uc04_demandas
                opcoes_demanda = {f"{d.codigo} (ID {d.id})": d.id for d in demandas}
                escolha = st.selectbox(
                    "Ou vincular a uma demanda em aberto:",
                    options=["Selecione..."] + list(opcoes_demanda.keys()),
                )

            with col3:
                if st.button(
                    "Carregar Demanda",
                    disabled=(escolha == "Selecione..."),
                    use_container_width=True,
                ):
                    id_dem = opcoes_demanda[escolha]
                    st.session_state.uc04_id_demanda = id_dem
                    controller.selecionar_demanda(id_dem)
                    st.rerun()

            if st.session_state.uc04_alerta_sem_pendencia:
                st.warning(st.session_state.uc04_alerta_sem_pendencia)
                if st.button("Sim, iniciar pedido avulso"):
                    controller.iniciar_pedido_avulso()
                    st.rerun()

        origem = st.session_state.uc04_origem
        if not origem:
            if st.button("← Voltar à Listagem"):
                controller.cancelar_criacao()
                st.rerun()
            return

        # --- CARD 2: ITENS DO PEDIDO ---
        itens_dto: List[ItemPedidoDTO] = []
        with st.container(border=True):
            st.subheader("2. Itens do Pedido")

            if origem == "demanda":
                st.caption("Itens com saldo pendente de compra na demanda selecionada:")
                for idx, item in enumerate(st.session_state.uc04_itens_demanda):
                    c1, c2 = st.columns([4, 1.5], vertical_alignment="center")
                    c1.markdown(
                        f"**[{item.peca.codigo}]** {item.peca.descricao} "
                        f"<span style='opacity:0.7;'>({item.peca.unidade})</span>",
                        unsafe_allow_html=True,
                    )
                    qtd = c2.number_input(
                        "Quantidade",
                        value=float(item.quantidade),
                        step=1.0,
                        label_visibility="collapsed",
                        key=f"qtd_dem_{idx}",
                    )
                    itens_dto.append(ItemPedidoDTO(codigo_peca=item.peca.codigo, quantidade=qtd))

            elif origem == "avulso":
                catalogo: List[Peca] = st.session_state.uc04_catalogo_pecas
                mapa_pecas = {f"[{p.codigo}] {p.descricao} ({p.unidade})": p.codigo for p in catalogo}

                if mapa_pecas:
                    c1, c2, c3 = st.columns([4, 1.5, 1.2], vertical_alignment="bottom")
                    peca_sel = c1.selectbox("Peça (Catálogo B/SB)", options=list(mapa_pecas.keys()))
                    qtd_add = c2.number_input("Quantidade", value=1.0, step=1.0, key="qtd_avulso_add")
                    if c3.button("➕ Adicionar", use_container_width=True):
                        st.session_state.uc04_itens_avulsos.append(
                            {"codigo": mapa_pecas[peca_sel], "label": peca_sel, "qtd": qtd_add}
                        )
                        st.rerun()

                # Cadastro rápido de peça nova direto na etapa de itens
                with st.expander("➕ Cadastrar nova peça no catálogo"):
                    n1, n2, n3 = st.columns([1.5, 3, 1])
                    novo_cod = n1.text_input("Código*", placeholder="Ex: PEC-004", key="nova_peca_cod")
                    nova_desc = n2.text_input("Descrição*", placeholder="Ex: Sensor Indutivo", key="nova_peca_desc")
                    nova_cat = n3.selectbox("Categoria*", options=["B", "SB"], key="nova_peca_cat")

                    n4, n5, n6, n7 = st.columns([1, 1.2, 1.2, 1.8], vertical_alignment="bottom")
                    nova_unid = n4.text_input("Unidade*", value="UN", key="nova_peca_unid")
                    novo_est_min = n5.number_input("Estoque Mín.", min_value=0.0, value=0.0, step=1.0, key="nova_peca_est")
                    nova_qtd = n6.number_input("Qtd. no Pedido", min_value=1.0, value=1.0, step=1.0, key="nova_peca_qtd")

                    if n7.button("Salvar e Adicionar", type="primary", use_container_width=True):
                        peca_criada = controller.cadastrar_nova_peca(
                            codigo=novo_cod,
                            descricao=nova_desc,
                            categoria=nova_cat,
                            unidade=nova_unid,
                            estoque_minimo=novo_est_min,
                        )
                        if peca_criada:
                            st.session_state.uc04_itens_avulsos.append(
                                {
                                    "codigo": peca_criada.codigo,
                                    "label": f"[{peca_criada.codigo}] {peca_criada.descricao} ({peca_criada.unidade})",
                                    "qtd": nova_qtd,
                                }
                            )
                        st.rerun()

                if st.session_state.uc04_itens_avulsos:
                    st.markdown("---")
                    for idx, it in enumerate(st.session_state.uc04_itens_avulsos):
                        r1, r2, r3 = st.columns([4, 1.5, 0.8], vertical_alignment="center")
                        r1.write(it["label"])
                        r2.markdown(f"Qtd: **`{it['qtd']:g}`**")
                        if r3.button("🗑️", key=f"rem_avulso_{idx}", help="Remover item"):
                            st.session_state.uc04_itens_avulsos.pop(idx)
                            st.rerun()
                        itens_dto.append(ItemPedidoDTO(codigo_peca=it["codigo"], quantidade=it["qtd"]))
                else:
                    st.caption("Nenhum item adicionado ainda.")

                    
        # --- CARD 3: DADOS DO FORNECEDOR E ENTREGA ---
        with st.container(border=True):
            st.subheader("3. Dados do Fornecedor e Entrega")
            fornecedores: List[Fornecedor] = st.session_state.uc04_fornecedores
            mapa_forn = {f"{f.razao_social} ({f.cnpj})": f.id for f in fornecedores}

            f1, f2 = st.columns([3, 1.5])
            with f1:
                forn_sel = st.selectbox("Fornecedor*", options=["Selecione..."] + list(mapa_forn.keys()))
                id_fornecedor: Optional[int] = mapa_forn.get(forn_sel)
            with f2:
                data_entrega = st.date_input("Data Prevista de Entrega*", value=date.today())

            observacoes = st.text_area("Observações", height=90, placeholder="Informações adicionais para o fornecedor...")

        # --- AÇÕES FINAIS ---
        col_cancel, col_spacer, col_emit = st.columns([1.5, 2, 2])
        with col_cancel:
            if st.button("Cancelar Pedido", use_container_width=True):
                controller.cancelar_criacao()
                st.rerun()

        with col_emit:
            if st.button("✅ Emitir Pedido de Compra", type="primary", use_container_width=True):
                dto = PedidoCompraDTO(
                    id_demanda=st.session_state.uc04_id_demanda if origem == "demanda" else None,
                    id_fornecedor=id_fornecedor,
                    data_prevista_entrega=data_entrega,
                    observacoes=observacoes,
                    itens=itens_dto,
                )
                controller.emitir_pedido(dto, usuario)
                st.rerun()

    def _render_sucesso(self, controller) -> None:
        pedido: PedidoCompra = st.session_state.uc04_pedido_emitido
        with st.container(border=True):
            st.success(st.session_state.uc04_sucesso)
            m1, m2, m3 = st.columns(3)
            m1.metric("Número do Pedido", pedido.numero)
            m2.metric("Status", pedido.status)
            m3.metric("Qtd. de Itens", len(pedido.itens))

            st.markdown("---")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("📄 Gerar Espelho PDF", type="primary", use_container_width=True):
                    controller.exportar_pedido_pdf(pedido.id)
                    st.rerun()
            with col2:
                if st.button("Voltar à Listagem", use_container_width=True):
                    controller.cancelar_criacao()
                    st.rerun()

            if st.session_state.uc04_pdf_bytes:
                st.download_button(
                    label="⬇️ Baixar Espelho do Pedido (.pdf)",
                    data=st.session_state.uc04_pdf_bytes,
                    file_name=f"{pedido.numero}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )