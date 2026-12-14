from backend.domains.configuracoes.schemas import SenhaUpdate
from backend.domains.usuarios.manager import UserManager
from backend.domains.usuarios.models import User
from backend.domains.usuarios.schemas import UserUpdate
from backend.error import BadRequestError, UnprocessableEntityError


class SenhaManager:
    """Troca a senha da conta autenticada exigindo a senha atual."""

    async def alterar(self, user_manager: UserManager, user: User, payload: SenhaUpdate) -> None:
        atual_confere, _ = user_manager.password_helper.verify_and_update(
            payload.senha_atual, user.hashed_password
        )
        if not atual_confere:
            raise BadRequestError("Senha atual incorreta")
        if payload.senha_nova == payload.senha_atual:
            raise UnprocessableEntityError("A nova senha deve ser diferente da senha atual")
        await user_manager.update(UserUpdate(password=payload.senha_nova), user)


senha_manager = SenhaManager()
