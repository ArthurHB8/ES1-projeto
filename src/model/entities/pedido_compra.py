from datetime import date, datetime
from typing import List, Optional
from fpdf import FPDF

from src.database.connection import get_connection
from src.model.entities.demanda import Demanda
from src.model.entities.fornecedor import Fornecedor
from src.model.entities.item_pedido_compra import ItemPedidoCompra
from src.model.entities.peca import Peca
from src.model.entities.pedido_compra_dto import PedidoCompraDTO
from src.model.entities.usuario import Usuario


class PedidoCompra:
    def __init__(
        self,
        dto: Optional[PedidoCompraDTO],
        demanda: Optional[Demanda],
        fornecedor: Optional[Fornecedor],
        responsavel: Usuario,
    ):
        self.id: Optional[int] = None
        self.numero: str = ""
        self.status: str = "RASCUNHO"
        self.data_emissao: Optional[datetime] = None
        self.data_prevista_entrega: Optional[date] = dto.data_prevista_entrega if dto else None
        self.observacoes: str = dto.observacoes if dto else ""
        self.demanda: Optional[Demanda] = demanda
        self.fornecedor: Optional[Fornecedor] = fornecedor
        self.responsavel: Usuario = responsavel
        self.itens: List[ItemPedidoCompra] = []

    def adicionar_item(self, peca: Peca, qtd: float) -> ItemPedidoCompra:
        item = ItemPedidoCompra(peca=peca, quantidade=qtd)
        if not item.validar_quantidade():
            raise ValueError(f"Quantidade inválida para a peça {peca.codigo} ({peca.descricao}).")
        self.itens.append(item)
        return item

    def validar_dados(self) -> bool:
        if self.fornecedor is None:
            return False
        if self.data_prevista_entrega is None or self.data_prevista_entrega < date.today():
            return False
        if not self.itens:
            return False
        return True

    def emitir(self) -> None:
        self.data_emissao = datetime.now()
        self.status = "EMITIDO"
        if not self.numero:
            self.numero = f"PC-{self.data_emissao.strftime('%Y%m%d%H%M%S')}"

    def salvar(self) -> "PedidoCompra":
        with get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO pedido_compra (
                    numero, status, data_emissao, data_prevista_entrega,
                    observacoes, demanda_id, fornecedor_id, usuario_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.numero,
                    self.status,
                    self.data_emissao.isoformat() if self.data_emissao else datetime.now().isoformat(),
                    self.data_prevista_entrega.isoformat() if self.data_prevista_entrega else "",
                    self.observacoes,
                    self.demanda.id if self.demanda else None,
                    self.fornecedor.id,
                    self.responsavel.id,
                ),
            )
            self.id = cursor.lastrowid

            for item in self.itens:
                item_cursor = conn.execute(
                    """
                    INSERT INTO item_pedido_compra (pedido_compra_id, peca_id, quantidade)
                    VALUES (?, ?, ?)
                    """,
                    (self.id, item.peca.id, item.quantidade),
                )
                item.id = item_cursor.lastrowid

        return self

    def gerar_espelho_pdf(self) -> bytes:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, f"Espelho do Pedido de Compra - {self.numero}", ln=True)

        pdf.set_font("Helvetica", "", 11)
        pdf.ln(4)
        pdf.cell(0, 8, f"Status: {self.status}", ln=True)
        pdf.cell(0, 8, f"Data de Emissao: {self.data_emissao.strftime('%d/%m/%Y %H:%M') if self.data_emissao else '-'}", ln=True)
        pdf.cell(0, 8, f"Previsao de Entrega: {self.data_prevista_entrega.strftime('%d/%m/%Y') if self.data_prevista_entrega else '-'}", ln=True)
        pdf.cell(0, 8, f"Fornecedor: {self.fornecedor.razao_social} (CNPJ: {self.fornecedor.cnpj})", ln=True)
        pdf.cell(0, 8, f"Responsavel: {self.responsavel.nome}", ln=True)
        if self.demanda:
            pdf.cell(0, 8, f"Demanda Vinculada: {self.demanda.codigo}", ln=True)
        if self.observacoes:
            pdf.multi_cell(0, 8, f"Observacoes: {self.observacoes}")

        pdf.ln(6)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Itens do Pedido:", ln=True)
        pdf.set_font("Helvetica", "", 11)
        for idx, item in enumerate(self.itens, start=1):
            pdf.cell(
                0,
                8,
                f"{idx}. [{item.peca.codigo}] {item.peca.descricao} - Qtd: {item.quantidade} {item.peca.unidade}",
                ln=True,
            )

        return bytes(pdf.output())

    @staticmethod
    def _construir_de_row(row, conn) -> "PedidoCompra":
        demanda = Demanda.buscar_por_id(row["demanda_id"]) if row["demanda_id"] else None
        fornecedor = Fornecedor.buscar_por_id(row["fornecedor_id"])
        responsavel = Usuario.buscar_por_id(row["usuario_id"])

        pedido = PedidoCompra(None, demanda, fornecedor, responsavel)
        pedido.id = row["id"]
        pedido.numero = row["numero"]
        pedido.status = row["status"]
        pedido.data_emissao = datetime.fromisoformat(row["data_emissao"])
        pedido.data_prevista_entrega = date.fromisoformat(row["data_prevista_entrega"])
        pedido.observacoes = row["observacoes"] or ""

        itens_rows = conn.execute(
            """
            SELECT i.id, i.quantidade, p.id AS peca_id, p.codigo, p.descricao, p.categoria, p.unidade
            FROM item_pedido_compra i
            JOIN peca p ON p.id = i.peca_id
            WHERE i.pedido_compra_id = ?
            """,
            (pedido.id,),
        ).fetchall()

        pedido.itens = [
            ItemPedidoCompra(
                peca=Peca(r["peca_id"], r["codigo"], r["descricao"], r["categoria"], r["unidade"]),
                quantidade=r["quantidade"],
                id=r["id"],
            )
            for r in itens_rows
        ]
        return pedido

    @staticmethod
    def buscar_por_id(id: int) -> Optional["PedidoCompra"]:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM pedido_compra WHERE id = ?", (id,)).fetchone()
            return PedidoCompra._construir_de_row(row, conn) if row else None

    @staticmethod
    def listar_todos() -> List["PedidoCompra"]:
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM pedido_compra ORDER BY id DESC").fetchall()
            return [PedidoCompra._construir_de_row(r, conn) for r in rows]