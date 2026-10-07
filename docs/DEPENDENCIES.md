# Local dependencies and provenance

## Installed runtime

- Python 3.11.9 in the project `.venv` (base interpreter already present on this PC).
- librosa 0.11.0, NumPy 2.2.6, SciPy 1.15.3, SoundFile 0.13.1. Exact installed dependency versions are in `requirements-windows.lock.txt`; the local project is installed editable.
- FFmpeg and ffprobe 9.0.1 essentials Windows build, copied from the already verified local test installation into `.runtime/ffmpeg`. This project does not depend on the older prototype's directory at runtime.
- FFmpeg distribution LICENSE and README are retained beside the binaries. Its Windows build provider is linked by the [official FFmpeg download page](https://ffmpeg.org/download.html#build-windows); publisher: [Gyan Windows builds](https://www.gyan.dev/ffmpeg/builds/).

Original archive SHA-256 verified during the earlier installation:

`FEC81AE03971D9DD4BE3EBE02E263BD2EC1D789483F931BDBA5F5715E65DA2E9`

Local binaries:

- ffmpeg.exe: `72A489ECCD008C2EC2C0A5856C5C75BC3D8BBFA90166C4566865C246445E6AA3`
- ffprobe.exe: `19202B23C0043F15AD1B7BCE2344F406FD52BD6EFD8F995CE02E7392A1CEC52F`

Machine-readable details: `.runtime/ffmpeg/provenance.json`.

## Reproduction boundary

`Setup.ps1` installs the recorded Python versions and the local package. If the local FFmpeg binaries are absent, it downloads the publisher's latest essentials archive, verifies that archive against the publisher's SHA-256, and records download provenance. Because that fallback follows the latest release, it is not a promise to reproduce FFmpeg 9.0.1 forever. Retain the current runtime for exact decoder reproduction.

Python wheels and numerical libraries have their own distribution licenses. No pretrained model checkpoints, commercial audio corpus or external API client are included in this baseline. Future model and dataset terms are assessed in the research/data plan before adoption.

## Documentation used for integration

- [librosa 0.11 reference](https://librosa.org/doc/0.11.0/index.html)
- [SoundFile reference](https://python-soundfile.readthedocs.io/en/0.13.1/)
- [FFmpeg command-line reference](https://ffmpeg.org/ffmpeg.html)

These references informed the implementation. Installed behavior is verified by the local test suite; documentation alone is not runtime evidence.
