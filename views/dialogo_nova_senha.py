"""Janela para definir uma nova senha (usada na recuperação de senha)."""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QCheckBox
)

TAMANHO_MINIMO = 6


class DialogoNovaSenha(QDialog):
    """Pede a nova senha duas vezes. Fecha com Accepted se tudo estiver certo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._senha = None

        self.setWindowTitle("Definir nova senha")
        self.setModal(True)
        self.setMinimumWidth(340)

        self.campo_senha = QLineEdit()
        self.campo_senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.campo_senha.setPlaceholderText("Nova senha")

        self.campo_confirmar = QLineEdit()
        self.campo_confirmar.setEchoMode(QLineEdit.EchoMode.Password)
        self.campo_confirmar.setPlaceholderText("Confirme a nova senha")
        self.campo_confirmar.returnPressed.connect(self.salvar)

        self.chk_mostrar = QCheckBox("Mostrar senha")
        self.chk_mostrar.toggled.connect(self._alternar_visibilidade)

        self.label_status = QLabel("")
        self.label_status.setWordWrap(True)

        btn_cancelar = QPushButton("Cancelar")
        btn_salvar = QPushButton("Salvar nova senha")
        btn_cancelar.clicked.connect(self.reject)
        btn_salvar.clicked.connect(self.salvar)

        botoes = QHBoxLayout()
        botoes.addStretch()
        botoes.addWidget(btn_cancelar)
        botoes.addWidget(btn_salvar)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Digite sua nova senha (mínimo {TAMANHO_MINIMO} caracteres):"))
        layout.addWidget(self.campo_senha)
        layout.addWidget(self.campo_confirmar)
        layout.addWidget(self.chk_mostrar)
        layout.addWidget(self.label_status)
        layout.addLayout(botoes)

    def _alternar_visibilidade(self, mostrar):
        modo = QLineEdit.EchoMode.Normal if mostrar else QLineEdit.EchoMode.Password
        self.campo_senha.setEchoMode(modo)
        self.campo_confirmar.setEchoMode(modo)

    def salvar(self):
        senha = self.campo_senha.text()
        if len(senha) < TAMANHO_MINIMO:
            self.label_status.setText(f"A senha precisa ter pelo menos {TAMANHO_MINIMO} caracteres.")
            return
        if senha != self.campo_confirmar.text():
            self.label_status.setText("As senhas não conferem.")
            return
        self._senha = senha
        self.accept()

    def nova_senha(self):
        return self._senha
