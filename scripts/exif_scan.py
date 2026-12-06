import os,sys,json
from PIL import Image
from PIL.ExifTags import TAGS,GPSTAGS
root=sys.argv[1]; out=[]
def dms(v,ref):
    d=float(v[0])+float(v[1])/60+float(v[2])/3600
    return -d if ref in('S','W') else d
for dp,_,fs in os.walk(root):
    for f in fs:
        p=os.path.join(dp,f); r={'file':os.path.relpath(p,root),'bytes':os.path.getsize(p)}
        try:
            im=Image.open(p); ex=im.getexif()
            sub=ex.get_ifd(0x8769); gps=ex.get_ifd(0x8825)
            r['taken']=sub.get(36867) or ex.get(306)
            r['off']=sub.get(36880)
            if gps and 2 in gps and 4 in gps:
                r['lat']=dms(gps[2],gps.get(1,'N')); r['lon']=dms(gps[4],gps.get(3,'E'))
                r['gpsdate']=gps.get(29); 
                if 7 in gps: r['gpstime']=[float(x) for x in gps[7]]
        except Exception as e: r['err']=str(e)[:60]
        out.append(r)
json.dump(out,open(sys.argv[2],'w'))
n=len(out); print(n,'files; taken',sum('taken' in r and r['taken'] is not None for r in out),'; gps',sum('lat' in r for r in out),'; gpsdate',sum('gpsdate' in r for r in out),'; errs',sum('err' in r for r in out))
