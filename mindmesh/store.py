import json, sqlite3, time, uuid
from pathlib import Path

class Store:
    def __init__(self, path="mindmesh.sqlite3"):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, namespace TEXT NOT NULL, agent_id TEXT NOT NULL,
              type TEXT NOT NULL, text TEXT NOT NULL, source TEXT, confidence REAL NOT NULL, tags TEXT NOT NULL,
              status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL, uses INTEGER NOT NULL DEFAULT 0,
              helpful INTEGER NOT NULL DEFAULT 0, unhelpful INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX IF NOT EXISTS memories_scope ON memories(namespace, agent_id, status);
            CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY AUTOINCREMENT, memory_id TEXT NOT NULL,
              at REAL NOT NULL, action TEXT NOT NULL, snapshot TEXT NOT NULL, note TEXT);
            """)

    def db(self):
        c=sqlite3.connect(self.path); c.row_factory=sqlite3.Row; return c

    def _dict(self, row):
        if not row: return None
        d=dict(row); d["tags"]=json.loads(d["tags"]); return d

    def remember(self, data):
        now=time.time(); ident=str(uuid.uuid4()); text=data["text"].strip()
        with self.db() as c:
            # Merge near-identical text within the same agent scope; preserve original provenance in revision log.
            row=c.execute("SELECT * FROM memories WHERE namespace=? AND agent_id=? AND text=? AND status!='forgotten'",(data["namespace"],data["agent_id"],text)).fetchone()
            if row:
                ident=row["id"]; c.execute("UPDATE memories SET updated_at=?, confidence=MAX(confidence,?), tags=?, source=? WHERE id=?",
                    (now,float(data.get("confidence",.6)),json.dumps(sorted(set(json.loads(row["tags"])+data.get("tags",[])))),data.get("source","agent"),ident))
                action="reinforced"
            else:
                c.execute("INSERT INTO memories(id,namespace,agent_id,type,text,source,confidence,tags,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (ident,data["namespace"],data["agent_id"],data.get("type","fact"),text,data.get("source","agent"),float(data.get("confidence",.6)),json.dumps(data.get("tags",[])),"candidate",now,now)); action="created"
            snap=self._dict(c.execute("SELECT * FROM memories WHERE id=?",(ident,)).fetchone())
            c.execute("INSERT INTO revisions(memory_id,at,action,snapshot,note) VALUES(?,?,?,?,?)",(ident,now,action,json.dumps(snap),data.get("source")))
            return snap

    def recall(self, namespace, agent_id, query, limit, score_fn):
        with self.db() as c:
            rows=c.execute("SELECT * FROM memories WHERE namespace=? AND agent_id=? AND status!='forgotten'",(namespace,agent_id)).fetchall()
            now=time.time(); scored=[]
            for row in rows:
                m=self._dict(row); m["score"]=score_fn(query,m,now)
                if m["score"]>0.13: scored.append(m)
            scored.sort(key=lambda m:(m["score"],m["updated_at"]),reverse=True); selected=scored[:limit]
            for m in selected: c.execute("UPDATE memories SET uses=uses+1 WHERE id=?",(m["id"]))
            return selected

    def feedback(self, data):
        now=time.time(); outcome=data["outcome"]
        if outcome == "correction":
            corrected_text=data.get("corrected_text", "").strip()
            if not corrected_text: raise ValueError("corrected_text is required for correction feedback")
        with self.db() as c:
            row=c.execute("SELECT * FROM memories WHERE id=? AND namespace=? AND agent_id=?",(data["memory_id"],data["namespace"],data["agent_id"])).fetchone()
            if not row: return None
            if outcome == "correction":
                note=data.get("note", "").strip()
                c.execute("INSERT INTO revisions(memory_id,at,action,snapshot,note) VALUES(?,?,?,?,?)",
                    (data["memory_id"],now,"correction_before",json.dumps(self._dict(row)),note or "before correction"))
                c.execute("UPDATE memories SET text=?,status='candidate',helpful=0,unhelpful=0,updated_at=? WHERE id=?",
                    (corrected_text,now,data["memory_id"]))
                updated=c.execute("SELECT * FROM memories WHERE id=?",(data["memory_id"],)).fetchone()
                c.execute("INSERT INTO revisions(memory_id,at,action,snapshot,note) VALUES(?,?,?,?,?)",
                    (data["memory_id"],now,"correction",json.dumps(self._dict(updated)),note or "corrected by agent feedback"))
            else:
                col="helpful" if outcome=="helpful" else "unhelpful"
                c.execute(f"UPDATE memories SET {col}={col}+1, updated_at=? WHERE id=?",(now,data["memory_id"]))
                c.execute("INSERT INTO revisions(memory_id,at,action,snapshot,note) VALUES(?,?,?,?,?)",
                    (data["memory_id"],now,"feedback",json.dumps(self._dict(row)),f"{outcome}: {data.get('note','')}"))
            return self._dict(c.execute("SELECT * FROM memories WHERE id=?",(data["memory_id"],)).fetchone())

    def get(self, ident, namespace, agent_id):
        with self.db() as c:
            row=c.execute("SELECT * FROM memories WHERE id=? AND namespace=? AND agent_id=?",(ident,namespace,agent_id)).fetchone()
            if not row:return None
            d=self._dict(row)
            d["revisions"]=[{"at":x["at"],"action":x["action"],"snapshot":json.loads(x["snapshot"]),"note":x["note"]}
                for x in c.execute("SELECT at,action,snapshot,note FROM revisions WHERE memory_id=? ORDER BY id",(ident,)).fetchall()]
            return d

    def transition(self, ident, namespace, agent_id, action, note=""):
        now=time.time()
        with self.db() as c:
            row=c.execute("SELECT * FROM memories WHERE id=? AND namespace=? AND agent_id=?",(ident,namespace,agent_id)).fetchone()
            if not row:return None
            if action=="promote" and row["helpful"]<=row["unhelpful"]: raise ValueError("promotion requires more helpful than unhelpful feedback")
            status="verified" if action=="promote" else "forgotten"
            c.execute("UPDATE memories SET status=?,updated_at=? WHERE id=?",(status,now,ident))
            snap=self._dict(c.execute("SELECT * FROM memories WHERE id=?",(ident,)).fetchone())
            c.execute("INSERT INTO revisions(memory_id,at,action,snapshot,note) VALUES(?,?,?,?,?)",(ident,now,action,json.dumps(snap),note)); return snap

    def export(self, namespace):
        with self.db() as c: return [self._dict(r) for r in c.execute("SELECT * FROM memories WHERE namespace=? ORDER BY created_at",(namespace,)).fetchall()]
