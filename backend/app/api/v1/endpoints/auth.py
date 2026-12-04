"""Authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.rate_limit import rate_limit_by_ip
from app.core.security import create_access_token
from app.db.session import get_db
from app.schemas.user import Token, UserCreate, UserLogin
from app.services.auth_service import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    authenticate_user,
    create_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_by_ip("signup", limit=10, window_seconds=3600))],
)
def signup(user_in: UserCreate, db: Session = Depends(get_db)) -> Token:
    try:
        user = create_user(db, user_in)
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    access_token = create_access_token(subject=str(user.id), extra_claims={"role": user.role.value})
    return Token(access_token=access_token)


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(rate_limit_by_ip("login", limit=10, window_seconds=60))],
)
def login(credentials: UserLogin, db: Session = Depends(get_db)) -> Token:
    try:
        user = authenticate_user(db, credentials.email, credentials.password)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    access_token = create_access_token(subject=str(user.id), extra_claims={"role": user.role.value})
    return Token(access_token=access_token)
