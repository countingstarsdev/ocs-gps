import os,sys,json,datetime,hashlib
sys.argv=[sys.argv[0]]
exec(open('load_gpx.py').read().split('def run')[0])  # post, put, gh helpers
srcmap={'iPhone 7 Plus':4,'iPhone XS Max':5,'iPhone 11 Pro Max':6,'iPhone 13 Pro Max':7,'iPhone 15 Pro Max':8,'iPhone 16 Pro Max':9,'iPhone 18 Pro Max':10,'iPhone 6s Plus':11,'iPhone 6s':12,'Pixel 3 XL':13,'FC6520':14,'SGH-I917':15,'Lumia 640 XL LTE Dual SIM':16,'Lumia 1520':17,'Lumia 920':18}
rows=[json.loads(l) for s in range(4) for l in open('ext.%d'%s) if l.strip()]
out=[];seen=set()
for r in rows:
    if r.get('err') or 'h' not in r: continue
    md=(r.get('md') or '').strip()
    if md not in srcmap: continue
    if abs(r['lat'])<0.5 and abs(r['lon'])<0.5: continue
    try:
        if r.get('gd') and r.get('gt'):
            y,m,d=map(int,r['gd'].split(':')); h,mi,s=r['gt']; t=datetime.datetime(y,m,d,int(h),int(mi),int(s),tzinfo=datetime.timezone.utc); basis='gps_utc'
        else:
            t=datetime.datetime.strptime(r['dt'],'%Y:%m:%d %H:%M:%S').replace(tzinfo=datetime.timezone.utc); basis='exif_local_as_utc'; off=None
            if r.get('off'):
                sg=1 if r['off'][0]=='+' else -1; hh,mm=r['off'][1:].split(':'); t-=sg*datetime.timedelta(hours=int(hh),minutes=int(mm)); basis='exif_with_offset'
    except Exception: continue
    off=None
    if r.get('off'):
        try: sg=1 if r['off'][0]=='+' else -1; hh,mm=r['off'][1:].split(':'); off=sg*(int(hh)*60+int(mm))
        except: off=None
    key='p64md5:'+r['h']+':'+str(int(t.timestamp()))
    if key in seen: continue
    seen.add(key)
    name=os.path.basename(r['f'])
    out.append([key,name,r['f'],srcmap[md],None,int(t.timestamp()*1000),(r.get('dt') or '').replace(':','-',2),off,basis,r['lat'],r['lon'],r.get('alt'),'exif',gh(r['lat'],r['lon'],7),md])
print(len(out),'rows to load')
imp=post('/v1/import',{'source_id':4,'origin_key':'photos-pictures-2019-2023-scan-2026-12-06','sha256':'n/a','bytes':0,'parser':'exif-scan','parser_version':'1','n_seen':len(out)})
iid=imp['import_id']; print('import',imp)
for o in out: o[4]=iid
ins=0
for i in range(0,len(out),200):
    res=post('/v1/photos',{'rows':out[i:i+200]}); ins+=res['inserted']
print('inserted',ins)
post('/v1/finish',{'import_id':iid,'n_inserted':ins,'n_dupe':len(out)-ins,'t_min':min(o[5] for o in out),'t_max':max(o[5] for o in out)})
