from getpass import getpass
from pydantic import EmailStr, TypeAdapter
from app.database import Session
from app.security.accounts import bootstrap


def main():
    company = input("Company name: ").strip()
    email = str(TypeAdapter(EmailStr).validate_python(input("Owner email: ").strip()))
    password = getpass("Password (12+ characters): ")
    if not company or len(password) < 12 or password != getpass("Confirm password: "):
        raise SystemExit("Invalid company or password")
    with Session.begin() as db:
        invite = bootstrap(db, company, email, password)
    print("Employee invitation code (keep private):", invite)


if __name__ == "__main__":
    main()
