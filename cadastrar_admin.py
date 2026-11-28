"""Cadastra um administrador (funcionário) no sistema.

Uso (a partir de qualquer pasta):
    python cadastrar_admin.py

O script deve ficar na raiz do projeto, ao lado do main.py.
"""
import os
import sys
from getpass import getpass

# Faz o script funcionar mesmo se for rodado de outra pasta:
# os caminhos relativos (como o do .db) passam a partir da raiz do projeto.
RAIZ = os.path.dirname(os.path.abspath(__file__))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)

from models.database import Database
from models.usuario import UsuarioModel
from services.email_service import EmailService

TAMANHO_MINIMO = 6


def pedir_dados():
    nome = input("Nome do administrador: ").strip()
    email = input("E-mail: ").strip()
    cargo = input("Cargo (ex.: Bibliotecária): ").strip()
    senha = getpass(f"Senha (mínimo {TAMANHO_MINIMO} caracteres): ")
    confirmacao = getpass("Confirme a senha: ")
    return nome, email, cargo, senha, confirmacao


def main():
    nome, email, cargo, senha, confirmacao = pedir_dados()

    if not nome or not cargo:
        print("[ERRO]: Nome e cargo são obrigatórios.")
        return 1
    if not EmailService.formato_valido(email):
        print("[ERRO]: E-mail inválido.")
        return 1
    if len(senha) < TAMANHO_MINIMO:
        print(f"[ERRO]: A senha precisa ter pelo menos {TAMANHO_MINIMO} caracteres.")
        return 1
    if senha != confirmacao:
        print("[ERRO]: As senhas não conferem.")
        return 1

    modelo = UsuarioModel(Database())

    if modelo.email_ja_cadastrado(email):
        print(f"[ERRO]: Já existe um usuário com o e-mail {email}.")
        return 1

    # O model já aplica o hash bcrypt na senha antes de gravar
    dados = {
        "nome": nome,
        "email": email,
        "senha": senha,
        "nascimento": None,
        "tipo_usuario": "funcionario",
        "ra": None,
        "curso": None,
        "periodo": "Integral",   # exigido pela CHECK constraint da tabela
        "semestre": None,
        "cargo": cargo,
    }

    if modelo.cadastrar_usuario(dados):
        print("[SUCESSO]: Administrador cadastrado.")
        return 0

    print("[ERRO]: Não foi possível cadastrar o administrador.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
