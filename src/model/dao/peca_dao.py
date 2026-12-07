from contextlib import closing
from typing import Dict, Optional, Set

from src.database.connection import get_connection
from src.model.categoria_peca import CategoriaPeca
from src.model.entities.composicao_bom import ComposicaoBOM
from src.model.entities.peca import Peca


# «dao» PecaDAO: monta a estrutura da BOM em memória para a explosão do UC02
class PecaDAO:
    # Carrega todas as peças e todos os vínculos com 2 consultas e liga os objetos em memória
    # (uma consulta por nível da árvore seria o problema "N+1"). Cada peça vira um único objeto,
    # então a Bobina usada em dois subconjuntos é a mesma instância nos dois ramos.
    def buscar_raiz(self) -> Optional[Peca]:
        with closing(get_connection()) as conn:
            linhas_peca = conn.execute("SELECT * FROM peca ORDER BY id").fetchall()
            linhas_bom = conn.execute(
                """
                SELECT pai_id, componente_id, quantidade_por_unidade
                FROM composicao_bom
                ORDER BY pai_id, componente_id
                """
            ).fetchall()

        pecas: Dict[int, Peca] = {
            r["id"]: Peca(
                id=r["id"],
                codigo=r["codigo"],
                descricao=r["descricao"],
                categoria=CategoriaPeca(r["categoria"]),
                unidade=r["unidade"],
                estoque_minimo=r["estoque_minimo"],
                ativa=bool(r["ativa"]),
            )
            for r in linhas_peca
        }

        ids_com_pai: Set[int] = set()
        for r in linhas_bom:
            pai = pecas[r["pai_id"]]
            componente = pecas[r["componente_id"]]
            pai.componentes.append(ComposicaoBOM(componente, r["quantidade_por_unidade"]))
            ids_com_pai.add(componente.id)

        # RNG-3: a estação RB-03 é o item raiz da BOM — a peça montada (A) que não tem item pai
        for peca in pecas.values():
            if peca.is_montada() and peca.id not in ids_com_pai:
                return peca
        return None
