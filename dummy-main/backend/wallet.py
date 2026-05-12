# backend/wallet.py

_balance = 1500.0

def get_balance():
    return _balance

def add_money(amount):
    global _balance
    _balance += float(amount)
    return _balance

def pay(amount):
    global _balance
    if _balance >= float(amount):
        _balance -= float(amount)
        return True, _balance
    return False, _balance
