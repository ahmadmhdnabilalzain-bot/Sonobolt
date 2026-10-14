import ast,pathlib
root=pathlib.Path(__file__).absolute().parent.parent
body=(root/'.runtime/collect_queue_red10.py').read_bytes()
changes=[
 (b"folder=root/'.runtime/natural-analysis-queue-preparation/current-red'",b"folder=root/'.runtime/natural-analysis-queue-preparation/semantic-successor'"),
 (b'4001f2c8786375941c3b91515b7bbaf4c0df0c252e2716aa19d9116dbb584e56',b'bad438a4ff913fe34eaa473b766ce4a2aa0c7259e58cdcb61d2bc0d1fd7de619'),
 (b'263',b'265'),
 (b'b3dc81c6a2bc440585c49e858ca36c67',b'd6064c4cae3b4a929a58bfd34c6c1c57'),
 (b'natural-analysis-queue-red10-cf33c7caee9a405297a6612a6b672ebc.xml',b'natural-analysis-queue-green10-e869dd7495e041ea89f8024004242424.xml'),
 (b'original RED metadata',b'original private proposed queue metadata'),
]
for old,new in changes:
 assert old in body;body=body.replace(old,new)
ast.parse(body)
with (root/'.runtime/collect_queue_green10.py').open('xb') as f:f.write(body)
