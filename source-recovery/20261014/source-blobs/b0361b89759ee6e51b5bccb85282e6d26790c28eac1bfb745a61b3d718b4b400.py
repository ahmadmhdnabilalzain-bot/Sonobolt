from pathlib import Path
import hashlib
path=Path('.runtime/install-reviewed-current-ci-local-once.py')
text=path.read_text(encoding='utf-8')
new="""    args=argparse.ArgumentParser();args.add_argument('--serialized-no-jobs',required=True,action='store_true')
    args.add_argument('--operator-bytes',required=True,type=int);args.add_argument('--operator-sha256',required=True);options=args.parse_args()
"""
old="    args=argparse.ArgumentParser();args.add_argument('--serialized-no-jobs',required=True,action='store_true');args.parse_args()\n"
assert text.count(new)==1;text=text.replace(new,old)
start=text.index("    own=Path(__file__).absolute();")
end=text.index("    review=ROOT/",start)
text=text[:start]+text[end:]
new="""        for prefix,names in membership.items():
            assert sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/prefix).rglob('*.py'))==names
"""
assert text.count(new)==1;text=text.replace(new,'')
raw=text.encode();assert (len(raw),hashlib.sha256(raw).hexdigest())==(8510,'3879728890b2d2fba42e742a6e0aa29a23bdcb9ee18e8acb8f3628d71788b787')
out=Path('.runtime/local-ci-installer-frozen-before-proof-repairs.py.txt')
assert not out.exists();out.write_bytes(raw)
print(len(raw),hashlib.sha256(raw).hexdigest())
