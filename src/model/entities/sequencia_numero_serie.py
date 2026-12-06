from typing import List


# «entity» contador global do número de série (no conceitual fica solta; ninguém reusa serial — RN-3)
class SequenciaNumeroSerie:
    def __init__(self, formato: str = "RB03-{:05d}", ultimo_numero: int = 0):
        self.formato = formato
        self.ultimo_numero = ultimo_numero

    # gera os próximos N números sequenciais sem repetir (ex.: RB03-00001, RB03-00002...)
    def gerar_proximos(self, quantidade: int) -> List[str]:
        if quantidade <= 0:
            return []
        numeros: List[str] = []
        for _ in range(quantidade):
            self.ultimo_numero += 1
            numeros.append(self.formato.format(self.ultimo_numero))
        return numeros
