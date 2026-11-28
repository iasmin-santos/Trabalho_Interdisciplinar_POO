import hmac
import sqlite3
import bcrypt
from abc import ABC, abstractmethod
from contextlib import closing

class Usuario(ABC):
    """Classe Abstrata que representa a entidade genérica Usuário do diagrama."""
    def __init__(self, nome, email, senha, data_nascimento, id_usuario=None):
        self.id_usuario = id_usuario
        self.nome = nome
        self.email = email
        self.senha = senha
        self.data_nascimento = data_nascimento

    @abstractmethod
    def validar(self):
        """Método abstrato obrigatório para validação das regras de negócio (Polimorfismo)."""
        pass

    def to_dict(self):
        """Mapeia os atributos base do usuário para persistência estruturada."""
        return {
            'nome': self.nome,
            'email': self.email,
            'senha': self.senha,
            'nascimento': self.data_nascimento,
            'tipo_usuario': self.__class__.__name__.lower() 
        }


class Aluno(Usuario):
    """Especialização de Usuário que encapsula os atributos e regras do Aluno."""
    def __init__(self, nome, email, senha, data_nascimento, ra, curso, periodo, semestre, id_usuario=None):
        super().__init__(nome, email, senha, data_nascimento, id_usuario)
        self.ra = ra
        self.curso = curso
        self.periodo = periodo
        self.semestre = semestre

    def validar(self):
        """Valida regras obrigatórias de negócio para o cadastro de alunos."""
        if not self.ra or len(self.ra) < 4:
            raise ValueError("O Registro Acadêmico (RA) é obrigatório e deve ser válido.")
        if not self.curso:
            raise ValueError("O curso do aluno precisa ser informado.")

    def to_dict(self):
        """Estende o mapeamento base injetando os atributos específicos de Aluno."""
        dados = super().to_dict()
        dados.update({
            'ra': self.ra,
            'curso': self.curso,
            'periodo': self.periodo,
            'semestre': self.semestre,
            'cargo': None
        })
        return dados


class Funcionario(Usuario):
    """Especialização de Usuário que encapsula os atributos e regras do Funcionário."""
    def __init__(self, nome, email, senha, data_nascimento, cargo, id_usuario=None):
        super().__init__(nome, email, senha, data_nascimento, id_usuario)
        self.cargo = cargo

    def validar(self):
        """Valida regras obrigatórias de negócio para o cadastro de funcionários."""
        if not self.cargo:
            raise ValueError("O cargo do funcionário é um campo obrigatório.")

    def to_dict(self):
        """Estende o mapeamento base injetando os atributos específicos de Funcionário."""
        dados = super().to_dict()
        dados.update({
            'ra': None,
            'curso': None,
            'periodo': None,
            'semestre': None,
            'cargo': self.cargo
        })
        return dados


class UsuarioModel:
    """Acesso aos dados de usuários. Toda conexão é fechada mesmo quando o banco dá erro."""

    _COLUNAS_USUARIO = ("id_usuarios, nome, email, nascimento, tipo_usuario, ra, curso, "
                        "periodo, semestre, cargo, foto_perfil")

    def __init__(self, database):
        self.db = database

    @staticmethod
    def _gerar_hash(senha):
        return bcrypt.hashpw(senha.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    # ------------------------------------------------------------------
    # Cadastro e consulta
    # ------------------------------------------------------------------
    def cadastrar_usuario(self, dados):
        """Criptografa a credencial de segurança e insere o registro completo na tabela."""
        senha_clean = dados.get('senha')
        if not senha_clean:
            return False

        query = '''
            INSERT INTO usuarios (nome, email, senha, nascimento, tipo_usuario, ra, curso, periodo, semestre, cargo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        valores = (
            dados.get('nome'), dados.get('email'), self._gerar_hash(senha_clean),
            dados.get('nascimento'), dados.get('tipo_usuario'), dados.get('ra'),
            dados.get('curso'), dados.get('periodo'), dados.get('semestre'), dados.get('cargo')
        )
        try:
            with closing(self.db.get_connection()) as conn:
                conn.execute(query, valores)
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao salvar usuário no banco: {e}")
            return False

    def email_ja_cadastrado(self, email):
        try:
            with closing(self.db.get_connection()) as conn:
                return conn.execute("SELECT 1 FROM usuarios WHERE email = ?", (email,)).fetchone() is not None
        except sqlite3.Error as e:
            print(f"Erro ao checar e-mail: {e}")
            return False

    def _buscar_usuario(self, condicao, valor):
        """Busca um usuário (sem a senha) e devolve um dict, ou None se não achar."""
        try:
            with closing(self.db.get_connection()) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    f"SELECT {self._COLUNAS_USUARIO} FROM usuarios WHERE {condicao}", (valor,))
                linha = cursor.fetchone()
            return dict(linha) if linha else None
        except sqlite3.Error as e:
            print(f"Erro ao buscar usuário: {e}")
            return None

    def obter_por_email(self, email):
        return self._buscar_usuario("email = ?", email)

    def obter_por_id(self, id_usuario):
        return self._buscar_usuario("id_usuarios = ?", id_usuario)

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------
    def _senha_confere(self, email, senha_teste, senha_banco):
        """Confere a senha com bcrypt. Senhas antigas em texto puro são aceitas uma última
        vez e já trocadas por hash, então o texto puro some do banco no primeiro login."""
        try:
            return bcrypt.checkpw(senha_teste.encode('utf-8'), senha_banco.encode('utf-8'))
        except ValueError:
            if hmac.compare_digest(senha_banco.encode('utf-8'), senha_teste.encode('utf-8')):
                self.atualizar_senha(email, senha_teste)
                return True
            return False

    def verificar_login(self, email, senha_teste):
        """Busca o usuário pelo e-mail e valida a senha com o Bcrypt."""
        if not email or not senha_teste:
            return False

        try:
            with closing(self.db.get_connection()) as conn:
                resultado = conn.execute("SELECT senha FROM usuarios WHERE email = ?", (email,)).fetchone()
            if resultado is None:
                return False
            return self._senha_confere(email, senha_teste, resultado[0])
        except sqlite3.Error as e:
            print(f"Erro crítico durante rotina de login: {e}")
            return False

    def verificar_login_admin(self, email, senha_teste):
        """Valida que a conta é de funcionário (admin) e confere a senha de forma segura."""
        if not email or not senha_teste:
            return False

        try:
            with closing(self.db.get_connection()) as conn:
                resultado = conn.execute(
                    "SELECT senha, tipo_usuario FROM usuarios WHERE email = ?", (email,)).fetchone()
            if resultado is None:
                return False

            senha_banco, tipo_usuario = resultado
            if tipo_usuario != 'funcionario':
                return False
            return self._senha_confere(email, senha_teste, senha_banco)
        except sqlite3.Error as e:
            print(f"Erro crítico durante rotina de login administrativo: {e}")
            return False

    # ------------------------------------------------------------------
    # Alterações
    # ------------------------------------------------------------------
    def atualizar_senha(self, email, nova_senha):
        """Troca a senha do usuário (gera um novo hash bcrypt). Retorna True se deu certo."""
        if not email or not nova_senha:
            return False
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.execute("UPDATE usuarios SET senha = ? WHERE email = ?",
                                      (self._gerar_hash(nova_senha), email))
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error as e:
            print(f"Erro ao atualizar senha: {e}")
            return False

    def atualizar_dados(self, id_usuario, dados):
        """Atualiza os dados cadastrais. Para funcionário, ra/curso/semestre ficam None."""
        try:
            with closing(self.db.get_connection()) as conn:
                conn.execute(
                    """UPDATE usuarios
                       SET nome = ?, email = ?, nascimento = ?, ra = ?, curso = ?,
                           periodo = COALESCE(?, periodo), semestre = ?, cargo = ?
                       WHERE id_usuarios = ?""",
                    (dados.get('nome'), dados.get('email'), dados.get('nascimento'), dados.get('ra'),
                     dados.get('curso'), dados.get('periodo'), dados.get('semestre'),
                     dados.get('cargo'), id_usuario)
                )
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao atualizar dados do usuário: {e}")
            return False

    def atualizar_foto_perfil(self, id_usuario, caminho):
        try:
            with closing(self.db.get_connection()) as conn:
                conn.execute("UPDATE usuarios SET foto_perfil = ? WHERE id_usuarios = ?",
                             (caminho, id_usuario))
                conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Erro ao salvar a foto de perfil: {e}")
            return False

    def excluir_usuario(self, email):
        """Apaga o usuário pelo e-mail. Retorna True se algum registro foi removido."""
        try:
            with closing(self.db.get_connection()) as conn:
                cursor = conn.execute("DELETE FROM usuarios WHERE email = ?", (email,))
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error as e:
            print(f"Erro ao excluir usuário: {e}")
            return False
