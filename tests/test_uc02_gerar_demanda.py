import io
from datetime import datetime

import pandas as pd
import pytest

from src.controller.gerar_demanda_controller import GerarDemandaController
from src.database import connection
from src.database.seed_bom import semear_bom_rb03
from src.model.categoria_peca import CategoriaPeca
from src.model.dao.peca_dao import PecaDAO
from src.model.entities.composicao_bom import ComposicaoBOM
from src.model.entities.demanda import Demanda
from src.model.entities.peca import Peca
from src.model.entities.revisao_bom import RevisaoBOM
from src.model.entities.usuario import Usuario
from src.model.exceptions import RegraDeNegocioException
from src.model.status_demanda import StatusDemanda
from src.view.gerar_demanda_view import GerarDemandaView

# Resultado esperado para 10 estações com a BOM de src/database/seed_bom.py (conta feita à mão)
ESPERADO_10_ESTACOES = {
    "RB-02-11-E": 40,  # STS 55: 10 × 4
    "RB-02-21-E": 10,  # STS 25: 10 × 1
    "RB-02-53-B": 10,  # Conjunto Tomada: 10 × 1
    "RBE-61": 20.65,  # Perfil Aço (m): 10 × 2,065
    "RB-02-15-E": 1100,  # Bobina: 10×4×25 (STS 55) + 10×1×10 (STS 25)
    "RB-02-19-C": 1100,  # Trava
    "RB-02-20-C": 1100,  # Mola
    "RB-02-14-C": 1100,  # Tampa Trava Sensor
    "RB-02-13-C": 40,  # BTS 55: 10×4×1
    "RB-02-12-C": 40,  # Placa M55
    "RB-02-100-C": 10,  # BTS 25: 10×1×1
    "RB-02-22-C": 10,  # Placa M25
    "RBE-6": 10,  # Tomada com switch: 10×1×1
    # RB-02-56-B (Chicote Tomada ALT) está inativa: fica fora (RN-3)
}


# --- helpers para montar BOMs em memória (sem banco) ---

def _peca(codigo: str, categoria: str = "B", ativa: bool = True) -> Peca:
    return Peca(id=None, codigo=codigo, descricao=codigo, categoria=CategoriaPeca(categoria), unidade="UN", ativa=ativa)


def _ligar(pai: Peca, componente: Peca, quantidade: float) -> None:
    pai.componentes.append(ComposicaoBOM(componente, quantidade))


def _revisao() -> RevisaoBOM:
    return RevisaoBOM(numero=1, data_hora=datetime(2026, 1, 10, 10, 0), justificativa="Revisão inicial", id=1)


def _por_codigo(necessidades) -> dict:
    return {peca.get_codigo(): qtd for peca, qtd in necessidades.items()}


# --- RN-3: explosão da BOM na Peca ---

def test_rn3_multiplica_em_varios_niveis():
    raiz, sub, folha = _peca("RAIZ", "A"), _peca("SUB", "A"), _peca("FOLHA")
    _ligar(raiz, sub, 3)
    _ligar(sub, folha, 5)

    assert _por_codigo(raiz.explodir(2)) == {"SUB": 6, "FOLHA": 30}


def test_rn3_soma_peca_que_aparece_em_mais_de_um_subconjunto():
    raiz, sub1, sub2, parafuso = _peca("RAIZ", "A"), _peca("SUB1", "A"), _peca("SUB2", "A"), _peca("PARAFUSO")
    _ligar(raiz, sub1, 1)
    _ligar(raiz, sub2, 2)
    _ligar(sub1, parafuso, 4)
    _ligar(sub2, parafuso, 3)

    assert _por_codigo(raiz.explodir(1))["PARAFUSO"] == 4 + 2 * 3


def test_rn3_soma_mesmo_com_instancias_diferentes_da_mesma_peca():
    # Peca é chave do Map<Peca, Double> pelo código, não pela identidade do objeto
    raiz, sub1, sub2 = _peca("RAIZ", "A"), _peca("SUB1", "A"), _peca("SUB2", "A")
    _ligar(raiz, sub1, 1)
    _ligar(raiz, sub2, 1)
    _ligar(sub1, _peca("PARAFUSO"), 1)
    _ligar(sub2, _peca("PARAFUSO"), 1)

    assert _por_codigo(raiz.explodir(1))["PARAFUSO"] == 2


def test_rn3_ignora_peca_inativa_e_a_subarvore_de_subconjunto_inativo():
    raiz, sub_inativo, filha, inativa = (
        _peca("RAIZ", "A"), _peca("SUB_OLD", "A", ativa=False), _peca("FILHA"), _peca("OLD", ativa=False)
    )
    _ligar(raiz, sub_inativo, 1)
    _ligar(sub_inativo, filha, 10)
    _ligar(raiz, inativa, 1)

    assert raiz.explodir(5) == {}


def test_rn3_peca_comprada_nao_e_montada():
    assert _peca("X", "A").is_montada()
    assert not _peca("X", "B").is_montada()
    assert not _peca("X", "SB").is_montada()


# --- RN-2 / E1 e E2 na Demanda ---

@pytest.mark.parametrize("quantidade", [0, -1, 2.5, True, "10"])
def test_e1_quantidade_invalida(quantidade):
    with pytest.raises(RegraDeNegocioException, match="Quantidade inválida"):
        Demanda("12/2026", quantidade, _revisao())


def test_e2_bom_sem_componentes_ativos():
    raiz = _peca("RAIZ", "A")
    _ligar(raiz, _peca("OLD", ativa=False), 1)

    with pytest.raises(RegraDeNegocioException, match="Não há BOM"):
        Demanda("12/2026", 10, _revisao()).gerar_relacao(raiz)


def test_e2_sem_raiz_na_bom():
    with pytest.raises(RegraDeNegocioException, match="UC01"):
        Demanda("12/2026", 10, _revisao()).gerar_relacao(None)


def test_rn5_registrar_deixa_demanda_em_aberto():
    raiz = _peca("RAIZ", "A")
    _ligar(raiz, _peca("P1"), 2)
    demanda = Demanda("12/2026", 3, _revisao())
    demanda.gerar_relacao(raiz)
    usuario = Usuario(1, "Engenheiro", "ENGENHARIA")

    demanda.registrar("  lote de natal  ", usuario)

    assert demanda.status == StatusDemanda.EM_ABERTO
    assert demanda.usuario is usuario
    assert demanda.observacoes == "lote de natal"
    assert demanda.data_hora is not None


# --- integração: Controller + DAOs + SQLite (banco temporário) ---

@pytest.fixture
def banco_temp(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "erp_test.db")
    connection.criar_tabelas()
    with connection.get_connection() as conn:
        conn.executemany(
            "INSERT INTO usuario (nome, login, senha, perfil) VALUES (?, ?, ?, ?)",
            [
                ("Engenheiro de Produto", "engenharia", "1234", "ENGENHARIA"),
                ("Analista de Compras", "compras", "1234", "COMPRAS"),
            ],
        )
        conn.execute(
            "INSERT INTO revisao_bom (numero, data_hora, justificativa) VALUES (1, '2026-01-10T10:00:00', 'Revisão inicial')"
        )
        semear_bom_rb03(conn)
        # peça comprada solta (como as do UC04): não pode ser confundida com a raiz
        conn.execute(
            "INSERT INTO peca (codigo, descricao, categoria, unidade) VALUES ('PEC-001', 'Rolamento', 'B', 'UN')"
        )
    return tmp_path


def _engenharia() -> Usuario:
    with connection.get_connection() as conn:
        r = conn.execute("SELECT * FROM usuario WHERE perfil = 'ENGENHARIA'").fetchone()
    return Usuario(r["id"], r["nome"], r["perfil"], r["login"])


def test_buscar_raiz_encontra_a_estacao_rb03(banco_temp):
    raiz = PecaDAO().buscar_raiz()
    assert raiz.get_codigo() == "RB-03-00-C"
    assert len(raiz.componentes) == 4


def test_fluxo_principal_gera_relacao_com_a_bom_do_seed(banco_temp):
    ctrl = GerarDemandaController(usuario_logado=_engenharia())

    demanda = ctrl.gerar_relacao("12/2026", 10)

    obtido = {i.get_peca().get_codigo(): i.get_quantidade_necessaria() for i in demanda.get_itens()}
    assert obtido == ESPERADO_10_ESTACOES
    assert demanda.get_revisao_bom().get_numero() == 1
    assert ctrl.demanda_gerada is demanda


def test_a2_nova_geracao_substitui_a_anterior(banco_temp):
    ctrl = GerarDemandaController(usuario_logado=_engenharia())
    ctrl.gerar_relacao("12/2026", 10)

    nova = ctrl.gerar_relacao("12/2026", 1)

    assert ctrl.demanda_gerada is nova
    assert {i.get_peca().get_codigo(): i.get_quantidade_necessaria() for i in nova.get_itens()}["RB-02-15-E"] == 110


def test_rn3_usa_a_revisao_vigente(banco_temp):
    with connection.get_connection() as conn:
        conn.execute(
            "INSERT INTO revisao_bom (numero, data_hora, justificativa) VALUES (2, '2026-06-01T08:00:00', 'Troca da mola')"
        )
    demanda = GerarDemandaController(usuario_logado=_engenharia()).gerar_relacao("12/2026", 1)
    assert demanda.get_revisao_bom().get_numero() == 2


def test_e2_no_banco_quando_todos_os_componentes_estao_inativos(banco_temp):
    with connection.get_connection() as conn:
        conn.execute("UPDATE peca SET ativa = 0 WHERE codigo <> 'RB-03-00-C'")

    ctrl = GerarDemandaController(usuario_logado=_engenharia())
    with pytest.raises(RegraDeNegocioException, match="Não há BOM"):
        ctrl.gerar_relacao("12/2026", 10)
    assert ctrl.demanda_gerada is None


def test_salvar_sem_gerar_relacao(banco_temp):
    with pytest.raises(RegraDeNegocioException):
        GerarDemandaController(usuario_logado=_engenharia()).salvar_demanda("")


def test_rn5_salvar_registra_demanda_e_itens(banco_temp):
    usuario = _engenharia()
    ctrl = GerarDemandaController(usuario_logado=usuario)
    ctrl.gerar_relacao("12/2026", 10)

    ctrl.salvar_demanda("Lote de dezembro")

    with connection.get_connection() as conn:
        d = conn.execute("SELECT * FROM demanda").fetchone()
        itens = conn.execute(
            """
            SELECT p.codigo, i.quantidade_necessaria FROM item_demanda i
            JOIN peca p ON p.id = i.peca_id WHERE i.demanda_id = ?
            """,
            (d["id"],),
        ).fetchall()
    assert ctrl.demanda_gerada.id == d["id"]
    assert (d["mes_ano"], d["quantidade_estacoes"], d["status"]) == ("12/2026", 10, "EM_ABERTO")
    assert (d["usuario_id"], d["observacoes"]) == (usuario.id, "Lote de dezembro")
    assert {r["codigo"]: r["quantidade_necessaria"] for r in itens} == ESPERADO_10_ESTACOES


def test_rn5_bom_congelada_alteracao_posterior_nao_muda_demanda(banco_temp):
    ctrl = GerarDemandaController(usuario_logado=_engenharia())
    ctrl.gerar_relacao("12/2026", 10)
    ctrl.salvar_demanda("")

    with connection.get_connection() as conn:
        conn.execute("UPDATE composicao_bom SET quantidade_por_unidade = 99")
        salvo = conn.execute(
            "SELECT SUM(quantidade_necessaria) AS total FROM item_demanda WHERE demanda_id = ?",
            (ctrl.demanda_gerada.id,),
        ).fetchone()["total"]
    assert salvo == pytest.approx(sum(ESPERADO_10_ESTACOES.values()))


def test_rn5_transacao_falha_nao_grava_nada(banco_temp):
    ctrl = GerarDemandaController(usuario_logado=_engenharia())
    demanda = ctrl.gerar_relacao("12/2026", 10)
    demanda.get_itens()[0].get_peca().id = 999_999  # peça inexistente: a FK recusa o item no meio da transação

    with pytest.raises(Exception):
        ctrl.salvar_demanda("")

    with connection.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM demanda").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM item_demanda").fetchone()[0] == 0
    assert demanda.id is None


def test_uc04_enxerga_a_demanda_registrada_no_uc02(banco_temp):
    ctrl = GerarDemandaController(usuario_logado=_engenharia())
    ctrl.gerar_relacao("12/2026", 10)
    ctrl.salvar_demanda("")
    demanda_id = ctrl.demanda_gerada.id

    em_aberto = Demanda.listar_demandas_em_aberto()
    carregada = Demanda.buscar_por_id(demanda_id)
    faltantes = {i.peca.codigo: i.quantidade for i in carregada.buscar_itens_faltantes_compra()}

    assert [d.id for d in em_aberto] == [demanda_id]
    assert carregada.codigo == f"DEM-{demanda_id:03d} (12/2026)"
    assert carregada.status == "EM_ABERTO"
    # o UC04 só compra B e SB: os subconjuntos (A) ficam para a ordem de montagem
    assert "RB-02-11-E" not in faltantes and faltantes["RB-02-15-E"] == 1100


# --- A1 / RN-6: exportação gerada na View ---

def test_a1_exportacao_csv_e_xlsx(banco_temp):
    demanda = GerarDemandaController(usuario_logado=_engenharia()).gerar_relacao("12/2026", 10)

    csv = GerarDemandaView._gerar_csv(demanda).decode("utf-8-sig")
    planilha = pd.read_excel(io.BytesIO(GerarDemandaView._gerar_xlsx(demanda)), sheet_name="Relação de peças")

    assert csv.splitlines()[0] == "Código;Descrição;Categoria;Unidade;Quantidade necessária"
    assert "RBE-61;Perfil Aço 20x20x1,2mm;SB — Comprada (sob especificação);M;20,65" in csv
    assert len(planilha) == len(ESPERADO_10_ESTACOES)
    assert GerarDemandaView._nome_arquivo(demanda) == "relacao_pecas_2026-12_10est_bom-rev1"
