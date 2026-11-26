import re


def validate_passenger(name, age, mobile, email):
    errs = []
    if not name.strip(): errs.append("Passenger name is required.")
    if not 1 <= age <= 120: errs.append("Enter a valid age.")
    if not re.fullmatch(r"[6-9]\d{9}", mobile.strip()): errs.append("Mobile must be a 10-digit Indian number.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()): errs.append("Enter a valid email.")
    return errs
