"""Arata cele mai mari foldere de date si cache ale programelor. Doar citeste."""
import os,sys,re
from concurrent.futures import ThreadPoolExecutor
H=os.path.expanduser("~");L=os.environ["LOCALAPPDATA"];R=os.environ["APPDATA"]
CACHE=re.compile(r"^(cache|caches|cache2|code cache|gpucache|cacheddata|cachedextensionvsixs|cachedextensions|cachedprofilesdata|dawn.*cache|shadercache|grshadercache|graphitedawncache|service worker|cachestorage|scriptcache|crashpad|crashes|crash reports|logs?|tmp|temp|_cacache|.*-updater|squirreltemp|optguideondevicemodel|component_crx_cache|extensions_crx_cache|startupcache|vm_bundles|media cache|inetcache|webcache|pending|downloads|telemetry|.*cache)$",re.I)
hits={}
def walk(p,depth,base):
    tot=0
    try: es=list(os.scandir(p))
    except OSError: return 0
    for e in es:
        try:
            s=e.stat(follow_symlinks=False)
            if s.st_file_attributes&0x400: continue
            if e.is_dir(follow_symlinks=False): 
                n=walk(e.path,depth+1,base); tot+=n
                if CACHE.match(e.name) and n>10<<20: hits[e.path]=n
            else: tot+=s.st_size
        except OSError: pass
    return tot
def tops(b):
    try: return [e.path for e in os.scandir(b) if e.is_dir(follow_symlinks=False) and not e.is_junction()]
    except OSError: return []
T=[p for b in (L,R,L+"Low",L+r"\Packages",L+r"\Programs",os.environ["ProgramData"]) for p in tops(b)]+[p for p in tops(H) if os.path.basename(p).startswith(".")]
T=[t for t in T if t.lower() not in ((L+r"\packages").lower(),(L+r"\programs").lower())]
with ThreadPoolExecutor(6) as x: S=dict(zip(T,x.map(lambda t:walk(t,0,t),T)))
f=lambda n:f"{n/2**20:9.0f} MB"
print("== TOP"); [print(f(n),p) for p,n in sorted(S.items(),key=lambda x:-x[1])[:55] if n>80<<20]
print("== CACHE"); 
keep=[p for p in hits if not any(p!=q and p.startswith(q+"\\") for q in hits)]
[print(f(hits[p]),p) for p in sorted(keep,key=lambda p:-hits[p])[:90]]
print("== CLAUDE")
for b in [H+r"\.claude",R+r"\Claude",L+r"\Claude",L+r"\AnthropicClaude",L+r"\claude-cli-nodejs",L+r"\Temp\claude",L+r"\claude",H+r"\.local\share\claude",H+r"\.cache\claude"]+[p for p in tops(L+r"\Packages") if "claude" in p.lower()]+[p+r"\LocalCache\Roaming\Claude" for p in tops(L+r"\Packages") if "claude" in p.lower()]:
    if os.path.isdir(b):
        print(b)
        r=[(walk(e.path,0,b) if e.is_dir(follow_symlinks=False) else e.stat().st_size,e.name) for e in os.scandir(b)]
        for n,m in sorted(r,reverse=True)[:22]:
            if n>300000: print("  ",f(n),m)
