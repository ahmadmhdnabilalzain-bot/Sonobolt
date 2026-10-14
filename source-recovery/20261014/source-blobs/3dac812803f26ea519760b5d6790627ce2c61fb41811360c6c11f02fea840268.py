from pathlib import Path
s=Path('.runtime/el-haraka-correction-20261014/render_cloud_v3.py').read_text().replace('correction-git-v3-20261014','correction-git-v4-20261014')
Path('.runtime/el-haraka-correction-20261014/render_cloud_v4.py').write_text(s)
s=Path('.runtime/el-haraka-correction-20261014/check_cloud_v3.py').read_text().replace('correction-git-v3-20261014','correction-git-v4-20261014').replace('focused3.xml','focused4.xml')
Path('.runtime/el-haraka-correction-20261014/check_cloud_v4.py').write_text(s)
