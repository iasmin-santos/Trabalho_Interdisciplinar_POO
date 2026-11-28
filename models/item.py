import sqlite3
from abc import ABC, abstractmethod
from contextlib import closing

# Fluxo de status de um item:
#   Pendente  -> Ativo (admin validou) ou Rejeitado (admin recusou, com motivo)
#   Ativo     -> Entregue (admin confirmou o resgate)
TRANSICOES_PERMITIDAS = {
    'Pendente': {'Ativo', 'Rejeitado'},
    'Ativo': {'Entregue'},
}


class Item(ABC):
    """Classe Abstrata que representa a entidade genérica Item do diagrama."""
    def __init__(self, titulo, descricao, local, foto_path, status, id_usuario=None, id_item=None,
                 data_registro=None, motivo_rejeicao=None, nome_dono=None, email_dono=None,
                 retirado_por=None, data_entrega=None):
        self.id_item = id_item
        self.titulo = titulo
        self.descricao = descricao
        self.local = local
        self.foto_path = foto_path
        self.status = status
        self.id_usuario = id_usuario
        self.data_registro = data_registro
        self.motivo_rejeicao = motivo_rejeicao
        self.nome_dono = nome_dono      # quem cadastrou (vem do JOIN com usuarios)
        self.email_dono = email_dono
        self.retirado_por = retirado_por    # nome de quem retirou o item (preenchido no resgate)
        self.data_entrega = data_entrega

    @property
    def tipo_item(self):
        """'Perdido' ou 'Achado', conforme a classe."""
        return self.__class__.__name__.replace('Item', '')

    @abstractmethod
    def validar(self):
        """Método abstrato obrigatório imposto pelo polimorfismo do diagrama."""
        pass

    def to_dict(self):
        """Mapeia os atributos do objeto para um dicionário compatível com o banco."""
        return {
            'titulo': self.titulo,
            'descricao': self.descricao,
            'local': self.local,
            'foto_path': self.foto_path,
            'status': self.status,
            'id_usuario': self.id_usuario,
            'tipo_item': self.tipo_item
        }


class ItemPerdido(Item):
    """Especialização que estende Item para representar objetos perdidos."""
    def validar(self):
        """Aplica as regras de validação exclusivas para itens perdidos."""
        if not self.titulo:
            raise ValueError("O título do item perdido não pode ser vazio.")
        if not self.local:
            raise ValueError("O local aproximado da perda precisa ser informado.")


class ItemAchado(Item):
    """Especialização que estende Item para representar objetos achados."""
    def validar(self):
        """Aplica as regras de validação exclusivas para itens achados."""
        if not self.titulo:
            raise ValueError("A categoria/especificação do item achado é obrigatória.")
        if not self.local:
            raise ValueError("O local onde o item foi encontrado precisa ser descrito.")


class ItemModel:
    # Colunas lidas em todas as consultas (a ordem importa para _converter_para_objeto)
    _SELECT = """
        SELECT i.id_item, i.titulo, i.descricao, i.tipo_item, i.foto_path, i.local,
               i.status, i.data_registro, i.id_usuario, i.motivo_rejeicao,
               u.nome, u.email, i.retirado_por, i.data_entrega
        FROM itens i
        LEFT JOIN usuarios u ON u.id_usuarios = i.id_usuario
    """

    def __init__(self, database):
        self.db = database

    def _converter_para_objeto(self, linhas):
        """Converte as linhas brutas do banco de dados em objetos reais de POO (Polimorfismo)."""
        lista_modelos = []
        for linha in linhas:
            classe = ItemPerdido if linha[3] == "Perdido" else ItemAchado
            lista_modelos.append(classe(
                id_item=linha[0],
                titulo=linha[1],
                descricao=linha[2],
                foto_path=linha[4],
                local=linha[5],
                status=linha[6],
                data_registro=linha[7],
                id_usuario=linha[8],
                motivo_rejeicao=linha[9],
                nome_dono=linha[10],
                email_dono=linha[11],
                retirado_por=linha[12],
                data_entrega=linha[13]
            ))
        return lista_modelos

    def _consultar(self, where="", parametros=()):
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.cursor()
                sql = self._SELECT + (f" WHERE {where}" if where else "") + " ORDER BY i.id_item DESC"
                cursor.execute(sql, parametros)
                linhas = cursor.fetchall()
            return self._converter_para_objeto(linhas)
        except Exception as e:
            print(f"Erro ao consultar itens no modelo: {e}")
            return []

    # ---------------------------- Consultas ----------------------------
    def obter_todos_itens(self):
        """Todos os itens, de qualquer status (usado pelo painel administrativo)."""
        return self._consultar()

    def obter_itens_visiveis(self, id_usuario=None, eh_admin=False, termo=None):
        """Itens que a pessoa logada pode ver na tela principal.

        - Admin: vê tudo.
        - Usuário comum: vê os itens validados (Ativo) e os PRÓPRIOS itens em qualquer status.
        - Sem ninguém logado: só os validados.
        """
        condicoes, parametros = [], []

        if not eh_admin:
            if id_usuario:
                condicoes.append("(i.status = 'Ativo' OR i.id_usuario = ?)")
                parametros.append(id_usuario)
            else:
                condicoes.append("i.status = 'Ativo'")

        if termo:
            condicoes.append("(i.titulo LIKE ? OR i.descricao LIKE ? OR i.local LIKE ?)")
            parametros.extend([f"%{termo}%"] * 3)

        return self._consultar(" AND ".join(condicoes), tuple(parametros))

    def buscar_itens_por_filtro(self, termo):
        """Busca (sem restrição de status) por título, descrição ou local."""
        return self._consultar("(i.titulo LIKE ? OR i.descricao LIKE ? OR i.local LIKE ?)",
                               (f"%{termo}%",) * 3)

    def obter_item_por_id(self, id_item):
        itens = self._consultar("i.id_item = ?", (id_item,))
        return itens[0] if itens else None

    # ---------------------------- Alterações ---------------------------
    def cadastrar_item(self, dados):
        """Insere um novo registro completo na tabela itens usando o dicionário mapeado."""
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.cursor()
                query = """
                    INSERT INTO itens (titulo, descricao, local, tipo_item, status, foto_path, id_usuario)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """
                cursor.execute(query, (
                    dados['titulo'],
                    dados['descricao'],
                    dados['local'],
                    dados['tipo_item'],
                    dados['status'],
                    dados['foto_path'],
                    dados.get('id_usuario')
                ))
                conn.commit()
            return True
        except Exception as e:
            print(f"Erro ao cadastrar item no banco: {e}")
            return False

    def atualizar_status(self, id_item, novo_status, motivo=None, retirado_por=None):
        """Muda o status respeitando o fluxo (Pendente -> Ativo/Rejeitado, Ativo -> Entregue).

        motivo: obrigatório na prática para 'Rejeitado'. retirado_por: nome de quem pegou o
        item, gravado junto com a data quando o status vira 'Entregue'."""
        item = self.obter_item_por_id(id_item)
        if item is None or novo_status not in TRANSICOES_PERMITIDAS.get(item.status, set()):
            return False
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE itens SET status = ?, motivo_rejeicao = ?, retirado_por = ?, "
                    "data_entrega = CASE WHEN ? = 'Entregue' THEN datetime('now', 'localtime') ELSE NULL END "
                    "WHERE id_item = ?",
                    (novo_status,
                     motivo if novo_status == 'Rejeitado' else None,
                     retirado_por if novo_status == 'Entregue' else None,
                     novo_status, id_item)
                )
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao atualizar status do item: {e}")
            return False

    def excluir_item(self, id_item):
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM itens WHERE id_item = ?", (id_item,))
                conn.commit()
                apagou = cursor.rowcount > 0
            return apagou
        except sqlite3.Error as e:
            print(f"Erro ao excluir item: {e}")
            return False
