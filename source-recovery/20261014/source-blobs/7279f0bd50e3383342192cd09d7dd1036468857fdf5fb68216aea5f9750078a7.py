"""Frozen receipt accounting, not a provider invoice or other account activity cap.

Numeric usage is retained by the authenticated native-HTTP clients; local request
IDs and hashes bind it to saved attempts. No provider signature/responseId was
retained. Unknown attempts keep their entire original reservation.
"""
import hashlib
import json
import math
from pathlib import Path

MAX_PRICES = {'gemini-3.8-flash': 3.75, 'gemini-3.1-pro-preview': 12.0}
LEDGERS = ('967cd2e29d5063e7233cc500a8e107d51307ef4d9fb3a483f23f68b4c8751994',
           '45eecd1bbb946b261a55cbad8f4916cbeb9bf209ba528f2a988825cc8f5acc24')
RECEIPTS = {
    'pair-01': ('gemini-3.8-flash', 'ae0f989783fe9fe04d3cfd5ee17df32c89e42bccf2a49bc0205b67fe894e4bf7'),
    'pair-02': ('gemini-3.8-flash', 'e30de9be3b747b016f03f8a8cc0e80f3a879963bad534a8841b7faa9eaaa67a7'),
    'pair-03': ('gemini-3.8-flash', '85e3d66fd392a2831d1e5dae6d4731d88de8894b78761c11fc14201cb1005845'),
    'pair-04': ('gemini-3.8-flash', '08f6d8bb30786e713b67b4ca5e53948bd59bed1fca94bf29dcbaa3223b4984b8'),
    'diagnostic-original-reference': ('gemini-3.8-flash', '3cbac51c89c619e4a6afe2caca9ddcb3340646d2c916af6bcae612021c7f16f5'),
    'gemini-3.8-flash-df2d9de00cde51a5': ('gemini-3.8-flash', '084753c6e110f1735333a8cb55eea0bab64948df4b61f94076c162fc095390a0'),
    'gemini-3.8-flash-a4ead8085edc79fd': ('gemini-3.8-flash', '5368cac695a4a3e8f6450ac18e57c64011a6f936d39372172f59f47a08ff4b80'),
    'gemini-3.8-flash-4a428c3894f0a3e2': ('gemini-3.8-flash', '6e257ffb9c7009d7d5e0fd5723cef99c81be90e3fc47d69197c23c7d0ee27181'),
    'gemini-3.1-pro-preview-df2d9de00cde51a5': ('gemini-3.1-pro-preview', 'fa958fe080dcfe99c0f3344acbd4c816673fb6b751392efb03196e2c30547f7c'),
    'gemini-3.1-pro-preview-a4ead8085edc79fd': ('gemini-3.1-pro-preview', '5814571fa7df60c4db96fd78ba99f09a4b0978b77254bc1d2f5a339ce032e5e7'),
    'gemini-3.1-pro-preview-4a428c3894f0a3e2': ('gemini-3.1-pro-preview', '844c25ba31e26aad5e1f20cbc071878d594baa06a7af5dc38eb47b098961e61b'),
}


def usage_total(usage):
    if not isinstance(usage, dict): return None
    fields = ('promptTokenCount', 'candidatesTokenCount', 'totalTokenCount')
    if any(type(usage.get(k)) is not int or usage[k] < 0 for k in fields): return None
    thoughts = usage.get('thoughtsTokenCount', 0)
    if type(thoughts) is not int or thoughts < 0: return None
    if usage['totalTokenCount'] != usage['promptTokenCount'] + usage['candidatesTokenCount'] + thoughts: return None
    return usage['totalTokenCount']


def account_ledger(ledger, reports, allowed):
    rows, consumed = [], set()
    # Only the last duplicate can be matched to the one completed receipt.
    for reservation in reversed(ledger['reservations']):
        amount = reservation['reserved_usd']
        if type(amount) not in (int, float) or not math.isfinite(amount) or amount < 0:
            raise ValueError('Invalid retained reservation.')
        request_id = reservation['id']
        model = reservation.get('model', ledger.get('model'))
        receipt = reports.get(request_id, {})
        total = usage_total(receipt.get('usage'))
        eligible = (request_id not in consumed and request_id in ledger.get('completed', [])
                    and model in MAX_PRICES and allowed.get(request_id) == model
                    and receipt.get('id') == request_id
                    and receipt.get('model', None if 'model' in reservation else model) == model
                    and total is not None)
        consumed.add(request_id)
        accounted = amount
        if eligible:
            accounted = (total + 1024) * MAX_PRICES[model] / 1_000_000
            if accounted > amount: raise ValueError('Provider usage bound exceeds retained reservation.')
        rows.append({'id': request_id, 'model': model, 'method': 'provider_usage_bound' if eligible else 'retained_unknown',
                     'reserved_usd': amount, 'accounted_upper_usd': accounted})
    return list(reversed(rows))


def reconciled_budget(priorledgerpath, singleledgerpath):
    rows, sources = [], {}
    for path, expected in zip((priorledgerpath, singleledgerpath), LEDGERS):
        path = Path(path)
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected: raise ValueError('Historical ledger fingerprint changed.')
        sources[str(path)] = digest
        ledger = json.loads(raw)
        reports, allowed = {}, {}
        for item in ledger['reservations']:
            request_id = item['id']
            if request_id not in RECEIPTS: continue
            model, expected_receipt = RECEIPTS[request_id]
            receipt_path = path.parent / (request_id + '.json')
            if not receipt_path.is_file(): continue
            receipt_raw = receipt_path.read_bytes()
            receipt_digest = hashlib.sha256(receipt_raw).hexdigest()
            sources[str(receipt_path)] = receipt_digest
            if receipt_digest != expected_receipt: continue
            reports[request_id] = json.loads(receipt_raw)
            allowed[request_id] = model
        rows.extend(account_ledger(ledger, reports, allowed))
    bound = math.fsum(r['accounted_upper_usd'] for r in rows)
    if bound > 1: raise ValueError('Aggregate USD1 authorization exceeded.')
    return {'bound_usd': bound, 'reservations': rows, 'sourceshashes': sources,
            'cost_is_invoice': False, 'scope': 'saved pilot attempts only; provider-token-based conservative bound estimate'}
