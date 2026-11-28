"""Janela para o usuário editar os próprios dados cadastrais."""
import re
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QDateEdit,
    QComboBox, QSpinBox, QPushButton, QMessageBox
)
from PySide6.QtCore import QDate, Signal

REGEX_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DialogoEditarDados(QDialog):
    alterar_senha_solicitado = Signal()

    def __init__(self, parent, usuario):
        super().__init__(parent)
        self.usuario = usuario
        self.eh_aluno = usuario.get('tipo_usuario') == 'aluno'

        self.setWindowTitle("Meus dados")
        self.setModal(True)
        self.setMinimumWidth(400)

        self.txt_nome = QLineEdit(usuario.get('nome') or "")
        self.txt_email = QLineEdit(usuario.get('email') or "")

        self.date_nascimento = QDateEdit()
        self.date_nascimento.setCalendarPopup(True)
        self.date_nascimento.setDisplayFormat("dd/MM/yyyy")
        self.date_nascimento.setMaximumDate(QDate.currentDate())
        data = QDate.fromString(usuario.get('nascimento') or "", "yyyy-MM-dd")
        self.date_nascimento.setDate(data if data.isValid() else QDate(2000, 1, 1))

        formulario = QFormLayout()
        formulario.addRow("Nome:", self.txt_nome)
        formulario.addRow("E-mail:", self.txt_email)
        formulario.addRow("Nascimento:", self.date_nascimento)

        if self.eh_aluno:
            self.txt_ra = QLineEdit(usuario.get('ra') or "")
            self.txt_curso = QLineEdit(usuario.get('curso') or "")
            self.spin_semestre = QSpinBox()
            self.spin_semestre.setRange(1, 20)
            self.spin_semestre.setValue(int(usuario.get('semestre') or 1))
            self.combo_periodo = QComboBox()
            self.combo_periodo.addItems(["Integral", "Noturno"])
            self.combo_periodo.setCurrentText(usuario.get('periodo') or "Integral")
            formulario.addRow("RA:", self.txt_ra)
            formulario.addRow("Curso:", self.txt_curso)
            formulario.addRow("Semestre:", self.spin_semestre)
            formulario.addRow("Período:", self.combo_periodo)
        else:
            self.txt_cargo = QLineEdit(usuario.get('cargo') or "")
            formulario.addRow("Cargo:", self.txt_cargo)

        aviso = QLabel("Se você trocar o e-mail, enviaremos um código para confirmar o novo endereço.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet("color: #666; font-size: 11px;")

        btn_senha = QPushButton("Alterar senha")
        btn_cancelar = QPushButton("Cancelar")
        btn_salvar = QPushButton("Salvar")
        btn_senha.clicked.connect(lambda *_: self.alterar_senha_solicitado.emit())
        btn_cancelar.clicked.connect(self.reject)
        btn_salvar.clicked.connect(self.salvar)

        botoes = QHBoxLayout()
        botoes.addWidget(btn_senha)
        botoes.addStretch()
        botoes.addWidget(btn_cancelar)
        botoes.addWidget(btn_salvar)

        layout = QVBoxLayout(self)
        layout.addLayout(formulario)
        layout.addWidget(aviso)
        layout.addLayout(botoes)

    def salvar(self):
        erro = None
        if not self.txt_nome.text().strip():
            erro = "O nome é obrigatório."
        elif not REGEX_EMAIL.match(self.txt_email.text().strip()):
            erro = "Digite um e-mail válido."
        elif self.eh_aluno and len(self.txt_ra.text().strip()) < 4:
            erro = "O Registro Acadêmico (RA) é obrigatório e deve ser válido."
        elif self.eh_aluno and not self.txt_curso.text().strip():
            erro = "O curso do aluno precisa ser informado."
        elif not self.eh_aluno and not self.txt_cargo.text().strip():
            erro = "O cargo do funcionário é obrigatório."

        if erro:
            QMessageBox.warning(self, "Aviso", erro)
            return
        self.accept()

    def dados(self):
        """Dicionário no formato esperado por UsuarioModel.atualizar_dados."""
        dados = {
            'nome': self.txt_nome.text().strip(),
            'email': self.txt_email.text().strip(),
            'nascimento': self.date_nascimento.date().toString("yyyy-MM-dd"),
            'ra': None, 'curso': None, 'periodo': None, 'semestre': None, 'cargo': None,
        }
        if self.eh_aluno:
            dados.update({
                'ra': self.txt_ra.text().strip(),
                'curso': self.txt_curso.text().strip(),
                'semestre': self.spin_semestre.value(),
                'periodo': self.combo_periodo.currentText(),
            })
        else:
            dados['cargo'] = self.txt_cargo.text().strip()
        return dados
