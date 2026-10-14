"""Capture actual CLI version/help/physical identity without audio execution."""
import hashlib,json,stat,subprocess
from pathlib import Path
root=Path('/workspaces/djai-engine'); binary=Path('/usr/bin/rubberband')
assert binary.resolve(strict=True)==binary
def physical():
    value=binary.lstat()
    assert stat.S_ISREG(value.st_mode) and value.st_nlink==1
    return {'device':value.st_dev,'inode':value.st_ino,'bytes':value.st_size,'links':value.st_nlink,'mtime_ns':value.st_mtime_ns,'ctime_ns':value.st_ctime_ns}
before=physical(); value=binary.read_bytes(); digest=hashlib.sha256(value).hexdigest()
assert len(value)==335368 and digest=='b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
version=subprocess.run([str(binary),'--version'],capture_output=True,check=True,timeout=10)
assert version.stdout==b'' and version.stderr.strip()==b'3.1.2'
help_result=subprocess.run([str(binary),'--help'],capture_output=True,check=False,timeout=10)
assert help_result.returncode==2 and b'--timemap' in help_result.stderr and b'overall stretch factor' in help_result.stderr
for name,raw in (('stdout',help_result.stdout),('stderr',help_result.stderr)):
    destination_stream=root/'.runtime/cloud-reports'/f'rubberband-cli-observation-help.{name}.txt'
    with destination_stream.open('xb') as stream: stream.write(raw)
package=subprocess.run(['dpkg-query','-W','-f=${Version}','rubberband-cli'],capture_output=True,check=True,timeout=10)
assert package.stdout==b'3.1.2+dfsg0-1'
assert physical()==before and hashlib.sha256(binary.read_bytes()).hexdigest()==digest
result={'schema':'rubberband-cli-native-observation-v1','status':'metadata_verified_audio_unexecuted',
    'path':str(binary),'sha256':digest,'physical':before,'version':'3.1.2','debian_package':'3.1.2+dfsg0-1',
    'version_returncode':0,'version_streams':{name:{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'literal_utf8':raw.decode('utf-8')} for name,raw in (('stdout',version.stdout),('stderr',version.stderr))},'help_returncode':2,'help_streams':{name:{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} for name,raw in (('stdout',help_result.stdout),('stderr',help_result.stderr))},
    'scope':'One freshly installed official Debian CLI, literal version/help and unchanged physical/byte identity. No recording decode, stretch, time-map alignment, pitch, gain, musical or artistic qualification; no exhaustive native-library or OS closure claim.'}
destination=root/'.runtime/cloud-reports/rubberband-cli-observation.json'
assert not destination.exists()
with destination.open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2); stream.write('\n')
print(json.dumps(result,sort_keys=True))
