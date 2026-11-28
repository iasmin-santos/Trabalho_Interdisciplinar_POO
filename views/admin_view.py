from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QMessageBox, QHeaderView, QInputDialog, QAbstractItemView, QLineEdit
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

# Cor de fundo da célula de status
CORES_STATUS = {
    'Pendente': '#fff3cd',
    'Ativo': '#d4edda',
    'Rejeitado': '#f8d7da',
    'Entregue': '#e2e3e5',
}
ROTULOS_STATUS = {
    'Pendente': 'Pendente',
    'Ativo': 'Validado',
    'Rejeitado': 'Rejeitado',
    'Entregue': 'Entregue',
}
MOTIVO_MIN_CARACTERES = 5
NOME_MIN_CARACTERES = 3


class AdminView(QMainWindow):
    """Painel do administrador. A tela só mostra os dados e avisa o controller por sinais."""

    atualizar_solicitado = Signal()
    cadastrar_solicitado = Signal()
    validar_solicitado = Signal(int)            # id_item
    rejeitar_solicitado = Signal(int, str)      # id_item, motivo
    entregar_solicitado = Signal(int, str)      # id_item, nome de quem retirou
    excluir_solicitado = Signal(int)            # id_item

    def __init__(self, item_model=None):
        super().__init__()
        self.item_model = item_model

        self.setWindowTitle("Painel Administrativo - Validação de Itens (IFMG)")
        self.resize(1050, 560)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout_principal = QVBoxLayout(central_widget)
        layout_principal.setContentsMargins(20, 20, 20, 20)
        layout_principal.setSpacing(15)

        titulo = QLabel("Painel de Validação de Itens")
        titulo.setStyleSheet("font-size: 18px; font-weight: bold; color: #278c43;")
        layout_principal.addWidget(titulo)

        self.label_resumo = QLabel("")
        self.label_resumo.setStyleSheet("color: #555; font-size: 12px;")
        layout_principal.addWidget(self.label_resumo)

        # Tabela de itens
        self.tabela_itens = QTableWidget()
        self.tabela_itens.setColumnCount(8)
        self.tabela_itens.setHorizontalHeaderLabels(
            ["ID", "Título / Categoria", "Tipo", "Local", "Status", "Cadastrado por", "Retirado por", "Descrição"])
        self.tabela_itens.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela_itens.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela_itens.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        header = self.tabela_itens.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.Stretch)
        header.setSectionResizeMode(7, QHeaderView.Stretch)

        layout_principal.addWidget(self.tabela_itens)

        # Botões de ação
        layout_botoes = QHBoxLayout()

        self.btn_atualizar = QPushButton("Atualizar Lista")
        self.btn_cadastrar_item = QPushButton("Cadastrar Novo Item")
        self.btn_excluir_item = QPushButton("Excluir Item Selecionado")
        self.btn_validar = QPushButton("Validar Item")
        self.btn_rejeitar = QPushButton("Rejeitar Item")
        self.btn_entregar = QPushButton("Confirmar Resgate")

        estilo_btn = """
            QPushButton {
                background-color: #278c43;
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 10px 15px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1e6b33;
            }
            QPushButton:disabled {
                background-color: #b5b5b5;
                color: #eeeeee;
            }
        """

        def estilo(cor, cor_hover):
            return estilo_btn.replace("#278c43", cor).replace("#1e6b33", cor_hover)

        self.btn_atualizar.setStyleSheet(estilo("#555555", "#333333"))
        self.btn_cadastrar_item.setStyleSheet(estilo("#2b6cb0", "#2c5282"))
        self.btn_excluir_item.setStyleSheet(estilo("#c53030", "#9b2c2c"))
        self.btn_validar.setStyleSheet(estilo_btn)
        self.btn_rejeitar.setStyleSheet(estilo("#dd6b20", "#c05621"))
        self.btn_entregar.setStyleSheet(estilo("#1e5c2b", "#143e1d"))

        layout_botoes.addWidget(self.btn_atualizar)
        layout_botoes.addWidget(self.btn_cadastrar_item)
        layout_botoes.addWidget(self.btn_excluir_item)
        layout_botoes.addStretch()
        layout_botoes.addWidget(self.btn_rejeitar)
        layout_botoes.addWidget(self.btn_validar)
        layout_botoes.addWidget(self.btn_entregar)

        layout_principal.addLayout(layout_botoes)

        # Conexões
        self.btn_atualizar.clicked.connect(lambda *_: self.atualizar_solicitado.emit())
        self.btn_cadastrar_item.clicked.connect(lambda *_: self.cadastrar_solicitado.emit())
        self.btn_excluir_item.clicked.connect(self.acao_excluir_item)
        self.btn_validar.clicked.connect(self.acao_validar_item)
        self.btn_rejeitar.clicked.connect(self.acao_rejeitar_item)
        self.btn_entregar.clicked.connect(self.acao_confirmar_resgate)
        self.tabela_itens.itemSelectionChanged.connect(self._atualizar_botoes)

        self._atualizar_botoes()
        if self.item_model:
            self.carregar_dados_tabela()

    def set_item_model(self, item_model):
        """Injeta o modelo de itens para que a view possa buscar os dados."""
        self.item_model = item_model
        self.carregar_dados_tabela()

    # ------------------------------------------------------------------
    def carregar_dados_tabela(self):
        """Busca os itens no banco e preenche a tabela (pendentes primeiro)."""
        if not self.item_model:
            return

        id_selecionado = self._id_selecionado()
        try:
            itens = self.item_model.obter_todos_itens()
            ordem = {'Pendente': 0, 'Ativo': 1, 'Rejeitado': 2, 'Entregue': 3}
            itens.sort(key=lambda i: (ordem.get(i.status, 9), -(i.id_item or 0)))

            self.tabela_itens.setRowCount(len(itens))
            for linha, item in enumerate(itens):
                dono = item.nome_dono or "Administração / sem cadastro"
                if item.email_dono:
                    dono = f"{item.nome_dono} ({item.email_dono})"
                valores = [
                    str(item.id_item), item.titulo or "", item.tipo_item, item.local or "",
                    ROTULOS_STATUS.get(item.status, item.status), dono,
                    item.retirado_por or "", item.descricao or ""
                ]
                for coluna, texto in enumerate(valores):
                    celula = QTableWidgetItem(texto)
                    if coluna == 4:
                        celula.setBackground(QColor(CORES_STATUS.get(item.status, '#ffffff')))
                        celula.setForeground(QColor('#333333'))
                    if coluna == 7 and item.status == 'Rejeitado' and item.motivo_rejeicao:
                        celula.setToolTip(f"Motivo da rejeição: {item.motivo_rejeicao}")
                    if coluna == 6 and item.retirado_por and item.data_entrega:
                        celula.setToolTip(f"Retirado em {item.data_entrega}")
                    self.tabela_itens.setItem(linha, coluna, celula)
                self.tabela_itens.item(linha, 0).setData(Qt.ItemDataRole.UserRole, item.status)

            total_pendentes = sum(1 for i in itens if i.status == 'Pendente')
            self.label_resumo.setText(
                f"{len(itens)} item(ns) no total | {total_pendentes} aguardando validação")

            if id_selecionado is not None:
                self._selecionar_id(id_selecionado)
        except Exception as e:
            print(f"[ERRO] Falha ao carregar dados na tabela admin: {e}")
        self._atualizar_botoes()

    # ------------------------------------------------------------------
    def _linha_selecionada(self):
        return self.tabela_itens.currentRow() if self.tabela_itens.selectedItems() else -1

    def _id_selecionado(self):
        linha = self._linha_selecionada()
        if linha < 0:
            return None
        celula = self.tabela_itens.item(linha, 0)
        return int(celula.text()) if celula else None

    def _status_selecionado(self):
        linha = self._linha_selecionada()
        if linha < 0:
            return None
        celula = self.tabela_itens.item(linha, 0)
        return celula.data(Qt.ItemDataRole.UserRole) if celula else None

    def _selecionar_id(self, id_item):
        for linha in range(self.tabela_itens.rowCount()):
            if self.tabela_itens.item(linha, 0).text() == str(id_item):
                self.tabela_itens.selectRow(linha)
                return

    def _atualizar_botoes(self):
        """Só habilita o botão que faz sentido para o status do item selecionado."""
        status = self._status_selecionado()
        self.btn_validar.setEnabled(status == 'Pendente')
        self.btn_rejeitar.setEnabled(status == 'Pendente')
        self.btn_entregar.setEnabled(status == 'Ativo')
        self.btn_excluir_item.setEnabled(status is not None)

    # ------------------------------------------------------------------
    def acao_validar_item(self):
        id_item = self._id_selecionado()
        if id_item is None:
            QMessageBox.warning(self, "Aviso", "Selecione um item pendente na tabela.")
            return
        resposta = QMessageBox.question(
            self, "Validar item",
            f"Validar o item ID {id_item}? Ele passará a aparecer nas postagens e o "
            "usuário será avisado.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if resposta == QMessageBox.StandardButton.Yes:
            self.validar_solicitado.emit(id_item)

    def acao_rejeitar_item(self):
        id_item = self._id_selecionado()
        if id_item is None:
            QMessageBox.warning(self, "Aviso", "Selecione um item pendente na tabela.")
            return

        # O motivo é obrigatório: repete o pedido até vir um texto válido ou o admin cancelar
        texto_inicial = ""
        while True:
            motivo, confirmou = QInputDialog.getMultiLineText(
                self, "Rejeitar item",
                "Explique ao usuário por que o item foi rejeitado (obrigatório).\n"
                "Esta mensagem será enviada a ele por e-mail e no sistema:",
                texto_inicial)
            if not confirmou:
                return
            motivo = motivo.strip()
            if len(motivo) >= MOTIVO_MIN_CARACTERES:
                break
            texto_inicial = motivo
            QMessageBox.warning(
                self, "Motivo obrigatório",
                f"Escreva o motivo da rejeição (mínimo de {MOTIVO_MIN_CARACTERES} caracteres).")

        self.rejeitar_solicitado.emit(id_item, motivo)

    def acao_confirmar_resgate(self):
        id_item = self._id_selecionado()
        if id_item is None:
            QMessageBox.warning(self, "Aviso", "Selecione um item validado na tabela.")
            return

        # Registra quem retirou o item: repete o pedido até vir um nome válido ou o admin cancelar
        nome_inicial = ""
        while True:
            nome, confirmou = QInputDialog.getText(
                self, "Confirmar resgate",
                f"Nome completo de quem retirou o item ID {id_item} (obrigatório):",
                QLineEdit.EchoMode.Normal, nome_inicial)
            if not confirmou:
                return
            nome = nome.strip()
            if len(nome) >= NOME_MIN_CARACTERES:
                break
            nome_inicial = nome
            QMessageBox.warning(
                self, "Nome obrigatório",
                "Informe o nome de quem retirou o item para registrar o resgate.")

        self.entregar_solicitado.emit(id_item, nome)

    def acao_excluir_item(self):
        id_item = self._id_selecionado()
        if id_item is None:
            QMessageBox.warning(self, "Aviso", "Selecione um item na tabela para excluir.")
            return
        resposta = QMessageBox.question(
            self, "Confirmação",
            f"Tem certeza que deseja excluir o item ID {id_item}? Esta ação não pode ser desfeita.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if resposta == QMessageBox.StandardButton.Yes:
            self.excluir_solicitado.emit(id_item)
