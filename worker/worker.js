// ocs-gps-ingest: loader Worker for the ocs-gps D1 database.
// Bindings: D1 `DB`, R2 `R2` (bucket ocs-live-private), secret `LOAD_TOKEN` (bearer). The secret is NOT in this repo.
// Deploy with the Cloudflare connector (keep_bindings: secret_text, d1, r2_bucket) or wrangler.
const num = v => { if (v === null || v === undefined) return 'NULL'; const x = Number(v); if (!Number.isFinite(x)) throw new Error('bad number'); return String(x); };
const str = v => { if (v === null || v === undefined) return 'NULL'; return "'" + String(v).replace(/'/g, "''").slice(0, 500) + "'"; };
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { 'content-type': 'application/json' } });
const BASIS = new Set(['recorded','inferred_track','inferred_photo','manual','none']);
export default {
  async fetch(req, env) {
    const auth = req.headers.get('authorization') || '';
    if (!env.LOAD_TOKEN || auth !== 'Bearer ' + env.LOAD_TOKEN) return new Response('unauthorized', { status: 401 });
    const u = new URL(req.url);
    const now = Date.now();
    try {
      if (req.method === 'PUT' && u.pathname.startsWith('/v1/archive/')) {
        const name = u.pathname.slice('/v1/archive/'.length);
        if (!/^[0-9a-f]{64}\.[a-z0-9]{2,5}$/.test(name)) return json({ error: 'bad name' }, 400);
        const key = 'archive/gps/' + name;
        const ex = await env.R2.head(key);
        if (ex) return json({ ok: true, existed: true, key });
        await env.R2.put(key, req.body);
        return json({ ok: true, existed: false, key });
      }
      if (req.method !== 'POST') return json({ error: 'method' }, 405);
      const b = await req.json();
      if (u.pathname === '/v1/import') {
        const ex = await env.DB.prepare('SELECT id FROM imports WHERE origin_key = ?').bind(b.origin_key).first();
        if (ex) return json({ import_id: ex.id, existed: true });
        const r = await env.DB.prepare('INSERT INTO imports (source_id,origin_key,sha256,bytes,parser,parser_version,status,n_seen,started_at) VALUES (?,?,?,?,?,?,?,?,?)')
          .bind(b.source_id, b.origin_key, b.sha256, b.bytes, b.parser, b.parser_version, 'running', b.n_seen || 0, now).run();
        return json({ import_id: r.meta.last_row_id, existed: false });
      }
      if (u.pathname === '/v1/track') {
        const sql = 'INSERT INTO tracks (import_id,source_id,kind,mode,name,t_start,t_end,n_points,distance_m,west,south,east,north,polyline,created_at) VALUES (' +
          [num(b.import_id), num(b.source_id), str(b.kind || 'recorded'), str(b.mode || 'unknown'), str(b.name), num(b.t_start), num(b.t_end), num(b.n_points), num(b.distance_m), num(b.west), num(b.south), num(b.east), num(b.north), str(b.polyline), num(now)].join(',') + ')';
        const r = await env.DB.prepare(sql).run();
        return json({ track_id: r.meta.last_row_id });
      }
      if (u.pathname === '/v1/points') {
        const tid = num(b.track_id), sid = num(b.source_id);
        const rows = b.rows; let ins = 0;
        const stmts = [];
        for (let i = 0; i < rows.length; i += 250) {
          const vals = rows.slice(i, i + 250).map(r => {
            if (!BASIS.has(r[2])) throw new Error('bad basis');
            if (!/^[0-9a-z]{1,12}$/.test(r[6])) throw new Error('bad cell');
            return '(' + [tid, sid, num(r[0]), num(r[1]), str(r[2]), num(r[3]), num(r[4]), num(r[5]), str(r[6]), num(r[7])].join(',') + ",'primary')";
          });
          stmts.push(env.DB.prepare('INSERT OR IGNORE INTO points (track_id,source_id,seq,t,t_basis,lat,lon,alt,cell,flags,status) VALUES ' + vals.join(',')));
        }
        const res = await env.DB.batch(stmts);
        for (const r of res) ins += r.meta.changes;
        return json({ received: rows.length, inserted: ins });
      }
      if (u.pathname === '/v1/place') {
        const sql = 'INSERT INTO places (name,kind,lat,lon,radius_m,source_id,cell,notes) VALUES (' + [str(b.name), str(b.kind), num(b.lat), num(b.lon), num(b.radius_m || 100), num(b.source_id), str(b.cell), str(b.notes)].join(',') + ')';
        await env.DB.prepare(sql).run();
        return json({ ok: true });
      }
      if (u.pathname === '/v1/photos') {
        const rows = b.rows; const stmts = [];
        for (let i = 0; i < rows.length; i += 40) {
          const vals = rows.slice(i, i + 40).map(r => '(' + [str(r[0]), str(r[1]), str(r[2]), num(r[3]), num(r[4]), num(r[5]), str(r[6]), num(r[7]), str(r[8]), num(r[9]), num(r[10]), num(r[11]), str(r[12]), str(r[13]), str(r[14])].join(',') + ")");
          stmts.push(env.DB.prepare('INSERT OR IGNORE INTO photos (sha256,file_name,rel_path,source_id,import_id,taken_ts,taken_local,tz_offset_min,time_basis,lat,lon,alt,gps_basis,cell,camera) VALUES ' + vals.join(',')));
        }
        const res = await env.DB.batch(stmts); let ins = 0; for (const r of res) ins += r.meta.changes;
        return json({ received: rows.length, inserted: ins });
      }
      if (u.pathname === '/v1/finish') {
        await env.DB.prepare("UPDATE imports SET status='done', n_inserted=?, n_dupe=?, t_min=?, t_max=?, finished_at=? WHERE id=?")
          .bind(b.n_inserted, b.n_dupe, b.t_min ?? null, b.t_max ?? null, now, b.import_id).run();
        return json({ ok: true });
      }
      return json({ error: 'not found' }, 404);
    } catch (e) { return json({ error: String(e).slice(0, 300) }, 500); }
  }
};
