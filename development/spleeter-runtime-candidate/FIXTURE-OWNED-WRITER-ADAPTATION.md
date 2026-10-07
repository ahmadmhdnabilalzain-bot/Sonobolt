# Explicit owned-writer fixture adaptation

The actual136-case gate had119pass/17fail, zero errors/skips,4.705s,
guard59598b06932948a5ada2789f4e9c41ac. All17 failures were FileExistsError from
the old fake writer calling the fixture WAV helper's exclusive-create mode after
the worker had already exclusively reserved the output. This was a real
boundary mismatch; the earlier compatibility assumption was incorrect.

The parent authorized a narrow fixture change. The original entire file is
retained byte-for-byte at frozen-original-test_isolated_worker.py, whose name
does not match normal pytest test-file collection. Original SHA:
79d1b20c943361194bf8ba801f9449239b17db54d8aceae5d63e1ea313f392f5.

Only fixture boundaries changed:

- wav() adds mode='xb' by default, preserving exclusive original-source creation.
- Backend.write_float() explicitly uses r+b on the caller-owned reserved file.
- The normalization-damage branch also writes r+b in place, preserving inode;
  it now isolates actual gain rejection rather than replacement rejection.
- The WAV helper truncates after writing the complete intended body.

There is no custom Path wrapper, suppression of FileExistsError, unlink/recreate
publication or change to preexisting-output protection. Actual reserved-file
ownership and sample-gain comparisons remain exercised.

## Static preservation receipt

Standard-library AST comparison executed without importing either test module:
all9 original test definitions, including their decorators, complete function
bodies and assertions, are exactly equal. Their parametrization represents26
cases. Adapted file SHA:
c9e21a592c4b8148f4b4ebbbff7d461613fb52e5c28ca05c7c62fa7ed4632edc.
The separate6-case authority file remains unchanged:
335936736a1b1af9ef9346312466ac8c93e779d22615d2f6ae52cf20edf9215e.

No local tests, project/model imports, numerical execution or inference ran.
Worker53d6d213, runtime93c556df and external-contract25974381 sources remain
frozen unchanged. The parent must rerun the136-case gate with this explicit
fixture boundary before claiming GREEN.
