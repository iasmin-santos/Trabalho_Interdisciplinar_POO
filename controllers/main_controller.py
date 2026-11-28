import shutil
import os
import time
from abc import ABC, abstractmethod
from PySide6.QtWidgets import (QMessageBox, QListWidgetItem, QFileDialog, QPushButton, QHBoxLayout, QDialog, QLabel, QLineEdit, QCheckBox, QInputDialog, QBoxLayout)
from PySide6.QtCore import Qt, QObject, QEvent
from PySide6.QtGui import QCursor, QPixmap
from views.item_card import ItemCardWidget
from views.admin_view import AdminView
from views.dialogo_verifcacao import DialogoVerificacaoEmail
from views.dialogo_nova_senha import DialogoNovaSenha, TAMANHO_MINIMO
from views.dialogo_editar_dados import DialogoEditarDados
from views.dialogo_notificacoes import DialogoNotificacoes
from views.painel_lateral import PainelLateral
from services.email_service import EmailService
from services.notificacao_service import NotificacaoService
from models.notificacao import NotificacaoModel

class MainController(QObject):  
    """
    Controlador principal do sistema aplicando o padrão estrutural MVC,
    conectando diretamente a visualização (MainView) aos modelos de dados.
    """
    def __init__(self, view, item_model, usuario_model):
        super().__init__()  

        # Atributos de instância encapsulando as camadas do MVC 
        self.view = view
        self.item_model = item_model
        self.usuario_model = usuario_model
        self.email_service = EmailService()
        self.notificacao_model = NotificacaoModel(usuario_model.db)
        self.notificacao_service = NotificacaoService(self.notificacao_model, self.email_service)

        # Sessão: quem está logado e por qual porta entrou
        self.usuario_atual = None     # dict com os dados do usuário logado
        self.modo_admin = False       # True quando entrou por "Acesso Administrativo"
        self.painel_lateral = None
        self.btn_menu = None

        # Variáveis de controle de sessão e janelas flutuantes
        self.foto_selecionada_path = None
        self.dialog_cadastro = None
        self.dialog_perdido = None
        self.dialog_encontrado = None
        self.admin_view = None

        # Inicialização das rotinas e conexões de eventos
        self.conectar_eventos()
        self.atualizar_grid_itens()

        # O sistema abre direto na tela principal, em modo visitante (só visualiza os itens).
        # Para cadastrar item ou acessar o menu, a pessoa faz login pelo botão "Entrar".
        if self.view.main_ui:
            self.view.main_ui.show()

    def conectar_eventos(self):
        """Mapeia os cliques dos botões da View para os métodos do Controller."""
      # --- LOGIN ---
        if self.view.login_ui:
            # Tenta localizar qualquer botão de login gerado pelo XML
            btn_orig = (self.view.login_ui.findChild(QPushButton, "btn_entrar") or 
                        self.view.login_ui.findChild(QPushButton, "btn_entrar_admin") or 
                        getattr(self.view.login_ui, "btn_entrar", None))
            
            if btn_orig and btn_orig.parentWidget():
                parent = btn_orig.parentWidget()
                
                # Esconde o botão original do XML para não haver sobreposição
                btn_orig.hide()
                
                from PySide6.QtWidgets import QVBoxLayout
                
                # Aproveita o layout existente do container ou cria um novo
                layout = parent.layout()
                if not layout:
                    layout = QVBoxLayout(parent)
                
                # Instancia os dois novos botões dinamicamente no mesmo container
                self.btn_entrar_usr = QPushButton("Entrar como Usuário")
                self.btn_entrar_adm = QPushButton("Acesso Administrativo (Servidor)")
                
                # Estilização verde consistente
                estilo_btn = """
                    QPushButton {
                        background-color: #278c43;
                        color: white;
                        font-weight: bold;
                        border-radius: 6px;
                        padding: 10px;
                        font-size: 13px;
                    }
                    QPushButton:hover {
                        background-color: #1e6b33;
                    }
                """
                
                self.btn_entrar_usr.setStyleSheet(estilo_btn)
                self.btn_entrar_adm.setStyleSheet(estilo_btn.replace("#278c43", "#1e5c2b").replace("#1e6b33", "#143e1d"))
                
                # Adiciona ambos os botões ao layout vertical
                layout.addWidget(self.btn_entrar_usr)
                layout.addWidget(self.btn_entrar_adm)
                
                # Conecta os novos botões aos métodos correspondentes
                self.btn_entrar_usr.clicked.connect(self.acao_login)
                self.btn_entrar_adm.clicked.connect(self.acao_login_admin)

        # --- CADASTRO NOVO USUÁRIO ---
        if self.view.login_ui and hasattr(self.view.login_ui, 'label_registro'):
            label = self.view.login_ui.label_registro

            texto_html = (
                '<html><body><p align="center">'
                'Não tem conta ainda? '
                '<a href="#cadastrar" style="color: #278c43; font-weight: bold; text-decoration: none;">'
                'Cadastre-se aqui</a>'
                '</p></body></html>'
            )
            label.setText(texto_html)

            label.setOpenExternalLinks(False)
            label.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
            label.setCursor(QCursor(Qt.PointingHandCursor))
            label.linkActivated.connect(self.acao_abrir_cadastro_usuario)
            
        # --- TELA PRINCIPAL (Ações e Barra de Busca) ---
        if self.view.main_ui:
            self.view.main_ui.btn_perdi.clicked.connect(self.acao_perdi_item) 
            self.view.main_ui.btn_encontrei.clicked.connect(self.acao_encontrei_item)
                   
            ui = self.view.main_ui

            self.btn_painel_admin = QPushButton("Painel Administrativo")
            self.btn_painel_admin.setFixedSize(200, 36)
            self.btn_painel_admin.setCursor(Qt.PointingHandCursor)
            self.btn_painel_admin.setStyleSheet("""
                QPushButton {
                    background-color: #2e8b47;
                    color: white;
                    font-weight: bold;
                    font-size: 13px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #1e5c2b;
                }
            """)
            self.btn_painel_admin.clicked.connect(self.abrir_painel_admin)

            # Cria uma linha: [ÚLTIMAS POSTAGENS ............ Painel Administrativo]
            linha_titulo = QHBoxLayout()
            ui.verticalLayout_list.removeWidget(ui.label_ultimas)
            linha_titulo.addWidget(ui.label_ultimas)
            linha_titulo.addStretch()
            linha_titulo.addWidget(self.btn_painel_admin)

            # Insere a linha no topo do layout da lista (antes do scrollArea)
            ui.verticalLayout_list.insertLayout(0, linha_titulo)

            #"esconde" o botão de painel administrativo, por padrão. 
            self.btn_painel_admin.setVisible(False)
            # ---------------------------------------------------------
            
            if hasattr(self.view.main_ui, 'lineEdit_busca'):
                self.view.main_ui.lineEdit_busca.textChanged.connect(self.filtrar_itens)

        self._conectar_esqueci_senha()
        self._adicionar_mostrar_senha_login()
        self._adicionar_menu_lateral()

    def acao_login(self):
        """Autenticação de usuário comum."""
        ui = self.view.login_ui
        if not ui:
            return

        email = ui.lineEdit_email.text().strip()
        senha = ui.lineEdit_senha.text()

        if not email or not senha:
            QMessageBox.warning(ui, "Aviso", "Por favor, preencha o e-mail e a senha.")
            return

        if self.usuario_model.verificar_login(email, senha):
            print("[CONTROLLER]: Login efetuado com sucesso! Abrindo tela principal...")
            self._iniciar_sessao(email, modo_admin=False)
        else:
            print("[CONTROLLER]: Acesso negado. Credenciais incorretas.")
            QMessageBox.critical(ui, "Erro de Acesso", "E-mail ou senha incorretos.")

    def acao_login_admin(self):
        """Valida as credenciais de administrador na tela de login principal."""
        ui = self.view.login_ui
        if not ui:
            return

        email = ui.lineEdit_email.text().strip()
        senha = ui.lineEdit_senha.text()

        if not email or not senha:
            QMessageBox.warning(ui, "Aviso", "Por favor, preencha o e-mail e a senha para o acesso administrativo.")
            return

        if self.usuario_model.verificar_login_admin(email, senha):
            print("[CONTROLLER]: Acesso administrativo autorizado com sucesso!")
            if self.admin_view is not None:
                self.admin_view.close()
            self._iniciar_sessao(email, modo_admin=True)
        else:
            print("[CONTROLLER]: Acesso administrativo negado. Credenciais inválidas ou sem privilégios.")
            QMessageBox.critical(
                ui,
                "Acesso Negado",
                "E-mail ou senha incorretos, ou você não possui permissões de administrador (funcionário)."
            )

    # ------------------------------------------------------------------
    # Sessão (quem está logado)
    # ------------------------------------------------------------------
    def _iniciar_sessao(self, email, modo_admin):
        """Guarda quem entrou e abre a tela principal já com os itens certos para essa pessoa."""
        self.usuario_atual = self.usuario_model.obter_por_email(email)
        self.modo_admin = modo_admin

        self.btn_painel_admin.setVisible(modo_admin)
        self._atualizar_painel_lateral()
        self.atualizar_grid_itens()

        self.view.login_ui.close()
        self.view.main_ui.show()
        self.view.main_ui.raise_()
        self.view.main_ui.activateWindow()

        nao_lidas = self._contar_nao_lidas()
        if nao_lidas:
            QMessageBox.information(
                self.view.main_ui, "Notificações",
                f"Você tem {nao_lidas} notificação(ões) nova(s). Abra o menu (☰) para ver."
            )

    def abrir_login(self):
        """Mostra a janela de login (a tela principal continua aberta atrás)."""
        login = self.view.login_ui
        if not login:
            return
        login.show()
        login.raise_()
        login.activateWindow()

    def _exigir_login(self):
        """Visitantes só visualizam. Retorna True se há alguém logado; senão pede o login."""
        if self.usuario_atual:
            return True
        QMessageBox.information(
            self.view.main_ui, "Login necessário",
            "Para cadastrar um item perdido ou achado, entre na sua conta ou cadastre-se."
        )
        self.abrir_login()
        return False

    def _id_usuario_atual(self):
        return self.usuario_atual['id_usuarios'] if self.usuario_atual else None

    def _contar_nao_lidas(self):
        if not self.usuario_atual:
            return 0
        return self.notificacao_model.contar_nao_lidas(self._id_usuario_atual())

    def _status_inicial_item(self):
        """Itens de usuários começam Pendentes; os cadastrados por administrador já nascem validados."""
        return 'Ativo' if self.modo_admin else 'Pendente'

    def _mensagem_apos_cadastro(self):
        if self.modo_admin:
            return "Item cadastrado e já publicado!"
        return (
            "Item enviado para validação!\n\n"
            "Ele aparece para você com o status 'Aguardando validação' e só ficará visível "
            "para as outras pessoas depois que um administrador validar. "
            "Você será avisado por e-mail e no sistema."
        )

    def _depois_de_alterar_itens(self):
        """Redesenha a tela principal e o painel do administrador (se estiver aberto)."""
        self.atualizar_grid_itens()
        if self.admin_view is not None:
            self.admin_view.carregar_dados_tabela()

    def acao_sair(self):
        """Encerra a sessão e volta para a tela principal em modo visitante."""
        main_ui = self.view.main_ui
        resposta = QMessageBox.question(
            main_ui, "Sair", "Deseja sair da sua conta?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resposta != QMessageBox.StandardButton.Yes:
            return

        if self.admin_view is not None:
            self.admin_view.close()
        self.btn_painel_admin.setVisible(False)
        if hasattr(main_ui, "lineEdit_busca"):
            main_ui.lineEdit_busca.clear()

        self.usuario_atual = None
        self.modo_admin = False
        if self.painel_lateral:
            self.painel_lateral.hide()
            self.painel_lateral.definir_usuario(None)
            self.painel_lateral.definir_nao_lidas(0)
        self._atualizar_texto_botao_menu()

        # Limpa o login para a próxima pessoa não ver e-mail/senha de quem saiu
        login = self.view.login_ui
        login.lineEdit_email.clear()
        login.lineEdit_senha.clear()
        if hasattr(login, "chk_mostrar_senha_login"):
            login.chk_mostrar_senha_login.setChecked(False)

        self.atualizar_grid_itens()   # visitante só vê os itens validados

    def acao_perdi_item(self):
        """Instancia a tela de itens perdidos e injeta os filtros de eventos via POO."""
        if not self._exigir_login():
            return
        self.dialog_perdido = self.view.carregar_ui('perdido.ui')
        if self.dialog_perdido:
            self.foto_selecionada_path = None
            self.dialog_perdido.btn_cancelar.clicked.connect(self.dialog_perdido.close) 
            self.dialog_perdido.btn_cadastrar.clicked.connect(self.salvar_item_perdido) 
            
            if hasattr(self.dialog_perdido, 'label_foto'):
                label = self.dialog_perdido.label_foto
                label.setAttribute(Qt.WA_TransparentForMouseEvents, False)
                label.setCursor(QCursor(Qt.PointingHandCursor))
                label.installEventFilter(self)
                label.setProperty("janela_mae", self.dialog_perdido)

            self.dialog_perdido.exec()

    def acao_encontrei_item(self):
        """Instancia a tela de itens achados e injeta os filtros de eventos via POO."""
        if not self._exigir_login():
            return
        self.dialog_encontrado = self.view.carregar_ui('cadastro.ui')
        if self.dialog_encontrado:
            self.foto_selecionada_path = None
            self.dialog_encontrado.btn_cancelar.clicked.connect(self.dialog_encontrado.close) 
            self.dialog_encontrado.btn_cadastrar.clicked.connect(self.salvar_item_encontrado) 
            
            if hasattr(self.dialog_encontrado, 'label_foto'):
                label = self.dialog_encontrado.label_foto
                label.setAttribute(Qt.WA_TransparentForMouseEvents, False)
                label.setCursor(QCursor(Qt.PointingHandCursor))
                label.installEventFilter(self)
                label.setProperty("janela_mae", self.dialog_encontrado)

            self.dialog_encontrado.exec()

    def _processar_copia_foto(self):
        caminho_foto_banco = None
        if self.foto_selecionada_path and os.path.exists(self.foto_selecionada_path):
            try:
                if not os.path.exists("fotos_itens"):
                    os.makedirs("fotos_itens")
                
                nome_arquivo = f"{int(time.time())}_{os.path.basename(self.foto_selecionada_path)}"
                destino = os.path.join("fotos_itens", nome_arquivo)
                
                shutil.copy(self.foto_selecionada_path, destino)
                caminho_foto_banco = destino
            except Exception as e:
                print(f"Erro ao processar imagem de forma encapsulada: {e}")
        return caminho_foto_banco

    def salvar_item_perdido(self):
        """Captura os dados da interface, instancia o domínio e delega a inserção."""
        ui = self.dialog_perdido
        if not ui:
            return

        titulo = ui.txt_nome_item.text().strip() if hasattr(ui, 'txt_nome_item') else ""
        detalhes = ui.txt_descricao.toPlainText().strip() if hasattr(ui, 'txt_descricao') else ""
        local_item = ui.txt_local.text().strip() if hasattr(ui, 'txt_local') else "Não especificado"
        hora_perda = ui.timeEdit.time().toString("HH:mm") if hasattr(ui, 'timeEdit') else ""

        if not titulo:
            QMessageBox.warning(ui, "Aviso", "Por favor, preencha o campo Nome do Item.")
            return

        descricao_completa = f"{detalhes}\n(Hora provável da perda: {hora_perda})" if hora_perda else detalhes
        caminho_foto_banco = self._processar_copia_foto()

        try:
            from models.item import ItemPerdido
            item_perdido = ItemPerdido(
                titulo=titulo,
                descricao=descricao_completa,
                local=local_item if local_item else "Campus",
                foto_path=caminho_foto_banco,
                status=self._status_inicial_item(),
                id_usuario=self._id_usuario_atual()
            )
            item_perdido.validar()
        except Exception as erro_validacao:
            QMessageBox.warning(ui, "Erro de Validação", str(erro_validacao))
            return

        if self.item_model.cadastrar_item(item_perdido.to_dict()):
            QMessageBox.information(ui, "Sucesso", self._mensagem_apos_cadastro())
            ui.close()
            self._depois_de_alterar_itens()
        else:
            QMessageBox.critical(ui, "Erro", "Erro ao salvar no banco de dados.")

    def salvar_item_encontrado(self):
        """Agrupa os dados, instancia a classe ItemAchado e envia ao modelo."""
        ui = self.dialog_encontrado
        if not ui:
            return

        quem_encontrou = ui.txt_nome_encontrou.text().strip() if hasattr(ui, 'txt_nome_encontrou') else "Anônimo"
        categoria = ui.txt_categoria.text().strip() if hasattr(ui, 'txt_categoria') else ""
        local_item = ui.txt_local.text().strip() if hasattr(ui, 'txt_local') else ""
        data_achado = ui.dateEdit.date().toString("dd/MM/yyyy") if hasattr(ui, 'dateEdit') else ""
        hora_achado = ui.timeEdit.time().toString("HH:mm") if hasattr(ui, 'timeEdit') else ""

        if not categoria:
            QMessageBox.warning(ui, "Aviso", "Por favor, preencha o Tipo de Item / Categoria.")
            return

        if not local_item:
            QMessageBox.warning(ui, "Aviso", "Por favor, preencha o Local Onde Encontrou.")
            return

        descricao_completa = f"Encontrado por: {quem_encontrou}. Data: {data_achado} às {hora_achado}."
        caminho_foto_banco = self._processar_copia_foto()

        try:
            from models.item import ItemAchado
            item_achado = ItemAchado(
                titulo=categoria,
                descricao=descricao_completa,
                local=local_item,
                foto_path=caminho_foto_banco,
                status=self._status_inicial_item(),
                id_usuario=self._id_usuario_atual()
            )
            item_achado.validar()
        except Exception as erro_validacao:
            QMessageBox.warning(ui, "Erro de Validação", str(erro_validacao))
            return

        if self.item_model.cadastrar_item(item_achado.to_dict()):
            QMessageBox.information(ui, "Sucesso", self._mensagem_apos_cadastro())
            ui.close()
            self._depois_de_alterar_itens()
        else:
            QMessageBox.critical(ui, "Erro", "Erro ao salvar o item encontrado no banco de dados.")

    def clique_na_foto(self, event):
        """Mapeia o clique físico no componente de imagem via propriedades polimórficas."""
        label_clicado = self.sender() if self.sender() else None
        
        if not label_clicado and self.dialog_perdido:
            if hasattr(self.dialog_perdido, 'label_foto') and self.dialog_perdido.label_foto.underMouse():
                label_clicado = self.dialog_perdido.label_foto
        if not label_clicado and self.dialog_encontrado:
            if hasattr(self.dialog_encontrado, 'label_foto') and self.dialog_encontrado.label_foto.underMouse():
                label_clicado = self.dialog_encontrado.label_foto

        if label_clicado:
            janela_pai = label_clicado.property("janela_mae")
            self.abrir_seletor_arquivos(janela_pai, label_clicado)
 
    def abrir_seletor_arquivos(self, janela_atual, label_alvo):
        """Encapsula a chamada nativa do gerenciador de arquivos do sistema operacional."""
        arquivo, _ = QFileDialog.getOpenFileName(
            janela_atual,
            "Selecionar Foto do Item",
            "",
            "Imagens (*.png *.jpg *.jpeg)"
        )
        if arquivo:
            self.definir_foto_no_label(arquivo, label_alvo)

    def selecionar_foto(self, janela_atual, label_alvo):
        """Interface redundante mantida para compatibilidade interna do fluxo."""
        self.abrir_seletor_arquivos(janela_atual, label_alvo)

    def evento_arrastar_entrar(self, event):
        """Manipulação polimórfica de eventos Drag and Drop."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def evento_soltar_foto(self, event, label_alvo):
        """Manipulação polimórfica de recepção de arquivos externos via Drop."""
        urls = event.mimeData().urls()
        if urls:
            arquivo = urls[0].toLocalFile()
            if arquivo.lower().endswith(('.png', '.jpg', '.jpeg')):
                self.definir_foto_no_label(arquivo, label_alvo)
                event.acceptProposedAction()

    def definir_foto_no_label(self, arquivo_path, label_alvo):
        """Aplica o tratamento e redimensionamento da imagem de forma encapsulada."""
        self.foto_selecionada_path = arquivo_path
        pixmap = QPixmap(arquivo_path)
        pixmap_redimensionado = pixmap.scaled(
            label_alvo.width(), 
            label_alvo.height(), 
            Qt.KeepAspectRatio, 
            Qt.SmoothTransformation
        )
        label_alvo.setPixmap(pixmap_redimensionado)
        label_alvo.setAlignment(Qt.AlignCenter)

    def eventFilter(self, watched, event):
        """Intercepta nativamente eventos do Qt."""
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            if watched.objectName() == "label_foto":
                janela_pai = watched.property("janela_mae")
                self.abrir_seletor_arquivos(janela_pai, watched)
                return True  
        return super().eventFilter(watched, event)

    def _termo_busca(self):
        ui = self.view.main_ui
        if ui and hasattr(ui, 'lineEdit_busca'):
            return ui.lineEdit_busca.text().strip()
        return ""

    def atualizar_grid_itens(self, itens=None):
        """Carrega e renderiza os cards dos itens que a pessoa logada pode ver."""
        try:
            if itens is None:
                itens = self.item_model.obter_itens_visiveis(
                    id_usuario=self._id_usuario_atual(),
                    eh_admin=self.modo_admin,
                    termo=self._termo_busca() or None
                )

            from PySide6.QtWidgets import QListWidget

            lista_widget = self.view.findChild(QListWidget)
            if not lista_widget and hasattr(self.view, 'main_ui'):
                lista_widget = self.view.main_ui.findChild(QListWidget)

            if lista_widget:
                lista_widget.clear() 

                for item in itens:
                    item_container = QListWidgetItem(lista_widget)
                    card = ItemCardWidget(item)
                    item_container.setSizeHint(card.sizeHint())
                    lista_widget.setItemWidget(item_container, card)
                print(f"Grid updated successfully! {len(itens)} cards loaded.")
            else:
                print("Aviso: Nenhum componente QListWidget foi localizado na interface gráfica.")
        except Exception as e:
            print(f"Erro crítico ao renderizar os cards na tela: {e}")

    def filtrar_itens(self):
        """Refaz a lista em tempo real conforme o texto da busca (respeitando quem está logado)."""
        if not self.view.main_ui or not hasattr(self.view.main_ui, 'lineEdit_busca'):
            return
        self.atualizar_grid_itens()
        
    def acao_abrir_cadastro_usuario(self):
        """Instancia o formulário e configura dinamicamente as alternâncias visuais."""
        self.dialog_cadastro = self.view.carregar_ui('cadastroUsuario.ui')
        if self.dialog_cadastro:
            self._adicionar_campos_senha(self.dialog_cadastro)

            self.dialog_cadastro.rad_aluno.toggled.connect(self.alternar_campos_formulario)
            self.dialog_cadastro.rad_funcionario.toggled.connect(self.alternar_campos_formulario)

            self.dialog_cadastro.rad_aluno.setChecked(True)
            self.alternar_campos_formulario()
            self.dialog_cadastro.btn_cadastrar.clicked.connect(self.salvar_novo_usuario)
            self.dialog_cadastro.exec()


    def alternar_campos_formulario(self):
        """Gerencia o estado dos componentes visuais com base no tipo selecionado."""
        if not self.dialog_cadastro:
            return
            
        is_aluno = self.dialog_cadastro.rad_aluno.isChecked()
        
        self.dialog_cadastro.txt_curso.setEnabled(is_aluno)
        self.dialog_cadastro.txt_semestre.setEnabled(is_aluno)
        self.dialog_cadastro.txt_ra.setEnabled(is_aluno)
        self.dialog_cadastro.txt_cargo.setEnabled(not is_aluno)
        
        if is_aluno:
            self.dialog_cadastro.txt_cargo.clear()
        else:
            self.dialog_cadastro.txt_curso.clear()
            self.dialog_cadastro.txt_semestre.clear()
            self.dialog_cadastro.txt_ra.clear()

    def verificar_email_por_codigo(self, ui, email):
        """Envia o código e abre a janela de verificação. Retorna True se confirmou."""
        try:
            self.email_service.enviar_codigo(email)
        except RuntimeError as erro:
            QMessageBox.critical(ui, "Erro ao enviar e-mail", str(erro))
            return False

        dialogo = DialogoVerificacaoEmail(ui, email, self.email_service)
        return dialogo.exec() == QDialog.DialogCode.Accepted

    def _localizar_no_layout(self, layout, widget):
        """Procura o widget dentro do layout (inclusive em layouts aninhados)."""
        if layout is None:
            return None
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item.widget() is widget:
                return layout, i
            achado = self._localizar_no_layout(item.layout(), widget)
            if achado:
                return achado
        return None

    def _adicionar_campos_senha(self, ui):
        """Cria 'Confirme a senha' e 'Mostrar senha' logo abaixo do campo de senha."""
        ui.txt_senha.setEchoMode(QLineEdit.EchoMode.Password)

        label = QLabel("Confirme a senha:")
        ui.txt_confirmar_senha = QLineEdit()
        ui.txt_confirmar_senha.setEchoMode(QLineEdit.EchoMode.Password)
        ui.txt_confirmar_senha.setPlaceholderText("Digite a senha novamente")
        # Copia o visual do campo de senha para os dois ficarem iguais
        ui.txt_confirmar_senha.setStyleSheet(ui.txt_senha.styleSheet())
        ui.txt_confirmar_senha.setMinimumHeight(ui.txt_senha.minimumHeight())
        label.setFont(ui.txt_senha.parentWidget().font())

        ui.chk_mostrar_senha = QCheckBox("Mostrar senha")
        ui.chk_mostrar_senha.toggled.connect(
            lambda marcado: self._alternar_visibilidade_senha(ui, marcado)
        )

        achado = self._localizar_no_layout(ui.txt_senha.parentWidget().layout(), ui.txt_senha)
        if achado and hasattr(achado[0], "insertWidget"):
            layout, indice = achado
            layout.insertWidget(indice + 1, label)
            layout.insertWidget(indice + 2, ui.txt_confirmar_senha)
            layout.insertWidget(indice + 3, ui.chk_mostrar_senha)
            ui.adjustSize()
        else:
            print("[AVISO] Não foi possível inserir o campo de confirmação de senha no layout.")

    def _alternar_visibilidade_senha(self, ui, mostrar):
        modo = QLineEdit.EchoMode.Normal if mostrar else QLineEdit.EchoMode.Password
        ui.txt_senha.setEchoMode(modo)
        ui.txt_confirmar_senha.setEchoMode(modo)

    def salvar_novo_usuario(self):
        """Captura os dados da interface, instancia o domínio (Aluno/Funcionário) e valida."""
        ui = self.dialog_cadastro
        if not ui:
            return
        
        nome = ui.txt_nome.text().strip()
        email = ui.txt_email.text().strip()
        senha = ui.txt_senha.text()
        nascimento = ui.date_nascimento.date().toString("yyyy-MM-dd")
        tipo = "aluno" if ui.rad_aluno.isChecked() else "funcionario"
        periodo = "Integral" if ui.rad_integral.isChecked() else "Noturno"

        if not nome or not email or not senha:
            QMessageBox.warning(ui, "Aviso", "Preencha os campos obrigatórios (Nome, E-mail e Senha).")
            return

        if len(senha) < TAMANHO_MINIMO:
            QMessageBox.warning(ui, "Aviso", f"A senha precisa ter pelo menos {TAMANHO_MINIMO} caracteres.")
            return

        confirmacao = ui.txt_confirmar_senha.text() if hasattr(ui, "txt_confirmar_senha") else senha
        if senha != confirmacao:
            QMessageBox.warning(ui, "Aviso", "As senhas não conferem. Digite a mesma senha nos dois campos.")
            return

        try:
            from models.usuario import Aluno, Funcionario
            
            if tipo == "aluno":
                semestre_texto = ui.txt_semestre.text().strip()
                semestre_valor = int(semestre_texto) if semestre_texto.isdigit() else 1
                
                usuario_objeto = Aluno(
                    nome=nome,
                    email=email,
                    senha=senha,
                    data_nascimento=nascimento,
                    ra=ui.txt_ra.text().strip(),
                    curso=ui.txt_curso.text().strip(),
                    periodo=periodo,
                    semestre=semestre_valor
                )
            else:
                usuario_objeto = Funcionario(
                    nome=nome,
                    email=email,
                    senha=senha,
                    data_nascimento=nascimento,
                    cargo=ui.txt_cargo.text().strip()
                )
                
            # Executa o método obrigatório de validação do diagrama
            usuario_objeto.validar()
            
        except Exception as erro_validacao:
            QMessageBox.warning(ui, "Erro de Validação", str(erro_validacao))
            return

        if not EmailService.formato_valido(email):
            QMessageBox.warning(ui, "Aviso", "Digite um e-mail válido.")
            return

        if self.usuario_model.email_ja_cadastrado(email):
            QMessageBox.warning(ui, "Aviso", "Este e-mail já está cadastrado.")
            return

        if not self.verificar_email_por_codigo(ui, email):
            return

        # Envia o objeto estruturado para o modelo de persistência
        if self.usuario_model.cadastrar_usuario(usuario_objeto.to_dict()):
            QMessageBox.information(ui, "Sucesso", "Usuário cadastrado com sucesso!")
            ui.close()
        else:
            QMessageBox.critical(ui, "Erro", "Não foi possível realizar o cadastro no banco de dados.")

    # ------------------------------------------------------------------
    # Login: "Esqueci minha senha" e "Mostrar senha"
    # ------------------------------------------------------------------
    def _conectar_esqueci_senha(self):
        """Acha o 'Esqueci minha senha' na tela de login (pelo texto) e liga ao clique."""
        ui = self.view.login_ui
        if not ui:
            return
        for widget in ui.findChildren(QLabel) + ui.findChildren(QPushButton):
            if "esqueci" not in widget.text().lower():
                continue
            if isinstance(widget, QPushButton):
                widget.clicked.connect(lambda *_: self.acao_esqueci_senha())
            else:
                widget.setText('<a href="#esqueci" style="color: #666666; text-decoration: none;">'
                               'Esqueci minha senha</a>')
                widget.setOpenExternalLinks(False)
                widget.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
                widget.setCursor(QCursor(Qt.PointingHandCursor))
                widget.linkActivated.connect(lambda *_: self.acao_esqueci_senha())
            return
        print("[AVISO] Não encontrei o 'Esqueci minha senha' na tela de login.")

    def acao_esqueci_senha(self):
        """Recuperação de senha: e-mail -> código por e-mail -> nova senha."""
        ui = self.view.login_ui
        email, confirmou = QInputDialog.getText(
            ui, "Recuperar senha", "Digite o e-mail cadastrado:",
            QLineEdit.EchoMode.Normal, ui.lineEdit_email.text().strip()
        )
        if not confirmou:
            return
        email = email.strip()

        if not EmailService.formato_valido(email):
            QMessageBox.warning(ui, "Aviso", "Digite um e-mail válido.")
            return
        if not self.usuario_model.email_ja_cadastrado(email):
            QMessageBox.warning(ui, "Aviso", "Não encontramos cadastro com esse e-mail.")
            return

        if not self.verificar_email_por_codigo(ui, email):
            return

        dialogo = DialogoNovaSenha(ui)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return

        if self.usuario_model.atualizar_senha(email, dialogo.nova_senha()):
            ui.lineEdit_senha.clear()
            QMessageBox.information(ui, "Sucesso", "Senha alterada! Entre com a nova senha.")
        else:
            QMessageBox.critical(ui, "Erro", "Não foi possível alterar a senha.")

    def _adicionar_mostrar_senha_login(self):
        """Cria a caixinha 'Mostrar senha' logo abaixo do campo de senha do login."""
        ui = self.view.login_ui
        if not ui or not hasattr(ui, "lineEdit_senha"):
            return

        ui.lineEdit_senha.setEchoMode(QLineEdit.EchoMode.Password)

        ui.chk_mostrar_senha_login = QCheckBox("Mostrar senha")
        ui.chk_mostrar_senha_login.toggled.connect(
            lambda marcado: ui.lineEdit_senha.setEchoMode(
                QLineEdit.EchoMode.Normal if marcado else QLineEdit.EchoMode.Password
            )
        )

        achado = self._localizar_no_layout(ui.lineEdit_senha.parentWidget().layout(), ui.lineEdit_senha)
        if achado and hasattr(achado[0], "insertWidget"):
            layout, indice = achado
            layout.insertWidget(indice + 1, ui.chk_mostrar_senha_login)
        else:
            print("[AVISO] Não foi possível inserir 'Mostrar senha' no layout do login.")

    # ------------------------------------------------------------------
    # Menu lateral (foto, dados, notificações, sair)
    # ------------------------------------------------------------------
    def _adicionar_menu_lateral(self):
        """Cria o painel lateral e o botão '☰ Menu' ao lado do campo de busca."""
        ui = self.view.main_ui
        if not ui or not hasattr(ui, "lineEdit_busca"):
            return

        self.painel_lateral = PainelLateral(ui)
        self.painel_lateral.foto_solicitada.connect(self.acao_alterar_foto_perfil)
        self.painel_lateral.dados_solicitados.connect(self.acao_meus_dados)
        self.painel_lateral.notificacoes_solicitadas.connect(self.acao_ver_notificacoes)
        self.painel_lateral.sair_solicitado.connect(self.acao_sair)

        busca = ui.lineEdit_busca
        self.btn_menu = QPushButton("Entrar")
        self.btn_menu.setCursor(Qt.PointingHandCursor)
        self.btn_menu.setMinimumWidth(100)
        self.btn_menu.setMinimumHeight(busca.sizeHint().height())
        self.btn_menu.setStyleSheet("""
            QPushButton {
                background-color: #1e5c2b;
                color: white;
                font-weight: bold;
                border-radius: 6px;
                padding: 0 10px;
            }
            QPushButton:hover {
                background-color: #143e1d;
            }
        """)
        self.btn_menu.clicked.connect(self.alternar_painel_lateral)

        achado = self._localizar_no_layout(busca.parentWidget().layout(), busca)
        if achado and isinstance(achado[0], QBoxLayout):
            layout, indice = achado
            linha = QHBoxLayout()
            layout.removeWidget(busca)
            linha.addWidget(busca, 1)       # a busca ocupa o espaço que sobrar
            linha.addWidget(self.btn_menu)
            layout.insertLayout(indice, linha)
        else:
            print("[AVISO] Não foi possível inserir o botão 'Menu' ao lado da busca.")

    def alternar_painel_lateral(self):
        """Logado: abre/fecha o menu lateral. Visitante: o botão 'Entrar' abre o login."""
        if not self.usuario_atual:
            self.abrir_login()
            return
        if not self.painel_lateral:
            return
        self._atualizar_painel_lateral()
        self.painel_lateral.alternar()

    def _atualizar_painel_lateral(self):
        """Atualiza nome, foto e contador de notificações do menu lateral."""
        if not self.painel_lateral:
            return
        self.painel_lateral.definir_usuario(self.usuario_atual)
        nao_lidas = self._contar_nao_lidas()
        self.painel_lateral.definir_nao_lidas(nao_lidas)
        self._atualizar_texto_botao_menu(nao_lidas)

    def _atualizar_texto_botao_menu(self, nao_lidas=0):
        if not self.btn_menu:
            return
        if not self.usuario_atual:
            self.btn_menu.setText("Entrar")
        else:
            self.btn_menu.setText(f"☰ Menu ({nao_lidas})" if nao_lidas else "☰ Menu")

    def acao_alterar_foto_perfil(self):
        if not self.usuario_atual:
            return
        arquivo, _ = QFileDialog.getOpenFileName(
            self.view.main_ui, "Escolher foto de perfil", "", "Imagens (*.png *.jpg *.jpeg)"
        )
        if not arquivo:
            return

        try:
            os.makedirs("fotos_perfil", exist_ok=True)
            extensao = os.path.splitext(arquivo)[1].lower()
            destino = os.path.join("fotos_perfil", f"perfil_{self._id_usuario_atual()}_{int(time.time())}{extensao}")
            shutil.copy(arquivo, destino)
        except OSError as erro:
            QMessageBox.critical(self.view.main_ui, "Erro", f"Não foi possível copiar a imagem: {erro}")
            return

        foto_antiga = self.usuario_atual.get('foto_perfil')
        if self.usuario_model.atualizar_foto_perfil(self._id_usuario_atual(), destino):
            self.usuario_atual['foto_perfil'] = destino
            # Apaga a foto anterior (só se estiver na pasta de fotos de perfil)
            if foto_antiga and os.path.normpath(os.path.dirname(foto_antiga)) == "fotos_perfil" \
                    and os.path.exists(foto_antiga):
                try:
                    os.remove(foto_antiga)
                except OSError:
                    pass
            self._atualizar_painel_lateral()
        else:
            QMessageBox.critical(self.view.main_ui, "Erro", "Não foi possível salvar a foto de perfil.")

    def acao_meus_dados(self):
        """Abre a janela para o usuário editar os próprios dados."""
        if not self.usuario_atual:
            return
        ui = self.view.main_ui
        dialogo = DialogoEditarDados(ui, self.usuario_atual)
        dialogo.alterar_senha_solicitado.connect(lambda: self.acao_alterar_senha(dialogo))
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return

        dados = dialogo.dados()
        email_antigo = self.usuario_atual['email']

        # Trocou de e-mail (além de maiúsculas/minúsculas)? Confirma o novo endereço por código.
        if dados['email'].lower() != email_antigo.lower():
            if self.usuario_model.email_ja_cadastrado(dados['email']):
                QMessageBox.warning(ui, "Aviso", "Este e-mail já está cadastrado em outra conta.")
                return
            if not self.verificar_email_por_codigo(ui, dados['email']):
                return

        if self.usuario_model.atualizar_dados(self._id_usuario_atual(), dados):
            self.usuario_atual = self.usuario_model.obter_por_id(self._id_usuario_atual())
            self._atualizar_painel_lateral()
            QMessageBox.information(ui, "Sucesso", "Seus dados foram atualizados!")
        else:
            QMessageBox.critical(ui, "Erro", "Não foi possível atualizar os dados.")

    def acao_alterar_senha(self, janela_pai):
        """Pede a senha atual e, se estiver certa, deixa definir a nova."""
        senha_atual, confirmou = QInputDialog.getText(
            janela_pai, "Alterar senha", "Digite sua senha atual:", QLineEdit.EchoMode.Password
        )
        if not confirmou:
            return
        if not self.usuario_model.verificar_login(self.usuario_atual['email'], senha_atual):
            QMessageBox.warning(janela_pai, "Aviso", "Senha atual incorreta.")
            return

        dialogo = DialogoNovaSenha(janela_pai)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return

        if self.usuario_model.atualizar_senha(self.usuario_atual['email'], dialogo.nova_senha()):
            QMessageBox.information(janela_pai, "Sucesso", "Senha alterada com sucesso!")
        else:
            QMessageBox.critical(janela_pai, "Erro", "Não foi possível alterar a senha.")

    def acao_ver_notificacoes(self):
        if not self.usuario_atual:
            return
        id_usuario = self._id_usuario_atual()
        notificacoes = self.notificacao_model.listar(id_usuario)
        DialogoNotificacoes(self.view.main_ui, notificacoes).exec()
        self.notificacao_model.marcar_todas_como_lidas(id_usuario)   # só depois de ver
        self._atualizar_painel_lateral()

    # ------------------------------------------------------------------
    # Painel do administrador
    # ------------------------------------------------------------------
    def abrir_painel_admin(self):
        """Abre a janela de administração e liga os botões dela ao controller."""
        try:
            if self.admin_view is None:
                self.admin_view = AdminView(self.item_model)
                self.admin_view.atualizar_solicitado.connect(self.admin_view.carregar_dados_tabela)
                self.admin_view.cadastrar_solicitado.connect(self.abrir_formulario_cadastro_item)
                self.admin_view.validar_solicitado.connect(self.admin_validar_item)
                self.admin_view.rejeitar_solicitado.connect(self.admin_rejeitar_item)
                self.admin_view.entregar_solicitado.connect(self.admin_confirmar_resgate)
                self.admin_view.excluir_solicitado.connect(self.admin_excluir_item)
            else:
                self.admin_view.carregar_dados_tabela()

            self.admin_view.show()
            self.admin_view.raise_()
            self.admin_view.activateWindow()

        except Exception as e:
            print(f"[ERRO] Falha ao abrir AdminView: {e}")
            QMessageBox.critical(None, "Erro Crítico", f"Não foi possível abrir o painel admin:\n{e}")

    def _notificar_dono(self, item, titulo, mensagem):
        """Avisa quem cadastrou o item (no sistema e por e-mail). Itens antigos sem dono são ignorados."""
        if not item or not item.id_usuario:
            return
        dono = self.usuario_model.obter_por_id(item.id_usuario)
        if dono:
            self.notificacao_service.notificar(dono, item.id_item, titulo, mensagem)

    def admin_validar_item(self, id_item):
        item = self.item_model.obter_item_por_id(id_item)
        if item and self.item_model.atualizar_status(id_item, 'Ativo'):
            self._notificar_dono(
                item, "Seu item foi validado",
                f'O item "{item.titulo}" que você cadastrou foi validado pela administração '
                f'e já aparece nas Últimas postagens.'
            )
        else:
            QMessageBox.warning(self.admin_view, "Aviso", "Este item não está mais pendente de validação.")
        self._depois_de_alterar_itens()

    def admin_rejeitar_item(self, id_item, motivo):
        item = self.item_model.obter_item_por_id(id_item)
        if item and self.item_model.atualizar_status(id_item, 'Rejeitado', motivo):
            self._notificar_dono(
                item, "Seu item foi rejeitado",
                f'O item "{item.titulo}" que você cadastrou foi rejeitado pela administração.\n\n'
                f'Motivo: {motivo}'
            )
        else:
            QMessageBox.warning(self.admin_view, "Aviso", "Este item não está mais pendente de validação.")
        self._depois_de_alterar_itens()

    def admin_confirmar_resgate(self, id_item, retirado_por):
        item = self.item_model.obter_item_por_id(id_item)
        if item and self.item_model.atualizar_status(id_item, 'Entregue', retirado_por=retirado_por):
            self._notificar_dono(
                item, "Resgate confirmado",
                f'O resgate do item "{item.titulo}" foi confirmado pela administração. '
                f'O item foi marcado como entregue.\n\nRetirado por: {retirado_por}'
            )
        else:
            QMessageBox.warning(self.admin_view, "Aviso", "Só é possível confirmar o resgate de itens validados.")
        self._depois_de_alterar_itens()

    def admin_excluir_item(self, id_item):
        item = self.item_model.obter_item_por_id(id_item)
        if item and self.item_model.excluir_item(id_item):
            self._notificar_dono(
                item, "Seu item foi removido",
                f'O item "{item.titulo}" que você cadastrou foi removido pela administração.'
            )
        else:
            QMessageBox.critical(self.admin_view, "Erro", "Não foi possível excluir o item.")
        self._depois_de_alterar_itens()

    def abrir_formulario_cadastro_item(self):
        """O administrador cadastra um item (já nasce validado, pois modo_admin é True)."""
        self.acao_encontrei_item()
        self._depois_de_alterar_itens()
