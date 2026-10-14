"""Preserve inactive draft and close archive/receipt full-FD recapture seams."""
from pathlib import Path
import hashlib
import ast
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
path=root/'.runtime/archive_four_terminal_scratch_once.py'
before=path.read_bytes()
assert len(before)==11918 and hashlib.sha256(before).hexdigest()=='938e4c319c4a55ad12e1bfef455497338d3f4b88e4f74e2621b83748bbe8404f'
with (root/'.runtime/archive_four_terminal_scratch_unexecuted_first.py.txt').open('xb') as stream:stream.write(before)
text=before.decode()
old="""        owner=fields(os.fstat(stream.fileno()));stream.write(body);stream.flush();os.fsync(stream.fileno())
    check(fields(path.lstat())[:4]==owner[:4] and parents(path)==parent and path.read_bytes()==body,'Owned receipt changed')"""
new="""        owner=fields(os.fstat(stream.fileno()));stream.write(body);stream.flush();os.fsync(stream.fileno())
        written=fields(os.fstat(stream.fileno()))
        check(written[:4]==owner[:4] and written[4]==len(body),'Owned receipt writer changed')
    check(fields(path.lstat())==written and parents(path)==parent,'Owned receipt pathname differs from original FD')
    with path.open('rb') as stream:
        check(fields(os.fstat(stream.fileno()))==written,'Owned receipt read FD differs')
        check(stream.read(len(body)+1)==body,'Owned receipt readback differs')
        check(fields(os.fstat(stream.fileno()))==written,'Owned receipt read FD changed')
    check(fields(path.lstat())==written and parents(path)==parent,'Owned receipt changed after readback')"""
assert text.count(old)==1;text=text.replace(old,new)
old="""            raw.flush();os.fsync(raw.fileno())
        archive_stamp=fields(ARCHIVE.lstat())
        check(archive_stamp[:4]==archive_owner and parents(ARCHIVE)==archive_parent,'Original archive owner changed')"""
new="""            raw.flush();os.fsync(raw.fileno())
            archive_stamp=fields(os.fstat(raw.fileno()))
            check(archive_stamp[:4]==archive_owner,'Original archive writer changed')
        check(fields(ARCHIVE.lstat())==archive_stamp and parents(ARCHIVE)==archive_parent,'Original archive pathname differs from original final FD')"""
assert text.count(old)==1;text=text.replace(old,new)
after=text.encode();ast.parse(after)
assert path.read_bytes()==before;path.write_bytes(after)
print(json.dumps({'bytes':len(after),'sha256':hashlib.sha256(after).hexdigest()}))
