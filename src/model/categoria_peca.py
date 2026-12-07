from enum import StrEnum


# «enumeration» CategoriaPeca (RNG-2): categoria fixa da peça, define o destino no planejamento.
class CategoriaPeca(StrEnum):
    A = "A"  # montada (subconjunto ou a própria estação) — atendida por ordem de montagem
    M = "M"  # fabricada — atendida por ordem de fabricação
    B = "B"  # comprada de catálogo — atendida por pedido de compra
    SB = "SB"  # comprada sob especificação — atendida pelo mesmo pedido de compra das B
