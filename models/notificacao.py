import sqlite3
from contextlib import closing


class NotificacaoModel:
    """Guarda e consulta os avisos que aparecem para o usuário dentro do sistema."""

    def __init__(self, database):
        self.db = database

    def criar(self, id_usuario, id_item, titulo, mensagem):
        try:
            with closing(self.db.get_connection()) as conn:
                conn.execute(
                    "INSERT INTO notificacoes (id_usuario, id_item, titulo, mensagem) VALUES (?, ?, ?, ?)",
                    (id_usuario, id_item, titulo, mensagem)
                )
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao criar notificação: {e}")
            return False

    def listar(self, id_usuario, limite=50):
        """Mais recentes primeiro. Cada item é um dict: id, titulo, mensagem, data, lida."""
        try:
            with closing(self.db.get_connection()) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    "SELECT id_notificacao AS id, titulo, mensagem, data, lida FROM notificacoes "
                    "WHERE id_usuario = ? ORDER BY id_notificacao DESC LIMIT ?",
                    (id_usuario, limite)
                )
                return [dict(linha) for linha in cursor.fetchall()]
        except sqlite3.Error as e:
            print(f"Erro ao listar notificações: {e}")
            return []

    def contar_nao_lidas(self, id_usuario):
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM notificacoes WHERE id_usuario = ? AND lida = 0", (id_usuario,))
                return cursor.fetchone()[0]
        except sqlite3.Error as e:
            print(f"Erro ao contar notificações: {e}")
            return 0

    def marcar_todas_como_lidas(self, id_usuario):
        try:
            with closing(self.db.get_connection()) as conn:
                conn.execute(
                    "UPDATE notificacoes SET lida = 1 WHERE id_usuario = ? AND lida = 0", (id_usuario,))
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao marcar notificações como lidas: {e}")
            return False
