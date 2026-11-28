"""Janela com a lista de notificações do usuário."""
import html
from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton, QLabel


class DialogoNotificacoes(QDialog):
    def __init__(self, parent, notificacoes):
        super().__init__(parent)
        self.setWindowTitle("Notificações")
        self.setModal(True)
        self.resize(480, 520)

        layout = QVBoxLayout(self)

        if not notificacoes:
            vazio = QLabel("Você não tem notificações.")
            vazio.setStyleSheet("color: #666; font-size: 13px;")
            layout.addWidget(vazio)
            layout.addStretch()
        else:
            navegador = QTextBrowser()
            navegador.setOpenExternalLinks(False)
            navegador.setHtml(self._montar_html(notificacoes))
            layout.addWidget(navegador)

        btn_fechar = QPushButton("Fechar")
        btn_fechar.setMinimumHeight(36)
        btn_fechar.clicked.connect(self.accept)
        layout.addWidget(btn_fechar)

    @staticmethod
    def _montar_html(notificacoes):
        blocos = []
        for n in notificacoes:
            nova = not n.get('lida')
            cor_borda = "#278c43" if nova else "#dddddd"
            fundo = "#f1f9f3" if nova else "#ffffff"
            marca = " <span style='color:#278c43;'>● nova</span>" if nova else ""
            mensagem = html.escape(n.get('mensagem') or "").replace("\n", "<br>")
            blocos.append(
                f"<div style='border:1px solid {cor_borda}; background:{fundo}; "
                f"padding:8px; margin-bottom:8px;'>"
                f"<b>{html.escape(n.get('titulo') or '')}</b>{marca}<br>"
                f"<span style='color:#333;'>{mensagem}</span><br>"
                f"<span style='color:#888; font-size:11px;'>{html.escape(str(n.get('data') or ''))}</span>"
                f"</div>")
        return "".join(blocos)
