"""RED-only pinned-library adapter; import is standard-library-only.

Numerical imports belong exclusively to the selected supervised interpreter.
No package installation, checkpoint download or subprocess belongs here.
"""


def load_backend(selection, *, module_loader=None, version_reader=None,
                 interpreter_info=None):
    """Verify original selection, interpreter/prefix and installed versions.

Require CPU2 environment before importing TensorFlow, no bytecode writes, and
all numerical module files in the frozen prefix/dependency inventory. Return
configure_cpu/install_provider/handshake/resample_poly/Separator/write_float API
consumed by isolated_worker.work. Both publisher restore routes use the same
ModelProvider.default class descriptor; restore that original descriptor.
Constructor MWF=False/multiprocess=False; convert readonly full-source arrays
and retain copied canonical authority. Injected helpers are explicit pure-test
external boundaries, never a claim that a callable is hard supervision.
"""
    raise NotImplementedError('Awaiting actual pinned-backend RED')


def write_reserved_float(path, samples, rate):
    """Write finite44100Hz stereo FLOAT RIFF into a caller-owned regular file.

Use r+b, never create/unlink/replace a path, preserve inode, retain gain and
float32 representation rounding, bound serialization chunks and truncate the
complete body. No extra SoundFile dependency or normalization.
"""
    raise NotImplementedError('Awaiting actual reserved-FLOAT-writer RED')
