from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..docs import errors
from ..deps import (APIError, create_session, current_user, hash_password, revoke_tokens,
                    rotate_session,
                    throttle_auth, throttle_refresh, verify_password)
from ..models import User
from ..schemas import LoginIn, RefreshIn, RegisterIn, UserOut

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def token_response(db: Session, user: User, message: str):
    data = {"user": UserOut.model_validate(user), **create_session(db, user)}
    db.commit()
    return {"success": True, "message": message, "data": data}


@router.post("/register", status_code=201, dependencies=[Depends(throttle_auth)],
    summary="Registrasi user baru", responses=errors(400, 429))
def register(body: RegisterIn, db: Session = Depends(get_db)):
    user = User(name=body.name, email=body.email, password=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise APIError(400, "The email has already been taken.")
    return token_response(db, user, "User registered successfully")


@router.post("/login", dependencies=[Depends(throttle_auth)],
    summary="Login dan dapatkan token", responses=errors(400, 401, 429))
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not verify_password(body.password, user.password):
        raise APIError(401, "Invalid credentials")
    revoke_tokens(db, user)
    return token_response(db, user, "Login successful")


@router.post("/refresh", dependencies=[Depends(throttle_refresh)],
    summary="Tukar refresh token dengan pasangan token baru", responses=errors(400, 401, 429))
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    return {"success": True, "message": "Token refreshed",
            "data": rotate_session(db, body.refresh_token)}


@router.post("/logout",
    summary="Logout dan hapus semua token", responses=errors(401))
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    revoke_tokens(db, user)
    db.commit()
    return {"success": True, "message": "Logged out successfully"}
