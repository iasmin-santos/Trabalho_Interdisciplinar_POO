"""Avisa o usuário sobre mudanças nos itens dele: dentro do sistema e por e-mail."""


class NotificacaoService:
    def __init__(self, notificacao_model, email_service):
        self.model = notificacao_model
        self.email_service = email_service

    def notificar(self, destinatario, id_item, titulo, mensagem):
        """destinatario: dict do usuário (precisa de 'id_usuarios', 'nome' e 'email')."""
        # 1) Aviso dentro do sistema (sempre grava)
        self.model.criar(destinatario['id_usuarios'], id_item, titulo, mensagem)

        # 2) Aviso por e-mail, em segundo plano (se falhar, o aviso do sistema continua valendo)
        corpo = (
            f"Olá, {destinatario.get('nome', '')}!\n\n"
            f"{mensagem}\n\n"
            "Você também pode ver este aviso no sistema, no menu lateral, em Notificações.\n\n"
            "Achados e Perdidos IFMG - Campus Ibirité"
        )
        if destinatario.get('email'):
            self.email_service.enviar_email_em_segundo_plano(
                destinatario['email'],
                f"[Achados e Perdidos IFMG] {titulo}",
                corpo
            )
