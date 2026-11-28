"""Janela de verificação de e-mail com campo de código e botão de reenviar."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
)

ESPERA_REENVIO = 30  # segundos até liberar o botão "Reenviar"


class DialogoVerificacaoEmail(QDialog):
    """Pede o código enviado por e-mail. Fecha com Accepted se o código estiver correto."""

    def __init__(self, parent, email, email_service):
        super().__init__(parent)
        self.email = email
        self.email_service = email_service
        self.segundos_restantes = 0

        self.setWindowTitle("Verificação de e-mail")
        self.setModal(True)
        self.setMinimumWidth(360)

        self.label_info = QLabel(
            f"Enviamos um código de 6 dígitos para:\n{email}\n\n"
            "Digite o código abaixo (olhe também a caixa de spam):"
        )
        self.label_info.setWordWrap(True)

        self.campo_codigo = QLineEdit()
        self.campo_codigo.setMaxLength(6)
        self.campo_codigo.setPlaceholderText("000000")
        self.campo_codigo.returnPressed.connect(self.verificar)

        self.label_status = QLabel("")
        self.label_status.setWordWrap(True)

        self.btn_verificar = QPushButton("Verificar")
        self.btn_reenviar = QPushButton("Reenviar código")
        self.btn_cancelar = QPushButton("Cancelar")

        self.btn_verificar.clicked.connect(self.verificar)
        self.btn_reenviar.clicked.connect(self.reenviar)
        self.btn_cancelar.clicked.connect(self.reject)

        botoes = QHBoxLayout()
        botoes.addWidget(self.btn_reenviar)
        botoes.addStretch()
        botoes.addWidget(self.btn_cancelar)
        botoes.addWidget(self.btn_verificar)

        layout = QVBoxLayout(self)
        layout.addWidget(self.label_info)
        layout.addWidget(self.campo_codigo)
        layout.addWidget(self.label_status)
        layout.addLayout(botoes)

        # Contagem regressiva do botão de reenviar
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self._iniciar_espera()

    def verificar(self):
        ok, mensagem = self.email_service.conferir_codigo(self.campo_codigo.text())
        if ok:
            self.accept()
        else:
            self.label_status.setText(mensagem)
            self.campo_codigo.clear()
            self.campo_codigo.setFocus()

    def reenviar(self):
        try:
            self.email_service.enviar_codigo(self.email)
        except RuntimeError as erro:
            QMessageBox.critical(self, "Erro ao enviar e-mail", str(erro))
            return
        self.label_status.setText("Novo código enviado. O código anterior não vale mais.")
        self.campo_codigo.clear()
        self.campo_codigo.setFocus()
        self._iniciar_espera()

    def _iniciar_espera(self):
        self.segundos_restantes = ESPERA_REENVIO
        self.btn_reenviar.setEnabled(False)
        self._atualizar_texto_botao()
        self.timer.start()

    def _tick(self):
        self.segundos_restantes -= 1
        if self.segundos_restantes <= 0:
            self.timer.stop()
            self.btn_reenviar.setEnabled(True)
            self.btn_reenviar.setText("Reenviar código")
        else:
            self._atualizar_texto_botao()

    def _atualizar_texto_botao(self):
        self.btn_reenviar.setText(f"Reenviar código ({self.segundos_restantes}s)")
