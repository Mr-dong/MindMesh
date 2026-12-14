import argparse, json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from .store import Store
from .scoring import score

def handler(store):
    class API(BaseHTTPRequestHandler):
        def reply(self, status, body):
            raw=json.dumps(body,ensure_ascii=False).encode(); self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def body(self):
            n=int(self.headers.get("Content-Length","0"))
            if n>1_000_000: raise ValueError("request body too large")
            return json.loads(self.rfile.read(n) or b"{}")
        def do_GET(self):
            u=urlparse(self.path)
            if u.path=="/health": return self.reply(200,{"ok":True,"service":"mindmesh"})
            if u.path=="/v1/export":
                ns=parse_qs(u.query).get("namespace",[None])[0]
                if not ns:return self.reply(400,{"error":"namespace is required"})
                return self.reply(200,{"memories":store.export(ns)})
            parts=u.path.strip("/").split("/")
            if len(parts)==3 and parts[:2]==["v1","memories"]:
                q=parse_qs(u.query); item=store.get(parts[2],q.get("namespace",[""])[0],q.get("agent_id",[""])[0])
                return self.reply(200,item) if item else self.reply(404,{"error":"memory not found"})
            return self.reply(404,{"error":"route not found"})
        def do_POST(self):
            try:
                d=self.body(); p=urlparse(self.path).path
                if p=="/v1/memories":
                    for key in ("namespace","agent_id","text"):
                        if not isinstance(d.get(key),str) or not d[key].strip():return self.reply(400,{"error":f"{key} is required"})
                    if not 0<=float(d.get("confidence",.6))<=1:return self.reply(400,{"error":"confidence must be between 0 and 1"})
                    return self.reply(201,{"memory":store.remember(d)})
                if p=="/v1/recall":
                    for key in ("namespace","agent_id","query"):
                        if not d.get(key):return self.reply(400,{"error":f"{key} is required"})
                    limit=max(1,min(20,int(d.get("limit",5))))
                    return self.reply(200,{"memories":store.recall(d["namespace"],d["agent_id"],d["query"],limit,score)})
                if p=="/v1/feedback":
                    if d.get("outcome") not in ("helpful","unhelpful","correction"):return self.reply(400,{"error":"outcome must be helpful, unhelpful, or correction"})
                    if d.get("outcome")=="correction" and (not isinstance(d.get("corrected_text"),str) or not d["corrected_text"].strip()):
                        return self.reply(400,{"error":"corrected_text is required for correction feedback"})
                    item=store.feedback(d)
                    return self.reply(200,{"memory":item}) if item else self.reply(404,{"error":"memory not found"})
                parts=p.strip("/").split("/")
                if len(parts)==4 and parts[:2]==["v1","memories"] and parts[3] in ("promote","forget"):
                    item=store.transition(parts[2],d.get("namespace",""),d.get("agent_id",""),parts[3],d.get("note",""))
                    return self.reply(200,{"memory":item}) if item else self.reply(404,{"error":"memory not found"})
                return self.reply(404,{"error":"route not found"})
            except (ValueError,TypeError,json.JSONDecodeError) as e:return self.reply(400,{"error":str(e)})
            except Exception as e:return self.reply(500,{"error":str(e)})
        def log_message(self, fmt, *args): pass
    return API

def main():
    parser=argparse.ArgumentParser(description="MindMesh agent memory sidecar"); sub=parser.add_subparsers(dest="command",required=True)
    serve=sub.add_parser("serve"); serve.add_argument("--host",default="127.0.0.1"); serve.add_argument("--port",type=int,default=8765); serve.add_argument("--db",default=os.environ.get("MINDMESH_DB","mindmesh.sqlite3"))
    args=parser.parse_args(); server=ThreadingHTTPServer((args.host,args.port),handler(Store(args.db))); print(f"MindMesh listening on http://{args.host}:{args.port}"); server.serve_forever()

if __name__=="__main__": main()
