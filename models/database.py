import sqlite3
from contextlib import closing

STATUS_ITEM = ('Pendente', 'Ativo', 'Reivindicado', 'Entregue', 'Arquivado', 'Rejeitado')


def _ddl_itens(nome):
    """CREATE TABLE da tabela de itens (usado na criação e na migração)."""
    return f'''
        CREATE TABLE IF NOT EXISTS {nome}(
            id_item INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            data_registro TEXT DEFAULT (datetime('now', 'localtime')),
            local TEXT NOT NULL,
            tipo_item TEXT NOT NULL CHECK(tipo_item IN ('Perdido', 'Achado')),
            status TEXT NOT NULL DEFAULT 'Pendente' CHECK(status IN {STATUS_ITEM}),
            foto_path TEXT,
            motivo_rejeicao TEXT,
            retirado_por TEXT,
            data_entrega TEXT,
            id_categoria INTEGER,
            id_usuario INTEGER,
            FOREIGN KEY (id_categoria) REFERENCES categorias(id_categorias) ON DELETE SET NULL,
            FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuarios) ON DELETE CASCADE)
    '''


class Database:
    def __init__(self, db_name="achados_e_perdidos.db"):
        self.db_name = db_name
        self.criar_tabelas()
        self.migrar()

    def get_connection(self):
        return sqlite3.connect(self.db_name)

    def criar_tabelas(self):
        conn = self.get_connection()
        cursor = conn.cursor()

        # Tabela Usuarios
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios(
                id_usuarios INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL,
                senha TEXT NOT NULL,
                nascimento TEXT,
                tipo_usuario TEXT NOT NULL CHECK(tipo_usuario IN('aluno', 'funcionario')),
                ra TEXT, curso TEXT,
                periodo TEXT NOT NULL CHECK(periodo IN('Integral', 'Noturno')),
                semestre INTEGER, cargo TEXT,
                foto_perfil TEXT)
        ''')

        # Tabela Categorias
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias(
                id_categorias INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                descricao TEXT)
        ''')

        # Tabela Itens
        cursor.execute(_ddl_itens("itens"))

        # Tabela Solicitacoes
        cursor.execute(''' 
            CREATE TABLE IF NOT EXISTS solicitacoes(
                id_solicitacao INTEGER PRIMARY KEY AUTOINCREMENT, 
                data_solicitacao TEXT DEFAULT (datetime('now', 'localtime')), 
                status TEXT NOT NULL DEFAULT 'Pendente' CHECK(status IN ('Pendente', 'Aprovada', 'Rejeitada')), 
                id_item INTEGER NOT NULL, 
                id_usuario INTEGER NOT NULL, 
                justificativa TEXT NOT NULL, 
                FOREIGN KEY (id_item) REFERENCES itens(id_item) ON DELETE CASCADE, 
                FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuarios) ON DELETE CASCADE)
        ''')

        # Tabela Entregas
        cursor.execute(''' 
            CREATE TABLE IF NOT EXISTS entregas(
                id_entrega INTEGER PRIMARY KEY AUTOINCREMENT, 
                id_solicitacao INTEGER NOT NULL, 
                data_entrega TEXT DEFAULT (datetime('now', 'localtime')), 
                comprovante TEXT, 
                id_usuario_que_entregou INTEGER NOT NULL, 
                FOREIGN KEY (id_solicitacao) REFERENCES solicitacoes(id_solicitacao) ON DELETE CASCADE, 
                FOREIGN KEY (id_usuario_que_entregou) REFERENCES usuarios(id_usuarios))
        ''')

        # Tabela Notificacoes (avisos para o usuário dentro do sistema)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notificacoes(
                id_notificacao INTEGER PRIMARY KEY AUTOINCREMENT,
                id_usuario INTEGER NOT NULL,
                id_item INTEGER,
                titulo TEXT NOT NULL,
                mensagem TEXT NOT NULL,
                data TEXT DEFAULT (datetime('now', 'localtime')),
                lida INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuarios) ON DELETE CASCADE)
        ''')

        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Migrações: atualizam bancos criados por versões anteriores do sistema
    # ------------------------------------------------------------------
    def migrar(self):
        conn = sqlite3.connect(self.db_name, isolation_level=None)  # transação manual
        try:
            cur = conn.cursor()
            self._migrar_usuarios(cur)
            self._migrar_itens(cur)
            self._criar_indice_email(cur)
        finally:
            conn.close()

    @staticmethod
    def _colunas(cur, tabela):
        return [linha[1] for linha in cur.execute(f"PRAGMA table_info({tabela})")]

    def _migrar_usuarios(self, cur):
        """Adiciona a coluna da foto de perfil em bancos antigos."""
        if 'foto_perfil' not in self._colunas(cur, 'usuarios'):
            cur.execute("ALTER TABLE usuarios ADD COLUMN foto_perfil TEXT")

    def _migrar_itens(self, cur):
        """Recria 'itens' se faltarem os status novos, o motivo de rejeição, o registro de quem retirou
        ou as chaves corretas. Os dados existentes são copiados."""
        linha = cur.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='itens'").fetchone()
        if not linha:
            return
        sql = linha[0]
        if ("'Pendente'" in sql and 'motivo_rejeicao' in sql and 'retirado_por' in sql
                and 'usuarios(id_usuarios)' in sql):
            return  # já está atualizada

        cur.execute("PRAGMA foreign_keys=OFF")  # precisa ser fora de transação
        try:
            cur.execute("BEGIN")
            cur.execute("DROP TABLE IF EXISTS itens_novo")
            cur.execute(_ddl_itens("itens_novo"))
            antigas = self._colunas(cur, 'itens')
            comuns = [c for c in self._colunas(cur, 'itens_novo') if c in antigas]
            lista = ", ".join(comuns)
            cur.execute(f"INSERT INTO itens_novo ({lista}) SELECT {lista} FROM itens")
            cur.execute("DROP TABLE itens")
            cur.execute("ALTER TABLE itens_novo RENAME TO itens")
            cur.execute("COMMIT")
            print("[BANCO] Tabela 'itens' atualizada para o fluxo de validação.")
        except sqlite3.Error as erro:
            cur.execute("ROLLBACK")
            print(f"[BANCO] Falha ao atualizar a tabela 'itens': {erro}")

    def _criar_indice_email(self, cur):
        """Garante e-mail único (o índice não altera os dados existentes)."""
        try:
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios(email)")
        except sqlite3.IntegrityError:
            print("[BANCO] Existem e-mails duplicados em 'usuarios'; o índice único não foi criado.")

    def buscar_itens_por_filtro(self, termo):
        """Retorna do banco os itens cujos títulos ou descrições correspondam ao filtro."""
        query = """
            SELECT id_item, titulo, descricao, tipo_item, foto_path
            FROM itens 
            WHERE titulo LIKE ? OR descricao LIKE ?
        """
        with closing(self.get_connection()) as conn:
            return conn.execute(query, (f'%{termo}%', f'%{termo}%')).fetchall()
