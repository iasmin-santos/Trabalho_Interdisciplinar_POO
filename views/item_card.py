from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt
import os

# status do banco -> (texto mostrado, cor)
STATUS_VISUAL = {
    'Pendente': ("Aguardando validação", "#dd6b20"),
    'Ativo': ("Validado", "#2e8b47"),
    'Rejeitado': ("Rejeitado", "#c53030"),
    'Entregue': ("Entregue", "#718096"),
}


class ItemCardWidget(QWidget):
    def __init__(self, item_model, parent=None):
        super().__init__(parent)
        self.item = item_model
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        self.setStyleSheet("""
            QWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
            QLabel {
                border: none;
                background-color: transparent;
            }
        """)

        # Imagem do item
        self.label_foto = QLabel()
        self.label_foto.setFixedSize(80, 80)
        self.label_foto.setStyleSheet("background-color: #f4f6f9; border-radius: 4px;")
        self.label_foto.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if getattr(self.item, 'foto_path', None) and os.path.exists(self.item.foto_path):
            pixmap = QPixmap(self.item.foto_path)
            if not pixmap.isNull():
                self.label_foto.setPixmap(pixmap.scaled(
                    80, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                self.label_foto.setText("Sem Foto")
        else:
            self.label_foto.setText("Sem Foto")

        layout.addWidget(self.label_foto)

        # Textos na vertical
        info_layout = QVBoxLayout()

        self.label_nome = QLabel(f"<b>{self.item.titulo}</b>")
        self.label_nome.setStyleSheet("font-size: 14px; color: #333;")

        self.label_desc = QLabel(self.item.descricao or "")
        self.label_desc.setStyleSheet("color: #666; font-size: 11px;")
        self.label_desc.setWordWrap(True)

        local_texto = getattr(self.item, 'local', None) or 'Não informado'
        self.label_local = QLabel(f"📍 Local: {local_texto}")
        self.label_local.setStyleSheet("color: #777; font-size: 11px;")

        # Tipo (Perdido / Achado) e situação (validação) em uma linha só
        tipo = getattr(self.item, 'tipo_item', '') or ''
        cor_tipo = "#d9534f" if tipo.lower() == 'perdido' else "#5cb85c"
        texto_status, cor_status = STATUS_VISUAL.get(self.item.status, (self.item.status, "#555555"))
        self.label_status = QLabel(
            f"<span style='color:{cor_tipo}; font-weight:bold;'>{tipo.upper()}</span>"
            f" &nbsp;•&nbsp; <span style='color:{cor_status}; font-weight:bold;'>{texto_status}</span>")
        self.label_status.setStyleSheet("font-size: 11px;")

        info_layout.addWidget(self.label_nome)
        info_layout.addWidget(self.label_desc)
        info_layout.addWidget(self.label_local)
        info_layout.addWidget(self.label_status)

        # Se foi rejeitado, mostra o motivo no próprio cartão
        if self.item.status == 'Rejeitado' and getattr(self.item, 'motivo_rejeicao', None):
            self.label_motivo = QLabel(f"Motivo: {self.item.motivo_rejeicao}")
            self.label_motivo.setWordWrap(True)
            self.label_motivo.setStyleSheet("color: #c53030; font-size: 11px;")
            info_layout.addWidget(self.label_motivo)

        # Se já foi entregue, mostra quem retirou
        if self.item.status == 'Entregue' and getattr(self.item, 'retirado_por', None):
            self.label_retirado = QLabel(f"Retirado por: {self.item.retirado_por}")
            self.label_retirado.setWordWrap(True)
            self.label_retirado.setStyleSheet("color: #718096; font-size: 11px;")
            info_layout.addWidget(self.label_retirado)

        info_layout.addStretch()

        layout.addLayout(info_layout)
        layout.setStretchFactor(info_layout, 1)
