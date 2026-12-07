import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import streamlit as st

from src.controller.expedicao_controller import ExpedicaoController
from src.controller.gerar_demanda_controller import GerarDemandaController
from src.controller.pedido_compra_controller import PedidoCompraController
from src.database.connection import criar_tabelas, get_connection
from src.database.seed_bom import semear_bom_rb03
from src.model.entities.usuario import Usuario
from src.view.expedicao_view import ExpedicaoView
from src.view.gerar_demanda_view import GerarDemandaView
from src.view.pedido_compra_view import PedidoCompraView


def seed_inicial() -> None:
    with get_connection() as conn:
        # RNG-3: garante os 3 perfis fixos no banco (sem CRUD de usuários)
        conn.executemany(
            "INSERT OR IGNORE INTO usuario (nome, login, senha, perfil) VALUES (?, ?, ?, ?)",
            [
                ("Analista de Compras", "compras", "1234", "COMPRAS"),
                ("Operador de Produção", "producao", "1234", "PRODUCAO"),
                ("Engenheiro de Produto", "engenharia", "1234", "ENGENHARIA"),
            ],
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

        # RNG-3: garante a estação raiz RB-03-00-C (categoria A) para o UC08
        conn.execute(
            """
            INSERT OR IGNORE INTO peca (codigo, descricao, categoria, unidade, estoque_minimo, ativa)
            VALUES ('RB-03-00-C', 'Estação Rentbrella RB-03', 'A', 'UN', 0, 1)
            """
        )

        # RNG-3: recorte da BOM RB-03-00-C pendurado na estação raiz (subconjuntos e peças) para o UC02
        semear_bom_rb03(conn)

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

        # seed do UC08: contador global de número de série (RN-3) e estações prontas anônimas no galpão
        conn.execute(
            "INSERT OR IGNORE INTO sequencia_numero_serie (id, formato, ultimo_numero) VALUES (1, 'RB03-{:05d}', 0)"
        )
        if conn.execute("SELECT COUNT(*) FROM produto_acabado").fetchone()[0] == 0:
            rb03_id = conn.execute("SELECT id FROM peca WHERE codigo = 'RB-03-00-C'").fetchone()["id"]
            conn.executemany(
                """
                INSERT INTO produto_acabado (identificador_interno, data_montagem, status, numero_serie, peca_id)
                VALUES (?, ?, 'AGUARDANDO_EXPEDICAO', NULL, ?)
                """,
                [
                    ("RB03-INT-001", "2026-03-01", rb03_id),
                    ("RB03-INT-002", "2026-03-02", rb03_id),
                    ("RB03-INT-003", "2026-03-03", rb03_id),
                    ("RB03-INT-004", "2026-03-04", rb03_id),
                    ("RB03-INT-005", "2026-03-05", rb03_id),
                ],
            )


def render_pagina_inicial(usuario: Usuario, usuarios: list[Usuario]) -> None:
    st.title("🏢 Sistema ERP — Painel Principal")
    st.caption("Selecione uma das funcionalidades abaixo para iniciar.")

    # Card com informações do usuário logado + troca rápida de perfil para a apresentação (RNG-1)
    with st.container(border=True):
        st.subheader("👤 Informações do Usuário")
        opcoes = {f"{u.nome} ({u.perfil})": u.id for u in usuarios}
        labels = list(opcoes.keys())
        idx_atual = next((i for i, u in enumerate(usuarios) if u.id == usuario.id), 0)
        escolha = st.selectbox("Perfil ativo na demonstração:", options=labels, index=idx_atual)
        if opcoes[escolha] != usuario.id:
            st.session_state.usuario_id = opcoes[escolha]
            st.session_state.pop("uc08_controller", None)
            st.session_state.pop("uc02_controller", None)
            st.rerun()

        u1, u2, u3, u4 = st.columns(4)
        u1.metric("Nome", usuario.nome)
        u2.metric("Login", usuario.login)
        u3.metric("Perfil", usuario.perfil)
        u4.metric("ID", f"#{usuario.id}")

    st.markdown("### Módulos do Sistema")

    col0, col1, col2, col3 = st.columns(4)

    with col0:
        with st.container(border=True):
            st.markdown("#### 📋 Planejamento")
            st.caption("Relação de peças da BOM para o lote do mês (UC02 / EN.03).")
            if st.button("Nova demanda", type="primary", use_container_width=True):
                st.session_state.pagina_atual = "uc02"
                st.session_state.pop("uc02_controller", None)
                for chave in ("uc02_relacao", "uc02_salva", "uc02_erro", "uc02_observacoes"):
                    st.session_state.pop(chave, None)
                st.rerun()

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
            st.caption("Registro de saída e envio de estações finalizadas (UC08 / PR.06).")
            if st.button("Registrar a saída/envio da estação", type="primary", use_container_width=True):
                st.session_state.pagina_atual = "uc08"
                st.session_state.pop("uc08_controller", None)
                st.session_state.uc08_etapa = "selecao"
                st.rerun()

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

    usuarios = Usuario.listar_todos()
    if "usuario_id" not in st.session_state:
        st.session_state.usuario_id = usuarios[0].id

    usuario_logado = Usuario.buscar_por_id(st.session_state.usuario_id) or usuarios[0]

    if st.session_state.pagina_atual == "home":
        render_pagina_inicial(usuario_logado, usuarios)
    elif st.session_state.pagina_atual == "uc04":
        if st.button("← Voltar ao Painel Principal"):
            st.session_state.pagina_atual = "home"
            st.session_state.uc04_tela = "listagem"
            st.rerun()

        view = PedidoCompraView()
        controller = PedidoCompraController(view)
        view.render(controller, usuario_logado)
    elif st.session_state.pagina_atual == "uc08":
        if st.button("← Voltar ao Painel Principal"):
            st.session_state.pagina_atual = "home"
            st.session_state.pop("uc08_controller", None)
            st.rerun()

        # mantém o ExpedicaoController na sessão para segurar expedicao_em_andamento entre etapas 2 e 3
        if "uc08_controller" not in st.session_state:
            controller = ExpedicaoController(usuario_logado=usuario_logado)
            st.session_state.uc08_controller = controller
            view = ExpedicaoView(controller)
            view.acessar_expedicao()
        else:
            view = ExpedicaoView(st.session_state.uc08_controller)

        view.render()
    elif st.session_state.pagina_atual == "uc02":
        if st.button("← Voltar ao Painel Principal"):
            st.session_state.pagina_atual = "home"
            st.session_state.pop("uc02_controller", None)
            st.rerun()

        # RNG-1 (filtro de rota, transversal e fora dos diagramas do UC02): só Engenharia gera demanda
        if not usuario_logado.is_engenharia():
            st.warning("Troque para o perfil **ENGENHARIA** no Painel Principal para gerar a relação de peças.")
            return

        # o controller fica na sessão para segurar a demanda_gerada entre gerarRelacao e salvarDemanda
        if "uc02_controller" not in st.session_state:
            st.session_state.uc02_controller = GerarDemandaController(usuario_logado=usuario_logado)
        GerarDemandaView(st.session_state.uc02_controller).render()


if __name__ == "__main__":
    main()
