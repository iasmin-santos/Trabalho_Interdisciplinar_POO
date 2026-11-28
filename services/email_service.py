"""Serviço de e-mail: código de verificação e avisos (Gmail SMTP)."""
import os
import re
import secrets
import smtplib
import threading
import time
from email.message import EmailMessage

# Tenta ler o arquivo .env (pip install python-dotenv). Se não tiver, usa só as variáveis do sistema.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # SSL

VALIDADE_SEGUNDOS = 10 * 60   # código vale 10 minutos
MAX_TENTATIVAS = 3

REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailService:
    """Gera, envia e confere o código de verificação; também envia avisos por e-mail."""

    def __init__(self):
        # Credenciais ficam fora do código: defina EMAIL_REMETENTE e EMAIL_SENHA_APP
        self.remetente = os.getenv("EMAIL_REMETENTE")
        self.senha_app = os.getenv("EMAIL_SENHA_APP")
        self._codigo = None
        self._destino = None
        self._expira_em = 0
        self._tentativas = 0

    @staticmethod
    def formato_valido(email):
        return bool(REGEX_EMAIL.match(email or ""))

    # ------------------------- envio genérico -------------------------
    def enviar_email(self, destinatario, assunto, corpo):
        """Envia um e-mail de texto. Levanta RuntimeError se falhar."""
        if not self.remetente or not self.senha_app:
            raise RuntimeError(
                "Credenciais de e-mail não configuradas (EMAIL_REMETENTE e EMAIL_SENHA_APP)."
            )

        msg = EmailMessage()
        msg["Subject"] = assunto
        msg["From"] = self.remetente
        msg["To"] = destinatario
        msg.set_content(corpo)

        try:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as servidor:
                servidor.login(self.remetente, self.senha_app)
                servidor.send_message(msg)
        except (smtplib.SMTPException, OSError) as erro:
            raise RuntimeError(f"Não foi possível enviar o e-mail: {erro}")

    def enviar_email_em_segundo_plano(self, destinatario, assunto, corpo):
        """Envia sem travar a tela. Se falhar, só registra no terminal."""
        def tarefa():
            try:
                self.enviar_email(destinatario, assunto, corpo)
            except RuntimeError as erro:
                print(f"[EMAIL] Aviso para {destinatario} não enviado: {erro}")

        threading.Thread(target=tarefa, daemon=True).start()

    # ------------------------ código de verificação ------------------------
    def enviar_codigo(self, destinatario):
        """Gera um código de 6 dígitos e envia para o e-mail. Levanta RuntimeError se falhar."""
        codigo = f"{secrets.randbelow(1_000_000):06d}"

        self.enviar_email(
            destinatario,
            "Seu código de verificação - Achados e Perdidos IFMG",
            f"Seu código de verificação é: {codigo}\n\n"
            f"Ele vale por {VALIDADE_SEGUNDOS // 60} minutos.\n"
            "Se você não solicitou este código, ignore este e-mail."
        )

        # Só guarda o código depois que o envio deu certo
        self._codigo = codigo
        self._destino = destinatario
        self._expira_em = time.time() + VALIDADE_SEGUNDOS
        self._tentativas = 0

    def conferir_codigo(self, digitado):
        """Retorna (ok, mensagem)."""
        if self._codigo is None:
            return False, "Nenhum código foi enviado."
        if time.time() > self._expira_em:
            self._limpar()
            return False, "O código expirou. Peça um novo."
        if self._tentativas >= MAX_TENTATIVAS:
            self._limpar()
            return False, "Muitas tentativas. Peça um novo código."

        self._tentativas += 1
        if secrets.compare_digest(digitado.strip(), self._codigo):
            self._limpar()
            return True, "E-mail verificado!"
        restantes = MAX_TENTATIVAS - self._tentativas
        return False, f"Código incorreto. Tentativas restantes: {restantes}."

    def _limpar(self):
        self._codigo = None
        self._destino = None
        self._expira_em = 0
        self._tentativas = 0
