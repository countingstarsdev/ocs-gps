import sys,os,json,math,hashlib,urllib.request,datetime
import xml.etree.ElementTree as ET
T=open(os.path.expanduser('~/scratch/.gpstoken')).read().strip()
U='https://ocs-gps-ingest.steep-dew-93f9.workers.dev'
def post(path,obj):
    r=urllib.request.Request(U+path,data=json.dumps(obj).encode(),headers={'Authorization':'Bearer '+T,'Content-Type':'application/json','User-Agent':'ocs-gps-loader/1'},method='POST')
    return json.load(urllib.request.urlopen(r,timeout=120))
def put(path,data):
    r=urllib.request.Request(U+path,data=data,headers={'Authorization':'Bearer '+T,'User-Agent':'ocs-gps-loader/1'},method='PUT')
    return json.load(urllib.request.urlopen(r,timeout=300))
B32='0123456789bcdefghjkmnpqrstuvwxyz'
def gh(lat,lon,n=7):
    la=[-90,90];lo=[-180,180];bits=0;bit=0;ch=0;even=True;out=''
    while len(out)<n:
        if even:
            m=(lo[0]+lo[1])/2
            if lon>m: ch=ch*2+1;lo[0]=m
            else: ch*=2;lo[1]=m
        else:
            m=(la[0]+la[1])/2
            if lat>m: ch=ch*2+1;la[0]=m
            else: ch*=2;la[1]=m
        even=not even;bit+=1
        if bit==5: out+=B32[ch];bit=0;ch=0
    return out
def hav(a,b,c,d):
    R=6371000;p=math.pi/180
    x=math.sin((c-a)*p/2)**2+math.cos(a*p)*math.cos(c*p)*math.sin((d-b)*p/2)**2
    return 2*R*math.asin(math.sqrt(x))
def enc(pts):
    out='';pl=pg=0
    for la,lo in pts:
        a=round(la*1e5);b=round(lo*1e5)
        for v in (a-pl,b-pg):
            v=~(v<<1) if v<0 else v<<1
            while v>=0x20: out+=chr((0x20|(v&0x1f))+63);v>>=5
            out+=chr(v+63)
        pl,pg=a,b
    return out
def ln(e): return e.tag.split('}')[-1]
def kid(e,n):
    for c in e:
        if ln(c)==n: return c.text
def ms(t):
    return int(datetime.datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()*1000)
def run(fname,source_id,load_points):
    raw=open(fname,'rb').read(); sha=hashlib.sha256(raw).hexdigest()
    ext=fname.rsplit('.',1)[1].lower()
    a=put(f'/v1/archive/{sha}.{ext}',raw)
    root=ET.fromstring(raw)
    trks=[e for e in root if ln(e)=='trk']
    wpts=[e for e in root if ln(e)=='wpt']
    rtes=[e for e in root if ln(e)=='rte']
    tracks=[]
    for t in trks:
        pts=[]
        for seg in t:
            if ln(seg)!='trkseg': continue
            for p in seg:
                if ln(p)!='trkpt': continue
                tm=kid(p,'time'); el=kid(p,'ele')
                pts.append((float(p.get('lat')),float(p.get('lon')),ms(tm) if tm else None,float(el) if el else None))
        tracks.append((kid(t,'name'),pts))
    n_seen=sum(len(p) for _,p in tracks)
    imp=post('/v1/import',dict(source_id=source_id,origin_key='archive/gps/%s.%s'%(sha,ext),sha256=sha,bytes=len(raw),parser='gpx-pc-loader',parser_version='1',n_seen=n_seen))
    print(fname,'archive existed' if a['existed'] else 'archived','import',imp)
    if imp['existed']: return
    ins_total=0; tmin=tmax=None
    for name,pts in tracks:
        if not pts: continue
        ts=[p[2] for p in pts if p[2]]
        dist=sum(hav(pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1]) for i in range(len(pts)-1))
        la=[p[0] for p in pts];lo=[p[1] for p in pts]
        poly=enc([(p[0],p[1]) for p in pts])
        if len(poly)>400000: poly=None
        tr=post('/v1/track',dict(import_id=imp['import_id'],source_id=source_id,kind='recorded',mode='unknown',name=name,t_start=min(ts) if ts else None,t_end=max(ts) if ts else None,n_points=len(pts),distance_m=dist,west=min(lo),south=min(la),east=max(lo),north=max(la),polyline=poly))
        if ts:
            tmin=min(ts) if tmin is None else min(tmin,min(ts)); tmax=max(ts) if tmax is None else max(tmax,max(ts))
        if load_points:
            rows=[[i,p[2],'recorded' if p[2] else 'none',p[0],p[1],p[3],gh(p[0],p[1]),0] for i,p in enumerate(pts)]
            for i in range(0,len(rows),1500):
                r=post('/v1/points',dict(track_id=tr['track_id'],source_id=source_id,rows=rows[i:i+1500])); ins_total+=r['inserted']
    # waypoints and routes (back end only)
    nw=0
    for w in wpts:
        la,lo=float(w.get('lat')),float(w.get('lon'))
        post('/v1/place',dict(name=kid(w,'name') or 'waypoint',kind='nav_waypoint',lat=la,lon=lo,radius_m=100,source_id=source_id,cell=gh(la,lo),notes='navigation waypoint from '+os.path.basename(fname)));nw+=1
    nr=0
    for r_ in rtes:
        pts=[(float(p.get('lat')),float(p.get('lon'))) for p in r_ if ln(p)=='rtept']
        if not pts: continue
        la=[p[0] for p in pts];lo=[p[1] for p in pts]
        post('/v1/track',dict(import_id=imp['import_id'],source_id=source_id,kind='planned',mode='unknown',name=kid(r_,'name'),n_points=len(pts),distance_m=sum(hav(*pts[i],*pts[i+1]) for i in range(len(pts)-1)),west=min(lo),south=min(la),east=max(lo),north=max(la),polyline=enc(pts)));nr+=1
    post('/v1/finish',dict(import_id=imp['import_id'],n_inserted=ins_total,n_dupe=(n_seen-ins_total) if load_points else n_seen,t_min=tmin,t_max=tmax))
    print(' tracks',len(tracks),'seen',n_seen,'inserted',ins_total,'waypoints',nw,'routes',nr)
def run_seg(fname,source_id):
    raw=open(fname,'rb').read(); sha=hashlib.sha256(raw).hexdigest(); ext='gpx'
    a=put(f'/v1/archive/{sha}.{ext}',raw)
    root=ET.fromstring(raw)
    trks=[e for e in root if ln(e)=='trk']
    wpts=[e for e in root if ln(e)=='wpt']; rtes=[e for e in root if ln(e)=='rte']
    segs=[]
    for ti,t in enumerate(trks,1):
        k=0
        for s in t:
            if ln(s)!='trkseg': continue
            k+=1
            pts=[(float(p.get('lat')),float(p.get('lon')),None,float(kid(p,'ele')) if kid(p,'ele') else None) for p in s if ln(p)=='trkpt']
            if pts: segs.append((ti,k,kid(t,'name'),pts))
    n_seen=sum(len(s[3]) for s in segs)
    imp=post('/v1/import',dict(source_id=source_id,origin_key='archive/gps/%s.%s'%(sha,ext),sha256=sha,bytes=len(raw),parser='gpx-pc-loader-segments',parser_version='2',n_seen=n_seen))
    print('import',imp,'segments',len(segs))
    if imp['existed']: return
    ins=0; ids=[]
    for ti,k,name,pts in segs:
        la=[p[0] for p in pts];lo=[p[1] for p in pts]
        dist=sum(hav(pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1]) for i in range(len(pts)-1))
        tr=post('/v1/track',dict(import_id=imp['import_id'],source_id=source_id,kind='recorded',mode='unknown',name='Track %d leg %d'%(ti,k),n_points=len(pts),distance_m=dist,west=min(lo),south=min(la),east=max(lo),north=max(la),polyline=enc([(p[0],p[1]) for p in pts])))
        ids.append((tr['track_id'],ti,k))
        rows=[[i,None,'none',p[0],p[1],p[3],gh(p[0],p[1]),0] for i,p in enumerate(pts)]
        for i in range(0,len(rows),1500):
            r=post('/v1/points',dict(track_id=tr['track_id'],source_id=source_id,rows=rows[i:i+1500])); ins+=r['inserted']
    for w in wpts:
        la,lo=float(w.get('lat')),float(w.get('lon'))
        post('/v1/place',dict(name=kid(w,'name') or 'waypoint',kind='nav_waypoint',lat=la,lon=lo,radius_m=100,source_id=source_id,cell=gh(la,lo),notes='navigation waypoint from Archive_01_13_2024.gpx'))
    nr=0
    for r_ in rtes:
        pts=[(float(p.get('lat')),float(p.get('lon'))) for p in r_ if ln(p)=='rtept']
        if not pts: continue
        la=[p[0] for p in pts];lo=[p[1] for p in pts]
        post('/v1/track',dict(import_id=imp['import_id'],source_id=source_id,kind='planned',mode='unknown',name=kid(r_,'name'),n_points=len(pts),distance_m=sum(hav(*pts[i],*pts[i+1]) for i in range(len(pts)-1)),west=min(lo),south=min(la),east=max(lo),north=max(la),polyline=enc(pts)));nr+=1
    post('/v1/finish',dict(import_id=imp['import_id'],n_inserted=ins,n_dupe=n_seen-ins))
    print('segments',len(segs),'inserted',ins,'seen',n_seen,'waypoints',len(wpts),'routes',nr)
run_seg(os.path.expanduser('~/mnt/Claude/GPS Inbox/Done/Archive_01_13_2024.gpx'),3)
