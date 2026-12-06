import logging
import sqlite3
from datetime import date
from typing import List

from src.database.connection import get_connection
from src.model.entities.expedicao import Expedicao
from src.model.entities.peca import Peca
from src.model.entities.produto_acabado import ProdutoAcabado
from src.model.entities.sequencia_numero_serie import SequenciaNumeroSerie
from src.model.entities.usuario import Usuario
from src.model.exceptions import PersistenciaException, ProdutoJaExpedidoException
from src.model.status_produto import StatusProduto

logger = logging.getLogger(__name__)


# «dao» (Data Access Object): isola todo SQL e garante transação atômica da expedição (zero SQL na entidade/View)
class ExpedicaoDAO:
    # carrega o contador global atual de números de série do banco (RN-3)
    def carregar_sequencia(self) -> SequenciaNumeroSerie:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT formato, ultimo_numero FROM sequencia_numero_serie WHERE id = 1"
            ).fetchone()
        if not row:
            return SequenciaNumeroSerie()
        return SequenciaNumeroSerie(formato=row["formato"], ultimo_numero=row["ultimo_numero"])

    # transação atômica única: ou grava tudo junto ou faz rollback pra não queimar número de série (E2 / E3)
    def salvar(self, expedicao: Expedicao, sequencia: SequenciaNumeroSerie) -> None:
        conn = get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")

            # checagem definitiva contra concorrência (E2): verifica no banco se alguém já expediu alguma máquina
            ids = [p.id for p in expedicao.produtos if p.id is not None]
            placeholders = ",".join("?" for _ in ids)
            rows = conn.execute(
                f"SELECT id, status FROM produto_acabado WHERE id IN ({placeholders})",
                tuple(ids),
            ).fetchall()
            status_no_banco = {r["id"]: r["status"] for r in rows}

            indisponiveis = [
                p
                for p in expedicao.produtos
                if status_no_banco.get(p.id) != StatusProduto.AGUARDANDO_EXPEDICAO.value
            ]
            if indisponiveis:
                conn.rollback()
                raise ProdutoJaExpedidoException(indisponiveis)

            # 1) grava cabeçalho da expedição
            cursor = conn.execute(
                """
                INSERT INTO expedicao (destino_final, data_expedicao, observacoes, usuario_id)
                VALUES (?, ?, ?, ?)
                """,
                (
                    expedicao.destino_final,
                    expedicao.data_expedicao.isoformat() if expedicao.data_expedicao else "",
                    expedicao.observacoes,
                    expedicao.usuario.id,
                ),
            )
            expedicao_id = cursor.lastrowid

            # 2) atualiza cada máquina com status EXPEDIDO e numero_serie UNIQUE (conflito cai no E3)
            for produto in expedicao.produtos:
                conn.execute(
                    """
                    UPDATE produto_acabado
                    SET status = ?, numero_serie = ?, expedicao_id = ?
                    WHERE id = ?
                    """,
                    (
                        produto.status.value,
                        produto.numero_serie,
                        expedicao_id,
                        produto.id,
                    ),
                )

            # 3) avança o contador global da sequência dentro da mesma transação (RN-3)
            conn.execute(
                "UPDATE sequencia_numero_serie SET ultimo_numero = ? WHERE id = 1",
                (sequencia.ultimo_numero,),
            )

            # 4) registra a movimentação de saída por expedição no histórico de estoque (RN-4)
            if expedicao.movimentacao is not None:
                mov = expedicao.movimentacao
                mov.documento_origem = f"EXP-{expedicao_id}"
                mov_cursor = conn.execute(
                    """
                    INSERT INTO movimentacao_estoque (
                        data_hora, tipo, quantidade, documento_origem, peca_id, usuario_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mov.data_hora.isoformat(),
                        mov.tipo,
                        mov.quantidade,
                        mov.documento_origem,
                        mov.peca.id,
                        mov.usuario.id,
                    ),
                )
                mov.id = mov_cursor.lastrowid

            conn.commit()
            expedicao.id = expedicao_id

        except ProdutoJaExpedidoException:
            raise
        except sqlite3.Error as exc:
            # rollback total + log (E3 / RNG-2): desfaz tudo no banco e nenhum número de série é consumido
            conn.rollback()
            logger.error("Erro de persistência ao salvar expedição (rollback realizado): %s", exc)
            raise PersistenciaException(
                f"Conflito ao registrar a expedição (transação desfeita; nenhum número de série foi consumido): {exc}"
            ) from exc
        finally:
            conn.close()

    # consulta auxiliar para exibir histórico das expedições já realizadas na tela
    def listar_expedicoes(self) -> List[Expedicao]:
        with get_connection() as conn:
            exp_rows = conn.execute(
                """
                SELECT e.id, e.destino_final, e.data_expedicao, e.observacoes,
                       u.id AS usuario_id, u.nome AS usuario_nome, u.perfil AS usuario_perfil, u.login AS usuario_login
                FROM expedicao e
                JOIN usuario u ON u.id = e.usuario_id
                ORDER BY e.id DESC
                """
            ).fetchall()

            expedicoes: List[Expedicao] = []
            for r in exp_rows:
                prod_rows = conn.execute(
                    """
                    SELECT pa.id, pa.identificador_interno, pa.data_montagem, pa.status, pa.numero_serie,
                           p.id AS peca_id, p.codigo AS peca_codigo, p.descricao AS peca_descricao,
                           p.categoria AS peca_categoria, p.unidade AS peca_unidade,
                           p.estoque_minimo AS peca_estoque_minimo
                    FROM produto_acabado pa
                    JOIN peca p ON p.id = pa.peca_id
                    WHERE pa.expedicao_id = ?
                    ORDER BY pa.numero_serie
                    """,
                    (r["id"],),
                ).fetchall()

                produtos = [
                    ProdutoAcabado(
                        id=pr["id"],
                        identificador_interno=pr["identificador_interno"],
                        data_montagem=date.fromisoformat(pr["data_montagem"]),
                        status=StatusProduto(pr["status"]),
                        numero_serie=pr["numero_serie"],
                        peca=Peca(
                            pr["peca_id"],
                            pr["peca_codigo"],
                            pr["peca_descricao"],
                            pr["peca_categoria"],
                            pr["peca_unidade"],
                            pr["peca_estoque_minimo"],
                        ),
                    )
                    for pr in prod_rows
                ]

                expedicoes.append(
                    Expedicao(
                        id=r["id"],
                        produtos=produtos,
                        destino_final=r["destino_final"],
                        data_expedicao=date.fromisoformat(r["data_expedicao"]),
                        observacoes=r["observacoes"] or "",
                        usuario=Usuario(r["usuario_id"], r["usuario_nome"], r["usuario_perfil"], r["usuario_login"]),
                    )
                )
        return expedicoes
