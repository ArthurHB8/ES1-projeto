CREATE TABLE IF NOT EXISTS peca (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    descricao TEXT NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('A', 'M', 'B', 'SB')),
    unidade TEXT NOT NULL,
    estoque_minimo REAL NOT NULL DEFAULT 0 CHECK (estoque_minimo >= 0),
    ativa INTEGER NOT NULL DEFAULT 1 CHECK (ativa IN (0, 1))
);

CREATE TABLE IF NOT EXISTS usuario (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    senha TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('ENGENHARIA', 'COMPRAS', 'PRODUCAO'))
);

CREATE TABLE IF NOT EXISTS composicao_bom (
    pai_id INTEGER NOT NULL REFERENCES peca(id),
    componente_id INTEGER NOT NULL REFERENCES peca(id),
    quantidade_por_unidade REAL NOT NULL CHECK (quantidade_por_unidade > 0),
    PRIMARY KEY (pai_id, componente_id),    
    CHECK (pai_id != componente_id)  -- Prevents a part from being its own component
);

CREATE TABLE IF NOT EXISTS revisao_bom (
    id INTEGER PRIMARY KEY,
    numero INTEGER NOT NULL UNIQUE,
    data_hora TEXT NOT NULL,
    justificativa TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS demanda (
    id INTEGER PRIMARY KEY,
    quantidade_estacoes INTEGER NOT NULL CHECK (quantidade_estacoes > 0),
    data_hora TEXT NOT NULL,
    mes_ano TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('EM_ABERTO', 'LIBERADA', 'CONCLUIDA') ),
    revisao_bom_id INTEGER NOT NULL REFERENCES revisao_bom(id),
    usuario_id INTEGER NOT NULL REFERENCES usuario(id),
    observacoes TEXT
);

CREATE TABLE IF NOT EXISTS item_demanda (
    demanda_id INTEGER NOT NULL REFERENCES demanda(id) ON DELETE CASCADE,
    peca_id INTEGER NOT NULL REFERENCES peca(id),
    quantidade_necessaria REAL NOT NULL CHECK (quantidade_necessaria > 0),
    quantidade_comprada REAL NOT NULL DEFAULT 0 CHECK (quantidade_comprada >= 0),
    PRIMARY KEY (demanda_id, peca_id)
);

CREATE TABLE IF NOT EXISTS fornecedor (
    id INTEGER PRIMARY KEY,
    razao_social TEXT NOT NULL,
    cnpj TEXT NOT NULL UNIQUE,
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS pedido_compra (
    id INTEGER PRIMARY KEY,
    numero TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (status IN ('RASCUNHO', 'EMITIDO', 'CANCELADO')),
    data_emissao TEXT NOT NULL,
    data_prevista_entrega TEXT NOT NULL,
    observacoes TEXT,
    demanda_id INTEGER REFERENCES demanda(id),
    fornecedor_id INTEGER NOT NULL REFERENCES fornecedor(id),
    usuario_id INTEGER NOT NULL REFERENCES usuario(id)
);

CREATE TABLE IF NOT EXISTS item_pedido_compra (
    id INTEGER PRIMARY KEY,
    pedido_compra_id INTEGER NOT NULL REFERENCES pedido_compra(id) ON DELETE CASCADE,
    peca_id INTEGER NOT NULL REFERENCES peca(id),
    quantidade REAL NOT NULL CHECK (quantidade > 0)
);