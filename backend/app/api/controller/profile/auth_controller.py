"""Routes of authentication (SS1): /auth/register, /auth/login, /auth/logout, /auth/me."""

from fastapi import APIRouter, status

from app.api.controller.profile.dependencies import AuthServiceDep, BearerToken, CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.profile.schema import LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.core.openapi import error_responses
from app.service.profile import messages as msg

router = APIRouter(prefix=msg.AUTH_PREFIX, tags=[msg.AUTH_TAG])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponse[UserRead],
    responses=error_responses({409: "Esiste già un account con questa email"}),
)
async def register(body: RegisterRequest, auth: AuthServiceDep):
    """Crea un account (RF_AUT_1): password di almeno 8 caratteri con una lettera e una cifra,
    accettazione di privacy e avviso di non consulenza, dichiarazione di maggiore età (RNF_LE_1).
    """
    user = await auth.register(body)
    return APIResponse.ok(UserRead.model_validate(user), message=msg.REGISTERED)


@router.post(
    "/login",
    response_model=APIResponse[TokenResponse],
    responses=error_responses(
        {
            401: "Email o password non corretti",
            423: "Account bloccato per 15 minuti dopo 5 tentativi falliti consecutivi",
        }
    ),
)
async def login(body: LoginRequest, auth: AuthServiceDep):
    """Accesso con email e password (RF_AUT_2): restituisce un token JWT valido 60 minuti.
    Dopo 5 tentativi falliti consecutivi l'account è bloccato per 15 minuti.
    """
    return APIResponse.ok(await auth.login(body.email, body.password), message=msg.LOGGED_IN)


@router.post("/logout", response_model=APIResponse[None])
async def logout(token: BearerToken, auth: AuthServiceDep):
    """Uscita (RF_AUT_3): i token emessi finora vengono revocati e serve un nuovo accesso."""
    await auth.logout(token)
    return APIResponse.ok(message=msg.LOGGED_OUT)


@router.get("/me", response_model=APIResponse[UserRead])
async def me(user: CurrentUser):
    """Dati dell'utente autenticato (utile al frontend per verificare la sessione)."""
    return APIResponse.ok(UserRead.model_validate(user))
