import io
import logging
from datetime import date

import pandas as pd
import streamlit as st

from src.controller.gerar_demanda_controller import GerarDemandaController
from src.model.categoria_peca import CategoriaPeca
from src.model.entities.demanda import Demanda
from src.model.exceptions import RegraDeNegocioException

logger = logging.getLogger(__name__)

# RN-4: a categoria define o destino da peça no planejamento (RNG-2)
ROTULO_CATEGORIA = {
    CategoriaPeca.A: "A — Montada",
    CategoriaPeca.M: "M — Fabricada",
    CategoriaPeca.B: "B — Comprada (catálogo)",
    CategoriaPeca.SB: "SB — Comprada (sob especificação)",
}

NOMES_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

CHAVES_SESSAO = ("uc02_relacao", "uc02_salva", "uc02_erro")


# «view» do UC02 (camada de apresentação no MVC): formulário, tabela da relação e exportação — zero SQL
class GerarDemandaView:
    def __init__(self, controller: GerarDemandaController):
        self.controller = controller
        self.mes_ano: str = ""
        self.quantidade_estacoes: int = 0
        for chave in CHAVES_SESSAO:
            if chave not in st.session_state:
                st.session_state[chave] = None

    # --- Métodos do Diagrama de Classes (UC02) ---

    # Operação de sistema 1: repassa mês/ano e quantidade ao Controller e captura E1/E2 («catch» no diagrama)
    def clicar_gerar_relacao(self, mes_ano: str, quantidade_estacoes: int) -> None:
        self.mes_ano = mes_ano
        self.quantidade_estacoes = quantidade_estacoes
        st.session_state.uc02_erro = None
        try:
            demanda = self.controller.gerar_relacao(mes_ano, quantidade_estacoes)
            self.exibir_relacao(demanda)
        except RegraDeNegocioException as exc:
            # E1 / E2: sem relação na tela, o usuário volta ao formulário (passo 3)
            st.session_state.uc02_relacao = None
            self.exibir_erro(exc.get_message())
        except Exception:
            # E3: falha inesperada — registra no log, mensagem amigável e o formulário mantém os dados
            logger.exception("Falha ao gerar a relação de peças (UC02)")
            st.session_state.uc02_relacao = None
            self.exibir_erro(
                "Não foi possível gerar a relação de peças agora. Tente novamente em instantes; "
                "se o erro persistir, avise o suporte."
            )

    # Operação de sistema 2: confirma "Salvar demanda" com as observações (RN-1)
    def clicar_salvar_demanda(self, observacoes: str) -> None:
        st.session_state.uc02_erro = None
        try:
            self.controller.salvar_demanda(observacoes)
            self.exibir_sucesso()
        except RegraDeNegocioException as exc:
            self.exibir_erro(exc.get_message())
        except Exception:
            logger.exception("Falha ao salvar a demanda (UC02)")
            self.exibir_erro("Não foi possível salvar a demanda. Nada foi gravado; tente novamente.")

    def exibir_relacao(self, demanda: Demanda) -> None:
        st.session_state.uc02_relacao = demanda

    def exibir_erro(self, mensagem: str) -> None:
        st.session_state.uc02_erro = mensagem

    def exibir_sucesso(self) -> None:
        st.session_state.uc02_salva = self.controller.demanda_gerada

    # --- Renderização (Streamlit) ---

    def render(self) -> None:
        usuario = self.controller.usuario_logado
        h1, h2 = st.columns([3, 1], vertical_alignment="bottom")
        with h1:
            st.title("📋 Planejamento — Nova demanda")
            st.caption("UC02 (EN.03) — Gerar relação de peças da demanda")
        with h2:
            st.markdown(
                f"<div style='text-align:right; opacity:0.8;'>👤 <b>{usuario.nome}</b><br>"
                f"<small>Perfil: {usuario.perfil}</small></div>",
                unsafe_allow_html=True,
            )

        st.divider()

        if st.session_state.uc02_erro:
            st.error(st.session_state.uc02_erro)

        if st.session_state.uc02_salva is not None:
            self._render_sucesso(st.session_state.uc02_salva)
            return

        self._render_formulario()
        if st.session_state.uc02_relacao is not None:
            self._render_relacao(st.session_state.uc02_relacao)

    # passos 2-4: formulário com mês/ano* e quantidade de estações* (RN-1)
    def _render_formulario(self) -> None:
        hoje = date.today()
        with st.form("uc02_form"):
            st.subheader("1. Dados da demanda")
            c1, c2, c3 = st.columns(3)
            mes = c1.selectbox(
                "Mês de referência *",
                options=list(range(1, 13)),
                index=hoje.month - 1,
                format_func=lambda m: f"{m:02d} — {NOMES_MESES[m - 1]}",
                key="uc02_mes",
            )
            ano = c2.number_input(
                "Ano de referência *", min_value=2000, max_value=2100, value=hoje.year, step=1, key="uc02_ano"
            )
            # sem min_value de propósito: quem valida a quantidade é a Demanda (E1), não o widget
            quantidade = c3.number_input(
                "Quantidade de estações RB-03 *", value=1, step=1, key="uc02_quantidade"
            )
            gerar = st.form_submit_button("Gerar relação de peças", type="primary")

        if gerar:
            self.clicar_gerar_relacao(f"{mes:02d}/{int(ano)}", int(quantidade))
            st.rerun()

    # passo 6: relação consolidada + revisão da BOM (RN-4), exportação (A1), salvar (passo 7) ou descartar (A3)
    def _render_relacao(self, demanda: Demanda) -> None:
        with st.container(border=True):
            st.subheader("2. Relação consolidada de peças")
            self._render_resumo(demanda)
            self._render_tabela(demanda)
            self._render_exportacao(demanda)

            st.markdown("**3. Registrar a demanda**")
            observacoes = st.text_area("Observações", key="uc02_observacoes", placeholder="Opcional")
            b1, b2, _ = st.columns([1, 1, 2])
            if b1.button("Salvar demanda", type="primary", width="stretch"):
                self.clicar_salvar_demanda(observacoes)
                st.rerun()
            if b2.button("Descartar", width="stretch"):
                # A3: tratado só na interface — nada é registrado e o formulário continua preenchido
                st.session_state.uc02_relacao = None
                st.session_state.uc02_erro = None
                st.rerun()

    def _render_sucesso(self, demanda: Demanda) -> None:
        st.success(
            f"Demanda **{demanda.codigo}** registrada com status **Em aberto**: "
            f"{demanda.quantidade_estacoes} estação(ões), revisão {demanda.get_revisao_bom().get_numero()} da BOM."
        )
        with st.container(border=True):
            self._render_resumo(demanda)
            self._render_tabela(demanda)
            self._render_exportacao(demanda)
        if st.button("Nova demanda", type="primary"):
            for chave in CHAVES_SESSAO + ("uc02_observacoes",):
                st.session_state.pop(chave, None)
            st.session_state.pop("uc02_controller", None)
            st.rerun()

    @staticmethod
    def _render_resumo(demanda: Demanda) -> None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Mês/ano", demanda.mes_ano)
        m2.metric("Estações RB-03", demanda.quantidade_estacoes)
        m3.metric("Revisão da BOM", f"nº {demanda.get_revisao_bom().get_numero()}")
        m4.metric("Peças na relação", len(demanda.get_itens()))

    @staticmethod
    def _render_tabela(demanda: Demanda) -> None:
        st.dataframe(
            GerarDemandaView._tabela(demanda),
            hide_index=True,
            width="stretch",
            column_config={
                "Quantidade necessária": st.column_config.NumberColumn(format="localized"),
            },
        )

    @staticmethod
    def _render_exportacao(demanda: Demanda) -> None:
        nome = GerarDemandaView._nome_arquivo(demanda)
        e1, e2, _ = st.columns([1, 1, 2])
        e1.download_button(
            "Exportar CSV", data=GerarDemandaView._gerar_csv(demanda), file_name=f"{nome}.csv",
            mime="text/csv", width="stretch",
        )
        e2.download_button(
            "Exportar XLSX", data=GerarDemandaView._gerar_xlsx(demanda), file_name=f"{nome}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch",
        )

    # --- Exportação da relação (A1 / RN-6 / RNF-6) — responsabilidade de apresentação, fica na View ---

    @staticmethod
    def _tabela(demanda: Demanda) -> pd.DataFrame:
        linhas = [
            {
                "Código": item.get_peca().get_codigo(),
                "Descrição": item.get_peca().descricao,
                "Categoria": ROTULO_CATEGORIA[item.get_peca().get_categoria()],
                "Unidade": item.get_peca().unidade,
                "Quantidade necessária": item.get_quantidade_necessaria(),
            }
            for item in demanda.get_itens()
        ]
        return pd.DataFrame(linhas).sort_values("Código", ignore_index=True)

    @staticmethod
    def _nome_arquivo(demanda: Demanda) -> str:
        mes, ano = demanda.mes_ano.split("/")
        revisao = demanda.get_revisao_bom().get_numero()
        return f"relacao_pecas_{ano}-{mes}_{demanda.quantidade_estacoes}est_bom-rev{revisao}"

    # ";" e vírgula decimal + BOM UTF-8: abre direto no Excel em português, com acentos (RNF-6)
    @staticmethod
    def _gerar_csv(demanda: Demanda) -> bytes:
        tabela = GerarDemandaView._tabela(demanda)
        return tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

    @staticmethod
    def _gerar_xlsx(demanda: Demanda) -> bytes:
        resumo = pd.DataFrame(
            [
                ("Mês/ano", demanda.mes_ano),
                ("Quantidade de estações RB-03", demanda.quantidade_estacoes),
                ("Revisão da BOM", demanda.get_revisao_bom().get_numero()),
            ],
            columns=["Campo", "Valor"],
        )
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            GerarDemandaView._tabela(demanda).to_excel(writer, index=False, sheet_name="Relação de peças")
            resumo.to_excel(writer, index=False, sheet_name="Resumo")
        return buffer.getvalue()
