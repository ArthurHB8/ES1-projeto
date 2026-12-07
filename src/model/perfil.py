from enum import StrEnum


# «enumeration» Perfil (RNG-1): perfis fixos de usuário. StrEnum faz Perfil.COMPRAS == "COMPRAS",
# então o código que compara o perfil com texto continua funcionando.
class Perfil(StrEnum):
    ENGENHARIA = "ENGENHARIA"
    COMPRAS = "COMPRAS"
    PRODUCAO = "PRODUCAO"
