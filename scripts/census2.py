import os,sys,json,time
from PIL import Image
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except Exception: pass
root,shard,nsh,outp,lim=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],float(sys.argv[5])
t0=time.time(); lst=open('files.txt').read().split('\n')
done=set()
fn=outp+'.%d'%shard
if os.path.exists(fn):
    for l in open(fn):
        try: done.add(json.loads(l)['f'])
        except: pass
out=open(fn,'a')
for i,rel in enumerate(lst):
    if i%nsh!=shard or rel in done or not rel: continue
    if time.time()-t0>lim: break
    p=os.path.join(root,rel); r={'f':rel}
    try:
        ex=Image.open(p).getexif(); sub=ex.get_ifd(0x8769); gps=ex.get_ifd(0x8825)
        r.update(mk=ex.get(271),md=ex.get(272),sw=str(ex.get(305))[:30] if ex.get(305) else None,ln=sub.get(42036),ser=sub.get(42033) or sub.get(42032),dt=sub.get(36867) or ex.get(306),g=bool(gps and 2 in gps and 4 in gps))
    except Exception: r['err']=1
    out.write(json.dumps(r)+'\n'); out.flush()
