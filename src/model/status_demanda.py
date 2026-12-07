from enum import StrEnum


# «enumeration» StatusDemanda: os mesmos textos do CHECK da tabela demanda, sem tradução entre banco e código
class StatusDemanda(StrEnum):
    EM_ABERTO = "EM_ABERTO"
    LIBERADA = "LIBERADA"
    CONCLUIDA = "CONCLUIDA"
