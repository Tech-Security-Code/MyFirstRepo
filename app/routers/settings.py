from zoneinfo import ZoneInfoNotFoundError
from typing import Literal
from pydantic import BaseModel, Field
from app.security.accounts import *
from app.services.sales import Money

router = APIRouter(prefix="/api")


class Company(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    currency: str = Field(pattern="^[A-Z]{3}$")
    timezone: str
    tax: Money


@router.post("/company")
def company(data: Company, c: Context = Depends(current, scope="function")):
    c.allow("admin")
    try:
        ZoneInfo(data.timezone)
    except (ValueError, ZoneInfoNotFoundError):
        raise HTTPException(422,"Invalid timezone")
    require(data.tax <= 100, "Tax exceeds 100%", 422)
    c.query(Setting).filter_by(key="company").one().value = data.model_dump(mode="json")
    c.audit("Company settings changed")
    return {"ok": True}


@router.post("/role/{uid}/{rid}")
def change_role(uid: int, rid: int, c: Context = Depends(current, scope="function")):
    c.allow("roles")
    target = c.get(User,uid)
    role = c.get(Role,rid)
    assignment = c.query(UserRole).filter_by(user=target.id).one()
    old = c.get(Role,assignment.role)
    require(uid != c.user.id and "Super Admin" not in (old.title,role.title))
    require(c.role.title == "Super Admin" or "Admin" not in (old.title,role.title))
    assignment.role = rid
    c.query(UserSession).filter_by(user=uid).delete()
    for chat in c.query(Conversation).filter_by(user=uid):
        c.query(Message).filter_by(chat=chat.id).delete()
    c.audit(f"User {uid} role changed to {role.title}")
    return {"ok": True}


@router.post("/read/{key}")
def mark(key: int, c: Context = Depends(current, scope="function")):
    query = c.query(Notification).filter_by(user=c.user.id)
    if key:
        query = query.filter_by(id=key)
    query.update({"seen":True})
    return {"ok": True}


class Security(BaseModel):
    password: str = Field(max_length=254)
    otp: str = ""
    secret: str = ""
    new_password: str = Field("",max_length=254)


@router.post("/security/{action}")
def security(action: Literal["prepare","enable","disable","deactivate","password"],
             data: Security, c: Context = Depends(current, scope="function")):
    u = c.user
    require(matches(u,data.password,data.otp), "Check current credentials")
    if action=="prepare":
        require(not u.otp)
        return {"secret":pyotp.random_base32()}
    if action=="enable":
        import re
        require(not u.otp and re.fullmatch("[A-Z2-7]{32}",data.secret)
                and pyotp.TOTP(data.secret).verify(data.otp), "Invalid authenticator code",422)
        u.otp = data.secret
    elif action=="disable":
        u.otp = ""
    elif action=="password":
        require(len(data.new_password)>=12,"Minimum 12 characters",422)
        u.password = hasher.hash(data.new_password)
    else:
        require(c.role.title!="Super Admin")
        u.active = False
    c.query(UserSession).filter_by(user=u.id).delete()
    c.audit("Security change: "+action)
    return {"ok":True}


class Profile(BaseModel):
    name: str = Field(min_length=1,max_length=100)
    language: Literal["en","mr","hi"]
    theme: Literal["light","dark"]
    alerts: bool = True


@router.post("/profile")
def profile(data: Profile, c: Context = Depends(current, scope="function")):
    c.user.name = data.name
    c.user.preferences = data.model_dump()
    c.audit("Updated profile")
    return {"ok":True}
