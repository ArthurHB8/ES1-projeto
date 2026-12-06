from datetime import date
from typing import List, Optional

import streamlit as st
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from src.controller.expedicao_controller import ExpedicaoController
from src.model.entities.expedicao import Expedicao
from src.model.entities.produto_acabado import ProdutoAcabado
from src.model.exceptions import (
    PersistenciaException,
    ProdutoJaExpedidoException,
    RegraDeNegocioException,
)


def _texto_pdf(texto: str) -> str:
    # evita erro de encoding na fonte padrão Helvetica (latin-1) do fpdf2
    return texto.encode("latin-1", "replace").decode("latin-1")


# «view» (camada de apresentação no MVC): só renderiza tela, repassa cliques ao Controller e gera o PDF (zero SQL)
class ExpedicaoView:
    def __init__(self, controller: ExpedicaoController):
        self.controller = controller
        defaults = {
            "uc08_etapa": "selecao",
            "uc08_produtos": [],
            "uc08_expedicao_resumo": None,
            "uc08_expedicao_concluida": None,
            "uc08_erro": None,
            "uc08_pdf_bytes": None,
        }
        for chave, valor in defaults.items():
            if chave not in st.session_state:
                st.session_state[chave] = valor

    # --- Métodos do Diagrama de Classes (UC08) ---

    # Operação 1: usuário acessa a expedição e a View delega a listagem ao Controller
    def acessar_expedicao(self) -> None:
        st.session_state.uc08_erro = None
        try:
            produtos = self.controller.listar_produtos_aguardando()
            self.exibir_produtos(produtos)
        except RegraDeNegocioException as exc:
            self.exibir_erro(exc.mensagem)
            st.session_state.uc08_produtos = []

    # Operação 2: repassa os dados do formulário ao Controller e trata E1 (RegraDeNegocioException)
    def informar_dados(
        self,
        ids_produtos: List[int],
        destino: str,
        data_expedicao: Optional[date],
        observacoes: str,
    ) -> None:
        st.session_state.uc08_erro = None
        try:
            expedicao = self.controller.informar_expedicao(
                ids_produtos=ids_produtos,
                destino=destino,
                data_expedicao=data_expedicao,
                observacoes=observacoes,
            )
            self.exibir_resumo(expedicao)
        except RegraDeNegocioException as exc:
            self.exibir_erro(exc.mensagem)

    # Operação 3: solicita confirmação definitiva ao Controller e captura E2 e E3 («catch» no diagrama)
    def confirmar(self) -> None:
        st.session_state.uc08_erro = None
        try:
            expedicao = self.controller.confirmar_expedicao()
            self.exibir_comprovante_pdf(expedicao)
        except ProdutoJaExpedidoException as exc:
            # E2: atualiza o resumo sem as máquinas já expedidas e exibe o aviso ao usuário
            expedicao_atual = self.controller.expedicao_em_andamento
            if expedicao_atual and expedicao_atual.get_quantidade() > 0:
                self.exibir_resumo(expedicao_atual)
                self.exibir_erro(exc.mensagem + " Revise o resumo e confirme novamente.")
            else:
                self.controller.desistir_expedicao()
                self.acessar_expedicao()
                self.exibir_erro(exc.mensagem + " Nenhuma máquina restou na seleção.")
        except (PersistenciaException, RegraDeNegocioException) as exc:
            # E3 (ou erro de regra): mostra o erro sem avançar de etapa
            self.exibir_erro(exc.mensagem)

    def exibir_produtos(self, produtos: List[ProdutoAcabado]) -> None:
        st.session_state.uc08_produtos = produtos
        st.session_state.uc08_etapa = "selecao"
        st.session_state.uc08_expedicao_resumo = None
        st.session_state.uc08_expedicao_concluida = None
        st.session_state.uc08_pdf_bytes = None

    def exibir_resumo(self, expedicao: Expedicao) -> None:
        st.session_state.uc08_expedicao_resumo = expedicao
        st.session_state.uc08_etapa = "resumo"

    def exibir_erro(self, mensagem: str) -> None:
        st.session_state.uc08_erro = mensagem

    # geração do PDF fica na View (responsabilidade de apresentação; entidade não sabe o que é arquivo — RN-5)
    def exibir_comprovante_pdf(self, expedicao: Expedicao) -> None:
        st.session_state.uc08_expedicao_concluida = expedicao
        st.session_state.uc08_pdf_bytes = self._gerar_comprovante_pdf_bytes(expedicao)
        st.session_state.uc08_etapa = "concluido"

    @staticmethod
    def _gerar_comprovante_pdf_bytes(expedicao: Expedicao) -> bytes:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, _texto_pdf(f"Comprovante de Expedicao - EXP-{expedicao.id}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", "", 11)
        pdf.ln(3)
        data_fmt = expedicao.data_expedicao.strftime("%d/%m/%Y") if expedicao.data_expedicao else "-"
        pdf.cell(0, 8, _texto_pdf(f"Destino Final: {expedicao.destino_final}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(0, 8, _texto_pdf(f"Data de Expedicao: {data_fmt}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.cell(0, 8, _texto_pdf(f"Responsavel (Producao): {expedicao.usuario.nome}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if expedicao.observacoes:
            pdf.multi_cell(0, 8, _texto_pdf(f"Observacoes: {expedicao.observacoes}"))

        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, _texto_pdf(f"Maquinas Expedidas ({expedicao.get_quantidade()}):"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 11)
        for idx, prod in enumerate(expedicao.produtos, start=1):
            linha = (
                f"{idx}. Serie: {prod.numero_serie} | "
                f"ID Interno: {prod.identificador_interno} | "
                f"Peca: {prod.peca.codigo} | "
                f"Montagem: {prod.data_montagem.strftime('%d/%m/%Y')}"
            )
            pdf.cell(0, 8, _texto_pdf(linha), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        return bytes(pdf.output())

    # --- Renderização Streamlit ---

    def render(self) -> None:
        usuario = self.controller.usuario_logado
        h1, h2 = st.columns([3, 1], vertical_alignment="bottom")
        with h1:
            st.title("🚚 Expedição de Estações RB-03")
            st.caption("UC08 (PR.06) — Registrar a saída/envio da estação")
        with h2:
            st.markdown(
                f"<div style='text-align:right; opacity:0.8;'>👤 <b>{usuario.nome}</b><br>"
                f"<small>Perfil: {usuario.perfil}</small></div>",
                unsafe_allow_html=True,
            )

        st.divider()

        if st.session_state.uc08_erro:
            st.error(st.session_state.uc08_erro)

        # bloqueia renderização do formulário se não for perfil Produção (PC-1 / RNG-1)
        if not usuario.is_producao():
            st.warning("Troque para o perfil **PRODUCAO** no Painel Principal para registrar expedições.")
            return

        etapa = st.session_state.uc08_etapa
        if etapa == "selecao":
            self._render_selecao()
        elif etapa == "resumo":
            self._render_resumo()
        elif etapa == "concluido":
            self._render_concluido()

    def _render_selecao(self) -> None:
        produtos: List[ProdutoAcabado] = st.session_state.uc08_produtos

        with st.container(border=True):
            st.subheader("1. Máquinas Prontas (Aguardando expedição)")
            ids_selecionados: List[int] = []

            if not produtos:
                st.info("Não há produtos acabados com status 'Aguardando expedição' no momento.")
            else:
                st.caption("Estações ficam anônimas em estoque; o número de série só é gerado na confirmação.")
                for prod in produtos:
                    marcado = st.checkbox(
                        f"**{prod.identificador_interno}** — {prod.peca.codigo} ({prod.peca.descricao}) • "
                        f"Montada em {prod.data_montagem.strftime('%d/%m/%Y')}",
                        key=f"uc08_prod_{prod.id}",
                    )
                    if marcado and prod.id is not None:
                        ids_selecionados.append(prod.id)

        with st.container(border=True):
            st.subheader("2. Dados da Expedição")
            c1, c2 = st.columns([3, 1.5])
            destino = c1.text_input(
                "Destino final* (cliente/local e cidade)",
                placeholder="Ex.: Shopping Iguatemi — São Carlos/SP",
                key="uc08_destino",
            )
            data_exp = c2.date_input("Data de expedição*", value=date.today(), key="uc08_data")
            observacoes = st.text_area(
                "Observações (opcional)",
                height=80,
                placeholder="Transportadora, contato no local, instruções de entrega...",
                key="uc08_obs",
            )

        if st.button("Revisar Expedição →", type="primary"):
            self.informar_dados(ids_selecionados, destino, data_exp, observacoes)
            st.rerun()

        # histórico simples das expedições concluídas (facilita conferir o resultado na apresentação)
        expedicoes = self.controller.listar_expedicoes_realizadas()
        if expedicoes:
            with st.expander(f"📋 Expedições já registradas ({len(expedicoes)})"):
                for exp in expedicoes:
                    seriais = ", ".join(p.numero_serie or "-" for p in exp.produtos)
                    st.markdown(
                        f"- **EXP-{exp.id}** ({exp.data_expedicao.strftime('%d/%m/%Y')}) → "
                        f"**{exp.destino_final}** • Seriais: `{seriais}`"
                    )

    def _render_resumo(self) -> None:
        expedicao: Optional[Expedicao] = st.session_state.uc08_expedicao_resumo
        if expedicao is None:
            self.acessar_expedicao()
            st.rerun()
            return

        with st.container(border=True):
            st.subheader("Resumo da Expedição")
            # RN-2: aviso obrigatório antes da confirmação de que o número de série é irrevogável
            st.warning(
                "⚠️ **Atenção:** Ao confirmar, cada máquina receberá um **número de série único, sequencial e irrevogável**. "
                "Esta operação não poderá ser desfeita e nenhum número de série é reutilizado."
            )

            c1, c2, c3 = st.columns(3)
            c1.metric("Quantidade de Máquinas", expedicao.get_quantidade())
            c2.metric(
                "Data de Expedição",
                expedicao.data_expedicao.strftime("%d/%m/%Y") if expedicao.data_expedicao else "-",
            )
            c3.metric("Responsável", expedicao.usuario.nome)

            st.markdown(f"**Destino final:** {expedicao.destino_final}")
            if expedicao.observacoes:
                st.markdown(f"**Observações:** {expedicao.observacoes}")

            st.markdown("**Máquinas selecionadas:**")
            for prod in expedicao.produtos:
                st.write(
                    f"- **{prod.identificador_interno}** ({prod.peca.codigo}) — "
                    f"Montada em {prod.data_montagem.strftime('%d/%m/%Y')}"
                )

        col_cancel, col_confirm = st.columns(2)
        with col_cancel:
            # Fluxo alternativo A1: desistência no resumo (nenhuma alteração no banco)
            if st.button("← Cancelar (Desistir)", use_container_width=True):
                self.controller.desistir_expedicao()
                self.acessar_expedicao()
                st.rerun()
        with col_confirm:
            if st.button("✅ Confirmar Expedição", type="primary", use_container_width=True):
                self.confirmar()
                st.rerun()

    def _render_concluido(self) -> None:
        expedicao: Optional[Expedicao] = st.session_state.uc08_expedicao_concluida
        if expedicao is None:
            self.acessar_expedicao()
            st.rerun()
            return

        with st.container(border=True):
            st.success(f"Expedição **EXP-{expedicao.id}** registrada com sucesso!")

            m1, m2, m3 = st.columns(3)
            m1.metric("Expedição", f"EXP-{expedicao.id}")
            m2.metric("Máquinas Expedidas", expedicao.get_quantidade())
            m3.metric("Status", "EXPEDIDO")

            st.markdown(f"**Destino final:** {expedicao.destino_final}")
            st.markdown("**Números de série atribuídos (irrevogáveis):**")
            for prod in expedicao.produtos:
                st.write(f"- `{prod.numero_serie}` — {prod.identificador_interno} ({prod.peca.codigo})")

            st.divider()
            col_pdf, col_nova = st.columns(2)
            with col_pdf:
                if st.session_state.uc08_pdf_bytes:
                    st.download_button(
                        label="⬇️ Baixar Comprovante de Expedição (.pdf)",
                        data=st.session_state.uc08_pdf_bytes,
                        file_name=f"comprovante_expedicao_EXP-{expedicao.id}.pdf",
                        mime="application/pdf",
                        type="primary",
                        use_container_width=True,
                    )
            with col_nova:
                if st.button("Nova Expedição", use_container_width=True):
                    self.acessar_expedicao()
                    st.rerun()
