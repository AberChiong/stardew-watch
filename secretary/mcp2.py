import json, urllib.request, sys
url = "http://127.0.0.1:18080/mcp"
def post(p, sid=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid: h["Mcp-Session-Id"] = sid
    r = urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(p).encode(), headers=h), timeout=120)
    return r.headers.get("Mcp-Session-Id"), r.read().decode()
def parse(raw):
    if raw.strip().startswith("{"): return json.loads(raw)
    for line in raw.splitlines():
        if line.startswith("data: "):
            try: return json.loads(line[6:])
            except Exception: pass
    raise ValueError(raw[:200])
sid, _ = post({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"p","version":"1"}}})
try: post({"jsonrpc":"2.0","method":"notifications/initialized"}, sid)
except Exception: pass
cmd = sys.argv[1]
if cmd == "list":
    _, out = post({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}, sid)
    d = parse(out)
    print([t["name"] for t in d["result"]["tools"]])
else:
    _, out = post({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":cmd,"arguments":json.loads(sys.argv[2] if len(sys.argv)>2 else "{}")}}, sid)
    d = parse(out)
    print(d.get("result",{}).get("content",[{}])[0].get("text","")[:400], "| isError:", d.get("result",{}).get("isError"))
