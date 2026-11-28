"""Menu lateral (aba que desliza sobre a tela principal): foto, dados, notificações e sair."""
import os
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont

LARGURA = 300
TAMANHO_AVATAR = 110


def criar_avatar(caminho, nome, tamanho=TAMANHO_AVATAR):
    """Foto redonda. Sem foto, desenha um círculo verde com a inicial do nome."""
    destino = QPixmap(tamanho, tamanho)
    destino.fill(Qt.GlobalColor.transparent)

    pintor = QPainter(destino)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    recorte = QPainterPath()
    recorte.addEllipse(0, 0, tamanho, tamanho)
    pintor.setClipPath(recorte)

    origem = QPixmap(caminho) if caminho and os.path.exists(caminho) else QPixmap()
    if not origem.isNull():
        origem = origem.scaled(tamanho, tamanho, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
        x = (tamanho - origem.width()) // 2
        y = (tamanho - origem.height()) // 2
        pintor.drawPixmap(x, y, origem)
    else:
        pintor.fillRect(0, 0, tamanho, tamanho, QColor("#278c43"))
        pintor.setPen(QColor("white"))
        fonte = QFont()
        fonte.setBold(True)
        fonte.setPointSize(int(tamanho / 3.2))
        pintor.setFont(fonte)
        inicial = (nome or "?").strip()[:1].upper() or "?"
        pintor.drawText(destino.rect(), Qt.AlignmentFlag.AlignCenter, inicial)

    pintor.end()
    return destino


class PainelLateral(QFrame):
    foto_solicitada = Signal()
    dados_solicitados = Signal()
    notificacoes_solicitadas = Signal()
    sair_solicitado = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("painelLateral")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(LARGURA)
        self.setStyleSheet("""
            QFrame#painelLateral {
                background-color: #ffffff;
                border-left: 2px solid #278c43;
            }
            QLabel { background: transparent; border: none; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.setSpacing(10)

        # Botão de fechar
        topo = QHBoxLayout()
        topo.addStretch()
        self.btn_fechar = QPushButton("✕")
        self.btn_fechar.setFixedSize(30, 30)
        self.btn_fechar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fechar.setStyleSheet(
            "QPushButton { border: none; font-size: 16px; color: #555; background: transparent; }"
            "QPushButton:hover { color: #000; }")
        self.btn_fechar.clicked.connect(self.hide)
        topo.addWidget(self.btn_fechar)
        layout.addLayout(topo)

        # Foto e identificação
        self.label_avatar = QLabel()
        self.label_avatar.setFixedSize(TAMANHO_AVATAR, TAMANHO_AVATAR)
        layout.addWidget(self.label_avatar, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.label_nome = QLabel("")
        self.label_nome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_nome.setWordWrap(True)
        self.label_nome.setStyleSheet("font-size: 16px; font-weight: bold; color: #222;")
        layout.addWidget(self.label_nome)

        self.label_email = QLabel("")
        self.label_email.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_email.setWordWrap(True)
        self.label_email.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self.label_email)

        self.label_tipo = QLabel("")
        self.label_tipo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_tipo.setStyleSheet("font-size: 11px; color: #278c43; font-weight: bold;")
        layout.addWidget(self.label_tipo)

        layout.addSpacing(10)

        # Botões do menu
        self.btn_foto = self._botao("📷  Alterar foto de perfil")
        self.btn_dados = self._botao("✏️  Meus dados")
        self.btn_notificacoes = self._botao("🔔  Notificações")
        layout.addWidget(self.btn_foto)
        layout.addWidget(self.btn_dados)
        layout.addWidget(self.btn_notificacoes)
        layout.addStretch()

        self.btn_sair = self._botao("Sair da conta", perigo=True)
        layout.addWidget(self.btn_sair)

        self.btn_foto.clicked.connect(lambda *_: self.foto_solicitada.emit())
        self.btn_dados.clicked.connect(lambda *_: self.dados_solicitados.emit())
        self.btn_notificacoes.clicked.connect(lambda *_: self.notificacoes_solicitadas.emit())
        self.btn_sair.clicked.connect(lambda *_: self.sair_solicitado.emit())

        # Acompanha o tamanho da janela principal para ficar sempre colado à direita
        parent.installEventFilter(self)
        self.hide()

    @staticmethod
    def _botao(texto, perigo=False):
        botao = QPushButton(texto)
        botao.setCursor(Qt.CursorShape.PointingHandCursor)
        botao.setMinimumHeight(40)
        cor, fundo_hover = ("#b3382c", "#fbeaea") if perigo else ("#278c43", "#e8f5ec")
        botao.setStyleSheet(f"""
            QPushButton {{
                background-color: white;
                color: {cor};
                font-weight: bold;
                font-size: 13px;
                text-align: left;
                padding: 8px 14px;
                border: 2px solid {cor};
                border-radius: 6px;
            }}
            QPushButton:hover {{ background-color: {fundo_hover}; }}
        """)
        return botao

    # ------------------------- posição e visibilidade -------------------------
    def eventFilter(self, objeto, evento):
        if objeto is self.parentWidget() and evento.type() == QEvent.Type.Resize and self.isVisible():
            self._reposicionar()
        return False

    def _reposicionar(self):
        pai = self.parentWidget()
        self.setGeometry(pai.width() - LARGURA, 0, LARGURA, pai.height())

    def alternar(self):
        if self.isVisible():
            self.hide()
        else:
            self._reposicionar()
            self.show()
            self.raise_()

    # ------------------------------- dados -------------------------------
    def definir_usuario(self, usuario):
        """usuario: dict com nome, email, tipo_usuario, foto_perfil (ou None ao sair)."""
        if not usuario:
            self.label_nome.setText("")
            self.label_email.setText("")
            self.label_tipo.setText("")
            self.label_avatar.setPixmap(criar_avatar(None, "?"))
            return
        self.label_nome.setText(usuario.get('nome') or "")
        self.label_email.setText(usuario.get('email') or "")
        self.label_tipo.setText("ALUNO" if usuario.get('tipo_usuario') == 'aluno' else "FUNCIONÁRIO")
        self.label_avatar.setPixmap(criar_avatar(usuario.get('foto_perfil'), usuario.get('nome')))

    def definir_nao_lidas(self, quantidade):
        self.btn_notificacoes.setText(
            f"🔔  Notificações ({quantidade})" if quantidade else "🔔  Notificações")
