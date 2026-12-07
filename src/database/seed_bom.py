"""Dados de exemplo da BOM do RB-03 (RNG-3), usados pelo UC02.

Recorte da planilha RB-03-00-C (Docs/). Códigos, nomes, unidades e categorias vêm da planilha.
A coluna "P/N Up" (item pai) do CSV exportado está inconsistente, então os vínculos foram
reconstruídos pelas quantidades:
- Bobina, Trava, Mola e Tampa aparecem 25x e 10x, que são os slots do STS 55 (5x5) e do STS 25 (2x5);
- a Placa M55 tem 25 slots e a Placa M25 tem 10.

Casos cobertos para a demonstração e os testes:
- 3 níveis (estação → subconjunto → peça) para a recursão;
- as mesmas peças em dois subconjuntos (STS 55 e STS 25) para a soma (RN-3);
- uma peça inativa (Chicote Tomada ALT, versão alternativa) que não entra na relação (RN-3);
- uma peça SB medida em metros com quantidade fracionária (Perfil Aço, 2,065 m).
"""

import sqlite3

RAIZ_RB03 = "RB-03-00-C"

# (codigo, descricao, categoria, unidade, ativa)
PECAS_BOM = [
    (RAIZ_RB03, "Estação Rentbrella RB-03", "A", "UN", 1),
    ("RB-02-11-E", "Sistema Trava Sensor - 5x5 (STS 55)", "A", "UN", 1),
    ("RB-02-21-E", "Sistema Trava Sensor - 2x5 (STS 25)", "A", "UN", 1),
    ("RB-02-53-B", "Conjunto Tomada", "A", "UN", 1),
    ("RB-02-15-E", "Bobina", "B", "UN", 1),
    ("RB-02-19-C", "Trava", "B", "UN", 1),
    ("RB-02-20-C", "Mola", "B", "UN", 1),
    ("RB-02-14-C", "Tampa Trava Sensor (TTS)", "B", "UN", 1),
    ("RB-02-13-C", "Bandeja Trava Sensor 55 (BTS 55)", "B", "UN", 1),
    ("RB-02-12-C", "Placa M55", "B", "UN", 1),
    ("RB-02-100-C", "Bandeja Trava Sensor 25 (BTS 25)", "B", "UN", 1),
    ("RB-02-22-C", "Placa M25", "B", "UN", 1),
    ("RB-02-56-B", "Chicote Tomada (ALT)", "B", "UN", 0),
    ("RBE-6", "Tomada com switch", "B", "UN", 1),
    ("RBE-61", "Perfil Aço 20x20x1,2mm", "SB", "M", 1),
]

# (codigo do pai, codigo do componente, quantidade por unidade do pai)
COMPOSICAO_BOM = [
    (RAIZ_RB03, "RB-02-11-E", 4),
    (RAIZ_RB03, "RB-02-21-E", 1),
    (RAIZ_RB03, "RB-02-53-B", 1),
    (RAIZ_RB03, "RBE-61", 2.065),
    ("RB-02-11-E", "RB-02-15-E", 25),
    ("RB-02-11-E", "RB-02-19-C", 25),
    ("RB-02-11-E", "RB-02-20-C", 25),
    ("RB-02-11-E", "RB-02-14-C", 25),
    ("RB-02-11-E", "RB-02-13-C", 1),
    ("RB-02-11-E", "RB-02-12-C", 1),
    ("RB-02-21-E", "RB-02-15-E", 10),
    ("RB-02-21-E", "RB-02-19-C", 10),
    ("RB-02-21-E", "RB-02-20-C", 10),
    ("RB-02-21-E", "RB-02-14-C", 10),
    ("RB-02-21-E", "RB-02-100-C", 1),
    ("RB-02-21-E", "RB-02-22-C", 1),
    ("RB-02-53-B", "RB-02-56-B", 2),
    ("RB-02-53-B", "RBE-6", 1),
]


# idempotente: pode rodar a cada inicialização do app sem duplicar nada
def semear_bom_rb03(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """
        INSERT OR IGNORE INTO peca (codigo, descricao, categoria, unidade, estoque_minimo, ativa)
        VALUES (?, ?, ?, ?, 0, ?)
        """,
        PECAS_BOM,
    )
    conn.executemany(
        """
        INSERT OR IGNORE INTO composicao_bom (pai_id, componente_id, quantidade_por_unidade)
        SELECT pai.id, comp.id, ?
        FROM peca pai, peca comp
        WHERE pai.codigo = ? AND comp.codigo = ?
        """,
        [(qtd, pai, comp) for pai, comp, qtd in COMPOSICAO_BOM],
    )
