import ast,hashlib,json,pathlib
root=pathlib.Path(__file__).absolute().parent.parent
body=(root/'.runtime/transfer_queue_red_source_packet.py').read_bytes()
assert len(body)==5658 and hashlib.sha256(body).hexdigest()=='258255485565dbd06c2a9b09131c4a4d047f5d015f68a7f244e398153b9ec9f2'
needle=b"    members += [{'path':args.freeze,'bytes':args.size,'sha256':args.digest}]\n"
assert body.count(needle)==1
extra="""    if args.freeze == '.runtime/natural-analysis-queue-preparation/semantic-successor/SOURCE-FREEZE.json':
        if (args.size,args.digest) != (44754,'bad438a4ff913fe34eaa473b766ce4a2aa0c7259e58cdcb61d2bc0d1fd7de619'):
            raise ValueError('Exact immutable semantic265 source freeze required')
        members += [
            {'path':'.runtime/natural-analysis-queue-preparation/semantic-green-operator-preparation/CONTROL-MANIFEST.json','bytes':13923,'sha256':'97e0c37979f965e068a18ed8be0bbacc11037475439c9b9260a86ab13f8adaa6'},
            {'path':'.runtime/natural-analysis-queue-preparation/semantic-green-operator-preparation/dispatch_queue_semantic_green10_once.py','bytes':8927,'sha256':'8ed83266ef7e26da4d2b1f0f6c56caed2fe6adceaf644e7e4d8b7147c18db38c'},
            {'path':'.runtime/natural-analysis-queue-independent/SEMANTIC-SUCCESSOR-REVIEW.json','bytes':3565,'sha256':'72f807a381a7c2913b485c8d1581614413c784965f2724e07e14c05b4869a989'},
            {'path':'.runtime/natural-analysis-queue-preparation/current-red/RED-QUALIFIED.json','bytes':12867,'sha256':'ba694dd81c940dda567aaed1f70c131fbac27c6c60b43b7937111747a6024bd1'},
            {'path':'.runtime/natural-analysis-queue-preparation/current-red/pytest.ini','bytes':37,'sha256':'e3e9e02cbcf0b8d5307f64c607547b503facf6d2a773f8bc3c6063c474fef76f'},
        ]
""".encode()
successor=body.replace(needle,needle+extra);ast.parse(successor)
path=root/'.runtime/transfer_queue_green_source_packet.py'
with path.open('xb') as f:f.write(successor)
assert successor.replace(needle+extra,needle)==body
print(json.dumps({'helper':str(path),'bytes':len(successor),'sha256':hashlib.sha256(successor).hexdigest(),'scope':'immutable265 plus five explicitly pinned admission leaves and its primary freeze =271','target_imports':False}))
