from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.db import get_db
from app.auth.dependencies import get_current_user, require_admin
from app.auth.models import User
from app.auth.security import create_access_token, hash_password, verify_password
from app.constants import DEFAULT_ROLE

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RoleUpdateRequest(BaseModel):
    role: str


@router.post("/register", response_model=TokenResponse)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == request.username).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Username already exists")

    # Self-registration always gets the lowest-privilege role -- only an admin can promote a user.
    user = User(username=request.username, hashed_password=hash_password(request.password), role=DEFAULT_ROLE)
    db.add(user)
    db.commit()

    return TokenResponse(access_token=create_access_token(user.username, user.role))


@router.post("/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(access_token=create_access_token(user.username, user.role))


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {"username": current_user.username, "role": current_user.role}


@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    users = db.query(User).order_by(User.username).all()
    return [{"username": user.username, "role": user.role} for user in users]


@router.put("/users/{username}/role")
def set_role(
    username: str,
    request: RoleUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    user.role = request.role
    db.commit()
    return {"username": user.username, "role": user.role}
