"""RED-only fixed argv dispatcher for the directly supervised isolated script."""
import importlib.util
from pathlib import Path
import re
import sys

_SPEC = importlib.util.spec_from_file_location('_djai_isolated_main_entry',
    Path(__file__).with_name('isolated_entry.py'))
_ENTRY = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_ENTRY)


def main(argv=None):
    """Accept exactly --request-sha256 HASH REQUEST_PATH; call bound entry once.

Default argv comes from sys.argv[1:]. No module/executable/model flags, fallback,
secondary process, budget reset or numerical imports. Invalid/duplicate/missing
controls fail before entry. The existing worker script delegates here only after
this route has actual RED; all dispatcher sources must be prefix inventoried.
"""
    arguments = sys.argv[1:] if argv is None else argv
    if (not isinstance(arguments,(list,tuple)) or len(arguments) != 3
            or any(not isinstance(value,str) for value in arguments)
            or arguments[0] != '--request-sha256'
            or re.fullmatch('[0-9a-f]{64}',arguments[1]) is None
            or not arguments[2]):
        raise ValueError('Expected exactly --request-sha256 HASH REQUEST_PATH with an original SHA-256.')
    return _ENTRY.run_bound_request(Path(arguments[2]),arguments[1])
