from datetime import date

import pytest

from src.controller.expedicao_controller import ExpedicaoController
from src.database import connection
from src.model.dao.expedicao_dao import ExpedicaoDAO
from src.model.dao.produto_acabado_dao import ProdutoAcabadoDAO
from src.model.entities.sequencia_numero_serie import SequenciaNumeroSerie
from src.model.entities.usuario import Usuario
from src.model.exceptions import (
    PersistenciaException,
    ProdutoJaExpedidoException,
    RegraDeNegocioException,
)
from src.model.status_produto import StatusProduto


@pytest.fixture
def banco_temp(tmp_path, monkeypatch):
    # redireciona o SQLite para um arquivo temporário isolado por teste
    db_file = tmp_path / "erp_test.db"
    monkeypatch.setattr(connection, "DB_PATH", db_file)
    connection.criar_tabelas()

    with connection.get_connection() as conn:
        conn.executemany(
            "INSERT INTO usuario (nome, login, senha, perfil) VALUES (?, ?, ?, ?)",
            [
                ("Analista de Compras", "compras", "1234", "COMPRAS"),
                ("Operador de Produção", "producao", "1234", "PRODUCAO"),
            ],
        )
        conn.execute(
            """
            INSERT INTO peca (codigo, descricao, categoria, unidade, estoque_minimo, ativa)
            VALUES ('RB-03-00-C', 'Estação Rentbrella RB-03', 'A', 'UN', 0, 1)
            """
        )
        peca_id = conn.execute("SELECT id FROM peca WHERE codigo = 'RB-03-00-C'").fetchone()["id"]
        conn.execute(
            "INSERT INTO sequencia_numero_serie (id, formato, ultimo_numero) VALUES (1, 'RB03-{:05d}', 0)"
        )
        conn.executemany(
            """
            INSERT INTO produto_acabado (identificador_interno, data_montagem, status, numero_serie, peca_id)
            VALUES (?, ?, 'AGUARDANDO_EXPEDICAO', NULL, ?)
            """,
            [
                ("RB03-INT-001", "2026-03-01", peca_id),
                ("RB03-INT-002", "2026-03-02", peca_id),
                ("RB03-INT-003", "2026-03-03", peca_id),
            ],
        )
    return db_file


def _usuario_producao() -> Usuario:
    with connection.get_connection() as conn:
        row = conn.execute("SELECT * FROM usuario WHERE perfil = 'PRODUCAO'").fetchone()
    return Usuario(row["id"], row["nome"], row["perfil"], row["login"])


def _usuario_compras() -> Usuario:
    with connection.get_connection() as conn:
        row = conn.execute("SELECT * FROM usuario WHERE perfil = 'COMPRAS'").fetchone()
    return Usuario(row["id"], row["nome"], row["perfil"], row["login"])


def test_fluxo_principal_expedicao(banco_temp):
    ctrl = ExpedicaoController(usuario_logado=_usuario_producao())

    # Operação 1: listar produtos aguardando expedição
    disponiveis = ctrl.listar_produtos_aguardando()
    assert len(disponiveis) == 3

    # Operação 2: informar dados válidos e conferir expedição em andamento
    expedicao = ctrl.informar_expedicao(
        ids_produtos=[disponiveis[0].id, disponiveis[1].id],
        destino="Shopping Iguatemi — São Carlos/SP",
        data_expedicao=date(2026, 3, 20),
        observacoes="Entrega na doca lateral",
    )
    assert ctrl.expedicao_em_andamento is expedicao
    assert expedicao.get_quantidade() == 2

    # Operação 3: confirmar expedição (atribui seriais sequenciais, muda status e registra saída)
    confirmada = ctrl.confirmar_expedicao()
    assert confirmada.id is not None
    assert [p.numero_serie for p in confirmada.produtos] == ["RB03-00001", "RB03-00002"]
    assert all(p.status == StatusProduto.EXPEDIDO for p in confirmada.produtos)
    assert confirmada.movimentacao is not None
    assert confirmada.movimentacao.tipo == "SAIDA_EXPEDICAO"
    assert confirmada.movimentacao.quantidade == 2
    assert ctrl.expedicao_em_andamento is None

    # confere persistência real no SQLite
    restantes = ProdutoAcabadoDAO().listar_por_status(StatusProduto.AGUARDANDO_EXPEDICAO)
    assert len(restantes) == 1
    assert restantes[0].identificador_interno == "RB03-INT-003"
    assert ExpedicaoDAO().carregar_sequencia().ultimo_numero == 2

    with connection.get_connection() as conn:
        movs = conn.execute("SELECT * FROM movimentacao_estoque").fetchall()
    assert len(movs) == 1
    assert movs[0]["tipo"] == "SAIDA_EXPEDICAO"
    assert movs[0]["quantidade"] == 2


def test_bloqueio_perfil_nao_producao(banco_temp):
    ctrl = ExpedicaoController(usuario_logado=_usuario_compras())
    with pytest.raises(RegraDeNegocioException):
        ctrl.listar_produtos_aguardando()


def test_e1_campos_obrigatorios_vazios(banco_temp):
    ctrl = ExpedicaoController(usuario_logado=_usuario_producao())
    disponiveis = ctrl.listar_produtos_aguardando()

    with pytest.raises(RegraDeNegocioException):
        ctrl.informar_expedicao([], "Destino X", date(2026, 3, 20))

    with pytest.raises(RegraDeNegocioException):
        ctrl.informar_expedicao([disponiveis[0].id], "   ", date(2026, 3, 20))

    with pytest.raises(RegraDeNegocioException):
        ctrl.informar_expedicao([disponiveis[0].id], "Destino X", None)

    assert ctrl.expedicao_em_andamento is None


def test_e2_maquina_ja_expedida_por_outro_usuario(banco_temp):
    # herança do diagrama de classes: ProdutoJaExpedidoException é filha de RegraDeNegocioException
    assert issubclass(ProdutoJaExpedidoException, RegraDeNegocioException)

    ctrl = ExpedicaoController(usuario_logado=_usuario_producao())
    disponiveis = ctrl.listar_produtos_aguardando()

    ctrl.informar_expedicao(
        ids_produtos=[disponiveis[0].id, disponiveis[1].id],
        destino="Cliente A",
        data_expedicao=date(2026, 3, 21),
    )

    # simula outro usuário expedindo a primeira máquina antes da confirmação
    with connection.get_connection() as conn:
        conn.execute(
            "UPDATE produto_acabado SET status = 'EXPEDIDO', numero_serie = 'RB03-99999' WHERE id = ?",
            (disponiveis[0].id,),
        )

    with pytest.raises(ProdutoJaExpedidoException) as exc_info:
        ctrl.confirmar_expedicao()

    assert [p.id for p in exc_info.value.produtos] == [disponiveis[0].id]
    # reabrirSemProdutos removeu a indisponível e não consumiu nenhum serial
    assert ctrl.expedicao_em_andamento is not None
    assert [p.id for p in ctrl.expedicao_em_andamento.produtos] == [disponiveis[1].id]
    assert ctrl.expedicao_em_andamento.produtos[0].status == StatusProduto.AGUARDANDO_EXPEDICAO
    assert ExpedicaoDAO().carregar_sequencia().ultimo_numero == 0

    # nova confirmação do usuário deve expedir apenas a máquina restante com RB03-00001
    confirmada = ctrl.confirmar_expedicao()
    assert [p.numero_serie for p in confirmada.produtos] == ["RB03-00001"]
    assert ExpedicaoDAO().carregar_sequencia().ultimo_numero == 1


def test_e3_conflito_numero_serie_faz_rollback_total(banco_temp, caplog):
    # simula serial RB03-00001 já ocupado no banco para forçar conflito UNIQUE na transação
    with connection.get_connection() as conn:
        peca_id = conn.execute("SELECT id FROM peca WHERE codigo = 'RB-03-00-C'").fetchone()["id"]
        conn.execute(
            """
            INSERT INTO produto_acabado (identificador_interno, data_montagem, status, numero_serie, peca_id)
            VALUES ('RB03-INT-ANTIGA', '2026-02-01', 'EXPEDIDO', 'RB03-00001', ?)
            """,
            (peca_id,),
        )

    ctrl = ExpedicaoController(
        usuario_logado=_usuario_producao(),
        sequencia=SequenciaNumeroSerie(formato="RB03-{:05d}", ultimo_numero=0),
    )
    disponiveis = ctrl.listar_produtos_aguardando()
    ctrl.informar_expedicao(
        ids_produtos=[disponiveis[0].id, disponiveis[1].id],
        destino="Cliente B",
        data_expedicao=date(2026, 3, 22),
    )

    with caplog.at_level("ERROR"):
        with pytest.raises(PersistenciaException):
            ctrl.confirmar_expedicao()

    # verifica rollback completo e registro no log (E3 / RNG-2): nenhum serial consumido
    assert any("rollback realizado" in rec.message for rec in caplog.records)
    assert ExpedicaoDAO().carregar_sequencia().ultimo_numero == 0
    assert ctrl.sequencia.ultimo_numero == 0
    assert len(ProdutoAcabadoDAO().listar_por_status(StatusProduto.AGUARDANDO_EXPEDICAO)) == 3
    with connection.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM expedicao").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM movimentacao_estoque").fetchone()[0] == 0


def test_a1_desistencia_no_resumo(banco_temp):
    ctrl = ExpedicaoController(usuario_logado=_usuario_producao())
    disponiveis = ctrl.listar_produtos_aguardando()

    ctrl.informar_expedicao(
        ids_produtos=[disponiveis[0].id],
        destino="Cliente C",
        data_expedicao=date(2026, 3, 23),
    )
    ctrl.desistir_expedicao()

    assert ctrl.expedicao_em_andamento is None
    assert ExpedicaoDAO().carregar_sequencia().ultimo_numero == 0
    assert len(ProdutoAcabadoDAO().listar_por_status(StatusProduto.AGUARDANDO_EXPEDICAO)) == 3


def test_rn5_geracao_comprovante_pdf_na_view(banco_temp):
    # garante que a View gera PDF válido com acentos em português (RN-5 — apresentação na View)
    from src.view.expedicao_view import ExpedicaoView

    ctrl = ExpedicaoController(usuario_logado=_usuario_producao())
    disponiveis = ctrl.listar_produtos_aguardando()
    ctrl.informar_expedicao(
        ids_produtos=[disponiveis[0].id],
        destino="Estação Sé — São Paulo/SP (portão principal)",
        data_expedicao=date(2026, 3, 25),
        observacoes="Atenção: conferir numeração na entrega.",
    )
    confirmada = ctrl.confirmar_expedicao()

    pdf_bytes = ExpedicaoView._gerar_comprovante_pdf_bytes(confirmada)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500
