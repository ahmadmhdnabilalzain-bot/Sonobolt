from pathlib import Path
s=Path('.runtime/el-haraka-correction-20261014/check_cloud.py').read_text().replace('correction-git-20261014','correction-git-v2-20261014').replace('focused1.xml','focused2.xml')
s='\n'.join(line for line in s.splitlines() if not line.startswith("(root/'models').symlink_to"))+'\n'
Path('.runtime/el-haraka-correction-20261014/check_cloud_v2.py').write_text(s)
