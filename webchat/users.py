#!/usr/bin/env python3
"""Guru's people: who may log in, and with which password.

Each person has a login name (like "siliman") and a password. Only a salted
hash of each password is saved, in ~/.config/private-ai-chat/users.json
(readable only by you, outside the git repo). Each person's chats and Memory
live in their own folder, data/users/<name>/, so nobody sees anyone else's.

Registering: when you turn it on (users.py signup on), the login page shows
"Create an account", where a person picks their own name and password and a
security question with its answer. "Forgot password?" asks that question and,
with the right answer, lets them choose a new password. The answer is saved
only as a hash, like a password. Registering is off unless you turn it on,
and at most MAX_PEOPLE people can exist.

Run on the Pi:
    python3 webchat/users.py list
    python3 webchat/users.py add NAME                         asks for a password
    python3 webchat/users.py add NAME --same-password-as OTHER   reuses OTHER's password
    python3 webchat/users.py password NAME                    change a password
    python3 webchat/users.py remove NAME                      stop NAME logging in
    python3 webchat/users.py migrate NAME                     one time: turn the old
                                                              single login into NAME's
    python3 webchat/users.py question NAME                    set NAME's security question
    python3 webchat/users.py signup on|off                    let people register themselves
                                                              on the login page, or not

Changing or removing someone's password also logs out their open browsers.
"""

import argparse
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
import threading
from pathlib import Path

import store

CONFIG_FILE = Path(
    os.environ.get(
        "CHAT_CONFIG", Path.home() / ".config" / "private-ai-chat" / "config.json"
    )
)
USERS_FILE = CONFIG_FILE.with_name("users.json")
ROUNDS = 300_000
MIN_PASSWORD = 5  # short for the testing phase; longer is safer
MAX_PEOPLE = 20  # registering stops here, so a stranger can't fill the disk
SIGNUP_KEY = "signup"  # in config.json: true while people may register
_LOCK = threading.Lock()  # two phones registering at the same moment

# Login names: lowercase letters, digits, "-" and "_", up to 32 characters.
# No dots or slashes, so a name can never point outside its own folder, and
# never contains the "." that separates the parts of a login cookie.
NAME_OK = store.NAME_OK


def clean_name(text):
    """The login name as stored (lowercase, no spaces around it), or None if
    it is not allowed. "SiliMan " and "siliman" are the same person."""
    name = str(text or "").strip().lower()
    return name if NAME_OK.match(name) else None


def hash_password(password, salt, rounds):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), rounds).hex()


def new_login(password, rounds=ROUNDS):
    """A fresh random salt and the password's hash. The salt changes on every
    password change, which is what logs that person's old cookies out."""
    salt = secrets.token_hex(16)
    return {"salt": salt, "rounds": rounds, "hash": hash_password(password, salt, rounds)}


# A made-up login checked when the name is unknown, so a wrong name takes as
# long as a wrong password and the timing doesn't tell which names exist.
_DUMMY = {"salt": "00" * 16, "rounds": ROUNDS, "hash": "00" * 32}


def check_password(people, name, password):
    """The person's name if name and password are right, else None."""
    name = clean_name(name)
    login = people.get(name) if name else None
    good = hmac.compare_digest(
        hash_password(str(password), (login or _DUMMY)["salt"], (login or _DUMMY)["rounds"]),
        (login or _DUMMY)["hash"],
    )
    return name if good and login else None


# ---------- files ----------
def _write_private(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def read_config(path=None):
    try:
        data = json.loads((path or CONFIG_FILE).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def ensure_secret(path=None):
    """config.json holds the random key that signs login cookies. Make it if missing."""
    path = path or CONFIG_FILE
    config = read_config(path)
    if not config.get("secret"):
        config["secret"] = secrets.token_hex(32)
        _write_private(path, config)
    return config


def load_people(path=None):
    """{name: {"salt", "rounds", "hash", and maybe "question"
    and "answer"}} for everyone who may log in. "answer" is a hash too."""
    try:
        data = json.loads((path or USERS_FILE).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        k: v for k, v in data.items()
        if clean_name(k) == k and isinstance(v, dict)
        and {"salt", "rounds", "hash"} <= v.keys()
    }


def save_people(people, path=None):
    _write_private(path or USERS_FILE, people)


# ---------- the commands ----------
def add(name, password=None, same_as=None, path=None):
    """Add a person. Returns a message; raises ValueError if not possible."""
    people = load_people(path)
    name = _need_name(name)
    if name in people:
        raise ValueError(f"'{name}' already exists. To change the password: users.py password {name}")
    if same_as:
        other = clean_name(same_as)
        if other not in people:
            raise ValueError(f"There is no person called '{same_as}'.")
        # A copy of the other person's hash: same password, nothing typed.
        people[name] = {k: people[other][k] for k in ("salt", "rounds", "hash")}
    else:
        people[name] = new_login(_need_password(password))
    ensure_secret()
    save_people(people, path)
    return (f"Added '{name}'. Their chats and Memory will be kept in {store.DATA_DIR / 'users' / name}\n"
            f"For \"Forgot password?\", set their security question: users.py question {name}")


def change_password(name, password, path=None):
    people = load_people(path)
    name = _need_existing(people, name)
    people[name].update(new_login(_need_password(password)))  # keeps the security question
    save_people(people, path)
    return f"Password changed for '{name}'. Their open browsers are logged out."


def remove(name, path=None):
    people = load_people(path)
    name = _need_existing(people, name)
    del people[name]
    save_people(people, path)
    return (f"'{name}' can no longer log in, and their open browsers are logged out. "
            f"Their chats were kept in {store.DATA_DIR / 'users' / name}")


def migrate(name, config_path=None, path=None):
    """One time: the old single password becomes NAME's password, and the old
    shared chats and Memory (users/default) become NAME's."""
    people = load_people(path)
    name = _need_name(name)
    config = read_config(config_path)
    if people:
        raise ValueError("People already exist, so there is nothing to migrate. See: users.py list")
    if not {"salt", "rounds", "hash"} <= config.keys():
        raise ValueError("No old password found. Add the first person with: users.py add NAME")
    old = store.DATA_DIR / "users" / "default"
    new = store.DATA_DIR / "users" / name
    if new.exists() and any(new.iterdir()):
        raise ValueError(f"{new} already has files. Nothing was changed.")
    people[name] = {k: config[k] for k in ("salt", "rounds", "hash")}
    if old.exists():
        if new.exists():
            new.rmdir()  # empty, checked above
        old.rename(new)  # same disk, so this is instant and can't half-happen
        moved = f"The old chats and Memory now belong to '{name}' ({new})."
    else:
        moved = "There were no old chats to move."
    save_people(people, path)
    return (f"'{name}' now logs in with the old password. {moved}\n"
            f"For \"Forgot password?\", set your security question: users.py question {name}")


# ---------- security question, registering, forgot password ----------
# For "Forgot password?" each person picks a question and an answer when they
# register. Only a hash of the answer is saved, like a password. Answers are
# easier to guess than passwords, so wrong answers are slowed down like wrong
# passwords, and the owner can always reset a password on the Pi instead.
MAX_QUESTION = 120
MIN_ANSWER = 3


def clean_answer(text):
    """Answers are compared without capitals or extra spaces, so "Fluffy "
    and "fluffy" both work."""
    return " ".join(str(text or "").lower().split())


def _need_question(question, answer):
    """(question, hashed answer), or ValueError with a message for the page."""
    question = " ".join(str(question or "").split())
    if not 5 <= len(question) <= MAX_QUESTION:
        raise ValueError(f"Please write a question of 5 to {MAX_QUESTION} characters.")
    answer = clean_answer(answer)
    if len(answer) < MIN_ANSWER:
        raise ValueError(f"Please give an answer of at least {MIN_ANSWER} characters.")
    if answer in clean_answer(question):
        raise ValueError("The answer must not be part of the question.")
    return question, new_login(answer)


def has_question(login):
    return (isinstance(login, dict) and isinstance(login.get("question"), str)
            and isinstance(login.get("answer"), dict))


def get_question(people, name):
    """The person's security question, or None (unknown name or no question)."""
    login = people.get(clean_name(name) or "")
    return login["question"] if has_question(login) else None


def set_question(name, question, answer, path=None):
    """The owner sets someone's question on the Pi (users.py question NAME)."""
    people = load_people(path)
    name = _need_existing(people, name)
    people[name]["question"], people[name]["answer"] = _need_question(question, answer)
    save_people(people, path)
    return f"Security question saved for '{name}'."


def signup_open(config_path=None):
    return read_config(config_path).get(SIGNUP_KEY) is True


def set_signup(on, config_path=None):
    path = config_path or CONFIG_FILE
    config = ensure_secret(path)
    config[SIGNUP_KEY] = bool(on)
    _write_private(path, config)
    if on:
        return (f"Registering is ON. The login page now shows \"Create an account\" "
                f"(up to {MAX_PEOPLE} people). Turn it off with: users.py signup off")
    return "Registering is OFF. Only people added with users.py add can log in."


def register(name, password, question, answer, config_path=None, path=None):
    """A person signs themselves up on the login page. Returns their name;
    raises ValueError with a message for the page if not possible."""
    if not signup_open(config_path):
        raise ValueError("Registering is turned off. Ask the owner of this Guru to add you.")
    name = _need_name(name)
    password = _need_password(str(password or ""))
    q, a = _need_question(question, answer)
    with _LOCK:
        people = load_people(path)
        if name in people:
            raise ValueError("That name is taken. Please pick another one.")
        if len(people) >= MAX_PEOPLE:
            raise ValueError("Guru is full. Ask the owner of this Guru.")
        people[name] = {**new_login(password), "question": q, "answer": a}
        save_people(people, path)
    return name


def reset_password(name, answer, password, path=None):
    """Forgot password: with the right answer, set a new password. Returns the
    name, or None if the name or answer is wrong. Raises ValueError for a
    password that is too short."""
    password = _need_password(str(password or ""))
    with _LOCK:
        people = load_people(path)
        name = clean_name(name)
        login = people.get(name) if name else None
        answer_hash = login["answer"] if has_question(login) else None
        # With no question, a made-up check still runs, so it takes as long.
        if not check_password({"x": answer_hash} if answer_hash else {}, "x", clean_answer(answer)):
            return None
        login.update(new_login(password))  # new salt: old cookies stop working
        save_people(people, path)
    return name


def _need_name(name):
    clean = clean_name(name)
    if not clean:
        raise ValueError("A name must be 1 to 32 characters: letters, digits, - or _.")
    return clean


def _need_existing(people, name):
    clean = clean_name(name)
    if clean not in people:
        raise ValueError(f"There is no person called '{name}'.")
    return clean


def _need_password(password):
    if password is None:
        password = getpass.getpass("New password (typing is hidden): ")
        if password != getpass.getpass("Type it again: "):
            raise ValueError("The two passwords did not match. Nothing was changed.")
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Please use at least {MIN_PASSWORD} characters. Nothing was changed.")
    return password


def main(argv=None):
    parser = argparse.ArgumentParser(description="Manage who can log in to Guru.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show everyone who can log in")
    p = sub.add_parser("add", help="add a person")
    p.add_argument("name")
    p.add_argument("--same-password-as", metavar="OTHER", help="reuse OTHER's password")
    sub.add_parser("password", help="change a person's password").add_argument("name")
    sub.add_parser("remove", help="stop a person logging in (keeps their chats)").add_argument("name")
    sub.add_parser("migrate", help="one time: old single login becomes NAME's").add_argument("name")
    sub.add_parser("question", help="set a person's security question").add_argument("name")
    sub.add_parser("signup", help="let people register on the login page").add_argument(
        "state", nargs="?", choices=("on", "off"))
    args = parser.parse_args(argv)
    try:
        if args.cmd == "list":
            people = load_people()
            for name in sorted(people):
                note = "" if has_question(people[name]) else "  (no security question: users.py question NAME)"
                print(name + note)
            if not people:
                print("Nobody yet. Add someone: users.py add NAME")
            print("Registering is ON." if signup_open() else "Registering is OFF.")
            return 0
        if args.cmd == "add":
            print(add(args.name, same_as=args.same_password_as))
        elif args.cmd == "password":
            print(change_password(args.name, None))
        elif args.cmd == "remove":
            print(remove(args.name))
        elif args.cmd == "migrate":
            print(migrate(args.name))
        elif args.cmd == "question":
            question = input("Security question (for example: Name of my first school?): ")
            answer = getpass.getpass("Answer (typing is hidden): ")
            print(set_question(args.name, question, answer))
        elif args.cmd == "signup":
            if args.state:
                print(set_signup(args.state == "on"))
            else:
                print("Registering is ON." if signup_open() else "Registering is OFF.")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
