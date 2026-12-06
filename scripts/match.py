import json,math,collections,datetime,os
import xml.etree.ElementTree as ET
P=json.load(open('P.json'))
f=os.path.expanduser('~/mnt/Claude/GPS Inbox/Done/Archive_01_13_2024.gpx')
ns='{http://www.topografix.com/GPX/1/1}'
grid=collections.defaultdict(list); legs={}; 
for ev,el in ET.iterparse(f,events=('end',)):
    if el.tag==ns+'trk':
        name=(el.findtext(ns+'name') or '?')
        for k,seg in enumerate(el.findall(ns+'trkseg'),1):
            pts=[(float(p.get('lat')),float(p.get('lon'))) for p in seg.findall(ns+'trkpt')]
            legs[(name,k)]=len(pts)
            for la,lo in pts: grid[(round(la/0.003),round(lo/0.003))].append((name,k,la,lo))
        el.clear()
print(len(legs),'legs; names',sorted({n for n,_ in legs}))
def hv(a,b,c,d):
    R=6371000;p=math.radians; x=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2; return 2*R*math.asin(math.sqrt(x))
res=collections.defaultdict(list)
for t,la,lo,md in P:
    gi,gj=round(la/0.003),round(lo/0.003); hit=set()
    for di in(-1,0,1):
        for dj in(-1,0,1):
            for n,k,a,b in grid.get((gi+di,gj+dj),()):
                if (n,k) not in hit and hv(la,lo,a,b)<250: hit.add((n,k))
    for h in hit: res[h].append(t)
out=[]
for (n,k),ts in sorted(res.items()):
    days=sorted({datetime.datetime.fromtimestamp(t/1000,datetime.timezone.utc).strftime('%Y-%m-%d') for t in ts})
    out.append((n,k,legs[(n,k)],len(ts),days[0],days[-1],len(days)))
print(len(out),'legs with at least one photo within 250 m')
for o in out: print(o)
json.dump({'%s|%d'%(n,k):[min(v),max(v),len(v)] for (n,k),v in res.items()},open('legphotos.json','w'))
