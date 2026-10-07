# wheel 0.45.1 build-tool notice

The exact official PyPI wheel is `wheel-0.45.1-py3-none-any.whl`, **72,494 bytes**,
SHA-256 `708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248`.
[ACQUISITION.json](ACQUISITION.json) binds the publisher URL, full archive identity
and the exact original member snapshots. Full SHA was verified before bounded ZIP
inspection; all 37 members and their internal RECORD hashes passed. All 28 Python
files passed AST/compile-only checks without execution.

The wheel package is MIT licensed, Copyright (c) 2012 Daniel Holth and
contributors. Its exact [MIT license](LICENSE.MIT), [metadata](METADATA.publisher)
and [entry points](entry_points.publisher.txt) are retained. The bundled
`packaging==24.0` component has its own original [license declaration](packaging-LICENSE.publisher),
[Apache license](packaging-LICENSE.APACHE) and [BSD license](packaging-LICENSE.BSD).
All publisher bytes remain unchanged. These notices belong to this build tool;
they do not replace the ANTLR or other runtime dependency notices.

`wheel.bdist_wheel` falls back to `wheel._bdist_wheel` when the old setuptools
installation lacks its integrated command. The fallback uses setuptools.Command
and the bundled packaging module. This is static evidence for the proposed
setuptools 65.5.1 route; it is not an executed build or compatibility result.

The proposed fresh build venv may reuse the primary environment's pip/setuptools
through explicit primary-site PYTHONPATH while installing wheel only into the new venv.
That isolates writes; it does not make the environment hermetic. The parent must
bind the actual interpreter, reused build-tool files and origins before and after
the guarded build. This intake performed no install, build, import or model use.
