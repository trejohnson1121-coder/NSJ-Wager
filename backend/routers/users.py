from fastapi import APIRouter, HTTPException

import database as db
from models import User, UserCreate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[User])
def list_users():
    return list(db.users.values())


@router.get("/{user_id}", response_model=User)
def get_user(user_id: int):
    user = db.users.get(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@router.post("", response_model=User, status_code=201)
def create_user(data: UserCreate):
    if any(u.username == data.username for u in db.users.values()):
        raise HTTPException(400, "Username already taken")
    user = User(id=db.next_id(db.users), **data.model_dump())
    db.users[user.id] = user
    return user
