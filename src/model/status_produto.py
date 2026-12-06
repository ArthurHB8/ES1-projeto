from enum import Enum


# estereótipo «enumeration» do diagrama de classes: lista fechada de estados da máquina pronta
class StatusProduto(Enum):
    AGUARDANDO_EXPEDICAO = "AGUARDANDO_EXPEDICAO"
    EXPEDIDO = "EXPEDIDO"
