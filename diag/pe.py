import sys,os,pefile
def ver(p):
    try:
        i=pefile.PE(p,fast_load=True); i.parse_data_directories([pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']]); v=i.VS_FIXEDFILEINFO[0]; return f"{v.FileVersionMS>>16}.{v.FileVersionMS&65535}.{v.FileVersionLS>>16}"
    except Exception as e: return "-"
for d in "x":
    b=f"{sys.argv[1]}/mlt/bin"
    if not os.path.isdir(b): print(d,"no mlt"); continue
    print(d,{f:ver(os.path.join(b,f)) for f in sorted(os.listdir(b)) if f.startswith("Qt6")})
    # every import satisfied?
    dll={f.lower():os.path.join(r,f) for r,_,fs in os.walk(f"{sys.argv[1]}/mlt") for f in fs if f.lower().endswith((".dll",".exe"))}
    exp={}
    def ex(n):
        if n not in exp:
            pe=pefile.PE(dll[n],fast_load=True); pe.parse_data_directories([0]); exp[n]={e.name for e in getattr(getattr(pe,"DIRECTORY_ENTRY_EXPORT",None),"symbols",[]) if e.name}
        return exp[n]
    bad=0
    for n,p in dll.items():
        pe=pefile.PE(p,fast_load=True); pe.parse_data_directories([1,13])
        for e in getattr(pe,"DIRECTORY_ENTRY_IMPORT",[])+getattr(pe,"DIRECTORY_ENTRY_DELAY_IMPORT",[]):
            t=e.dll.decode().lower()
            if t in dll:
                miss=[i.name for i in e.imports if i.name and i.name not in ex(t)]
                if miss: bad+=1; print("  ",n,"->",t,len(miss),miss[:2])
    print("  files",len(dll),"broken pairs",bad)
