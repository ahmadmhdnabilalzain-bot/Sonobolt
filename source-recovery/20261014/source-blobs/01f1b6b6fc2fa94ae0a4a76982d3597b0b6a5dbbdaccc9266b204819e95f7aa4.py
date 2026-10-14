from pathlib import Path
s=Path('.runtime/el-haraka-correction-20261014/check_cloud_v2.py').read_text().replace('correction-git-v2-20261014','correction-git-v3-20261014').replace('focused2.xml','focused3.xml')
Path('.runtime/el-haraka-correction-20261014/check_cloud_v3.py').write_text(s)
