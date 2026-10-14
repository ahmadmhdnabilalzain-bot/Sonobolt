"""Derive a distinct one-use operator without executing project code."""
from pathlib import Path
import ast
import hashlib
root = Path(r'C:\Users\Opera\Projects\DJAI')
original = (root / '.runtime/dispatch_jamalt_current_word_loader14.py').read_bytes()
assert (len(original), hashlib.sha256(original).hexdigest()) == (3952, '250f6b6e2154fecb1f25135df613cd5c3707b29868e757b02d4ffa4090a8599f')
body = original
changes = [
    (b'jamalt-current-word-loader-controls-candidate', b'jamalt-current-word-loader-relative-controls-successor'),
    (b'53685', b'56270'),
    (b'804955cd927fa2457f6a935d30866e5c6e8ac7300b956464d64d0389833bc3fa', b'3baafb965b906e7ee371a321e9f8ff480a4c84e71de49a18f5f1cf13b870881f'),
    (b"FREEZE_SHA, '308'", b"FREEZE_SHA, '320'"),
    (b'4857', b'6048'),
    (b'aa28b8b94b491043cf3727b390e9b158fccdeb9099538fddb94b88ca4050de42', b'59a80e900478833dbae56a09e6cb437d8a281bf76339bf774f61a84ba8dadd4d'),
    (b'held_source_only_default_loader_controls_pending_actual', b'held_source_only_relative_reference_control_successor_pending_actual'),
    (b'jamalt-current-word-loader14-3f81a4d8e4e14296a8024930d8cabc5e', b'jamalt-current-word-loader-relative14-b8181df8d77546f2b053a535ab2a9c79'),
]
for before, after in changes:
    assert before in body
    body = body.replace(before, after)
reverse = body
for before, after in reversed(changes):
    reverse = reverse.replace(after, before)
assert reverse == original
ast.parse(body)
destination = root / '.runtime/dispatch_jamalt_loader_relative14.py'
with destination.open('xb') as stream:
    stream.write(body)
print({'path': str(destination), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'reverse_exact': True})
