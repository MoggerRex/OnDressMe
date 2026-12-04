"""La cuenta con sesión iniciada: teléfono, contraseña, correo, sesiones y cierre de cuenta."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.auth import COOKIE, DbSession, SessionCookie, current_account, out
from app.database.models import Account
from app.schemas.account import AccountUpdate, EmailChange, PasswordChange, PasswordConfirm
from app.schemas.auth import AccountOut
from app.services import account as service
from app.services import account_deletion
from app.services.auth import check_password

router = APIRouter(prefix="/api/account", tags=["account"])
CurrentAccount = Annotated[Account, Depends(current_account)]


@router.patch("")
def update_account(data: AccountUpdate, account: CurrentAccount, db: DbSession) -> AccountOut:
    service.update_account(db, account, data.model_dump(exclude_unset=True))
    db.commit()
    return out(account)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, account: CurrentAccount, db: DbSession, token: SessionCookie = None) -> None:
    """Pide la contraseña actual. Cierra las demás sesiones; la actual sigue abierta."""
    service.change_password(db, account, data.current_password, data.new_password, token)
    db.commit()


@router.post("/sessions/revoke-others")
def revoke_other_sessions(account: CurrentAccount, db: DbSession, token: SessionCookie = None) -> dict[str, int]:
    """"Cerrar sesión en los demás dispositivos"."""
    closed = service.revoke_sessions(db, account, keep_token=token)
    db.commit()
    return {"sessions_closed": closed}


@router.post("/verify-email", status_code=status.HTTP_202_ACCEPTED)
def send_verification(account: CurrentAccount, db: DbSession) -> None:
    """Envía el enlace de verificación al correo actual."""
    service.send_verification(db, account)
    db.commit()


@router.post("/email", status_code=status.HTTP_202_ACCEPTED)
def request_email_change(data: EmailChange, account: CurrentAccount, db: DbSession) -> None:
    """El correo no cambia hasta que se abra el enlace enviado al nuevo correo."""
    service.request_email_change(db, account, data.new_email, data.password)
    db.commit()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(data: PasswordConfirm, response: Response, account: CurrentAccount, db: DbSession) -> None:
    """Cierra la cuenta y borra sus datos y archivos. No se puede deshacer."""
    check_password(account, data.password)
    account_deletion.delete_account(db, account)
    db.commit()
    response.delete_cookie(COOKIE, path="/api")
