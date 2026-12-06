import math,os,json,collections
import xml.etree.ElementTree as ET
ns='{http://www.topografix.com/GPX/1/1}'
f=os.path.expanduser('~/mnt/Claude/GPS Inbox/Done/Archive_01_13_2024.gpx')
root=ET.parse(f).getroot()
W=[]
for w in root.findall(ns+'wpt'):
    W.append(dict(n=w.findtext(ns+'name'),t=w.findtext(ns+'time'),la=float(w.get('lat')),lo=float(w.get('lon'))))
legs={}
for trk in root.findall(ns+'trk'):
    nm=trk.findtext(ns+'name')
    for k,seg in enumerate(trk.findall(ns+'trkseg'),1):
        legs[(nm,k)]=[(float(p.get('lat')),float(p.get('lon'))) for p in seg.findall(ns+'trkpt')]
def hv(a,b,c,d):
    p=math.radians; x=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2; return 2*6371000*math.asin(math.sqrt(x))/1852
print(len(W),'waypoints;',sum(1 for w in W if w['t']),'with time')
print(collections.Counter((w['t'] or '')[:7] for w in W))
out=[]
for w in sorted(W,key=lambda w:w['t'] or ''):
    best=[]
    for k,pts in legs.items():
        d=min(hv(w['la'],w['lo'],a,b) for a,b in pts[::max(1,len(pts)//60)]+[pts[0],pts[-1]])
        best.append((round(d,2),k))
    best.sort(); w['near']=[(d,f'{k[0][-1]}.{k[1]}') for d,k in best[:3] if d<1.0]
    out.append(w)
for w in out: print((w['t'] or '-')[:16],w['n'],round(w['la'],3),round(w['lo'],3),w['near'])
