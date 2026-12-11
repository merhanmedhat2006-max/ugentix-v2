"""Safe-by-default interaction rules: agents never buy, pay, delete, log out or type credentials unless allowed."""
import re

RISKY = re.compile(r"\b(buy|purchase|pay|payment|order|place order|checkout|check out|delete|remove|cancel|unsubscribe|log ?out|sign ?out|"
                   r"donate|confirm|transfer|withdraw|deactivate|close account)\b", re.I)
RISKY_HREF = re.compile(r"(log-?out|sign-?out|delete|remove|unsubscribe|cancel)", re.I)
SENSITIVE_TYPES = {"password", "file"}
SENSITIVE_NAMES = re.compile(r"(passw|card|cc-|cvv|cvc|iban|ssn|social|pin\b|otp|token|secret)", re.I)


def is_risky(el: dict) -> bool:
    text = f"{el.get('text', '')} {el.get('name', '')}"
    return bool(RISKY.search(text) or RISKY_HREF.search(el.get("href", "") or ""))


def is_sensitive_input(inp: dict) -> bool:
    return inp.get("type") in SENSITIVE_TYPES or bool(SENSITIVE_NAMES.search(f"{inp.get('name', '')} {inp.get('label', '')}"))
