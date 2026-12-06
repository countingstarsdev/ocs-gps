import os,sys,json,time,hashlib
from PIL import Image
import pillow_heif; pillow_heif.register_heif_opener()
root=os.path.expanduser('~/mnt/Pictures'); shard,nsh,lim=int(sys.argv[1]),int(sys.argv[2]),float(sys.argv[3])
t0=time.time(); lst=[l.rstrip('\n') for l in open('cand.txt')]
fn='ext.%d'%shard; done=set()
if os.path.exists(fn):
    for l in open(fn):
        try: done.add(json.loads(l)['f'])
        except: pass
out=open(fn,'a')
def dms(v,r): 
    x=float(v[0])+float(v[1])/60+float(v[2])/3600; return -x if r in('S','W') else x
for i,rel in enumerate(lst):
    if i%nsh!=shard or rel in done: continue
    if time.time()-t0>lim: break
    p=os.path.join(root,rel); r={'f':rel}
    try:
        ex=Image.open(p).getexif(); sub=ex.get_ifd(0x8769); g=ex.get_ifd(0x8825)
        r['md']=ex.get(272); r['dt']=sub.get(36867) or ex.get(306); r['off']=sub.get(36880)
        r['lat']=round(dms(g[2],g.get(1,'N')),6); r['lon']=round(dms(g[4],g.get(3,'E')),6)
        r['gd']=g.get(29); r['gt']=[float(x) for x in g[7]] if 7 in g else None
        r['alt']=float(g[6]) if 6 in g else None; r['spd']=float(g[13]) if 13 in g else None
        r['bytes']=os.path.getsize(p)
        with open(p,'rb') as fh: r['h']=hashlib.md5(fh.read(65536)).hexdigest()
    except Exception as e: r['err']=str(e)[:40]
    out.write(json.dumps(r)+'\n'); out.flush()
