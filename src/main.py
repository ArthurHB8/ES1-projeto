import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import streamlit as st

from src.controller.pedido_compra_controller import PedidoCompraController
from src.database.connection import criar_tabelas, get_connection
from src.model.entities.usuario import Usuario
from src.view.pedido_compra_view import PedidoCompraView


def seed_inicial() -> None:
    with get_connection() as conn:
        if conn.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO usuario (nome, login, senha, perfil) VALUES (?, ?, ?, ?)",
                ("Analista de Compras", "compras", "1234", "COMPRAS"),
            )

        if conn.execute("SELECT COUNT(*) FROM fornecedor").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO fornecedor (razao_social, cnpj, ativo) VALUES (?, ?, ?)",
                [
                    ("Auto Peças Central Ltda", "12.345.678/0001-90", 1),
                    ("Distribuidora BSB S.A.", "98.765.432/0001-10", 1),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM peca").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO peca (codigo, descricao, categoria, unidade, estoque_minimo, ativa) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    ("PEC-001", "Rolamento 6205", "B", "UN", 5, 1),
                    ("PEC-002", "Subconjunto Eixo", "SB", "UN", 2, 1),
                    ("PEC-003", "Parafuso M8", "B", "CX", 10, 1),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM revisao_bom").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO revisao_bom (numero, data_hora, justificativa) VALUES (?, ?, ?)",
                (1, "2026-01-10T10:00:00", "Revisão inicial"),
            )

        if conn.execute("SELECT COUNT(*) FROM demanda").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO demanda (quantidade_estacoes, data_hora, mes_ano, status, revisao_bom_id, usuario_id, observacoes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (5, "2026-02-01T09:00:00", "02/2026", "EM_ABERTO", 1, 1, "Demanda com itens faltantes"),
                    (2, "2026-02-05T09:00:00", "02/2026", "EM_ABERTO", 1, 1, "Demanda sem pendências"),
                ],
            )
            conn.executemany(
                "INSERT INTO item_demanda (demanda_id, peca_id, quantidade_necessaria, quantidade_comprada) VALUES (?, ?, ?, ?)",
                [
                    (1, 1, 10.0, 0.0),
                    (1, 2, 4.0, 0.0),
                ],
            )


def render_pagina_inicial(usuario: Usuario) -> None:
    st.title("🏢 Sistema ERP — Painel Principal")
    st.caption("Selecione uma das funcionalidades abaixo para iniciar.")

    # Card com informações do usuário logado
    with st.container(border=True):
        st.subheader("👤 Informações do Usuário")
        u1, u2, u3, u4 = st.columns(4)
        u1.metric("Nome", usuario.nome)
        u2.metric("Login", usuario.login)
        u3.metric("Perfil", usuario.perfil)
        u4.metric("ID", f"#{usuario.id}")

    st.markdown("### Módulos do Sistema")

    col1, col2, col3 = st.columns(3)

    with col1:
        with st.container(border=True):
            st.markdown("#### 🛒 Compras")
            st.caption("Emissão de pedidos de compra avulsos ou vinculados a demandas.")
            if st.button("Criar Pedido de Compra", type="primary", use_container_width=True):
                st.session_state.pagina_atual = "uc04"
                st.rerun()

    with col2:
        with st.container(border=True):
            st.markdown("#### 🚚 Expedição")
            st.caption("Registro de saída e envio de estações finalizadas.")
            if st.button("Registrar a saída/envio da estação", use_container_width=True):
                st.toast("Funcionalidade ainda não implementada.", icon="🚧")

    with col3:
        with st.container(border=True):
            st.markdown("#### 📦 Estoque")
            st.caption("Visualização do saldo atual de peças e componentes.")
            if st.button("Consultar estoque disponível", use_container_width=True):
                st.toast("Funcionalidade ainda não implementada.", icon="🚧")


def main():
    st.set_page_config(page_title="Sistema ERP", page_icon="🏢", layout="wide")
    criar_tabelas()
    seed_inicial()

    if "pagina_atual" not in st.session_state:
        st.session_state.pagina_atual = "home"

    usuario_logado = Usuario.buscar_por_id(1)

    if st.session_state.pagina_atual == "home":
        render_pagina_inicial(usuario_logado)
    elif st.session_state.pagina_atual == "uc04":
        if st.button("← Voltar ao Painel Principal"):
            st.session_state.pagina_atual = "home"
            st.session_state.uc04_tela = "listagem"
            st.rerun()

        view = PedidoCompraView()
        controller = PedidoCompraController(view)
        view.render(controller, usuario_logado)


if __name__ == "__main__":
    main()