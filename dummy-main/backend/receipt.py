# backend/receipt.py

_receipts = []

def get_receipts():
    return _receipts

def add_receipt(receipt):
    _receipts.append(receipt)
    return receipt
