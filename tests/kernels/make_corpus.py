#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""make_corpus.py OUT: writes gzip files of many kinds, and OUT/expected.txt with what `kernels gunzip` prints for each.

OUT/damaged has files with random damage, and OUT/damaged.txt what Python's zlib makes of them."""
import gzip,zlib,random,struct,os,sys
os.makedirs(sys.argv[1],exist_ok=True); os.chdir(sys.argv[1])
r=random.Random(7)
words=[b"INFO",b"WARN",b"ERROR",b"timeout",b"GET /index.html",b"user",b"connection reset",b"200",b"404",b"\xc4\xb1\xc5\x9f\xc4\xb1k"]
def log(n):
    out=[];size=0;t=1700000000
    while size<n:
        t+=r.randrange(3); w=r.choices(words,[60,8,1,1,20,20,1,20,2,1],k=4)
        l=b"%d 10.%d.%d.%d %s id=%x\n"%(t,r.randrange(9),r.randrange(256),r.randrange(256),b" ".join(w),r.getrandbits(32)); out.append(l);size+=len(l)
    return b"".join(out)
def member(d,level=6,strategy=0,flags=0,extra=b"",wbits=-15):
    c=zlib.compressobj(level,8,wbits,8,strategy); body=c.compress(d)+c.flush()
    h=b"\x1f\x8b\x08"+bytes([flags])+b"\0\0\0\0\0\x03"+extra
    if flags&2: h+=struct.pack("<H",zlib.crc32(h)&0xffff)
    return h+body+struct.pack("<II",zlib.crc32(d),len(d)&0xffffffff)
L=log(3_000_000); S=log(5000); N=r.randbytes(300_000)
F={}
for lv in (1,6,9): F[f"log{lv}.gz"]=(member(L,lv),L)
F["stored.gz"]=(member(L,0),L); F["fixed.gz"]=(member(L,6,zlib.Z_FIXED),L); F["huff.gz"]=(member(L,6,zlib.Z_HUFFMAN_ONLY),L); F["rle.gz"]=(member(L,6,zlib.Z_RLE),L)
F["noise.gz"]=(member(N),N); F["zeros.gz"]=(member(b"\0"*2_000_000),b"\0"*2_000_000); F["empty.gz"]=(member(b""),b""); F["one.gz"]=(member(b"x"),b"x")
F["far.gz"]=(member(N[:32768]*8,9),N[:32768]*8); F["period.gz"]=(member(b"abcdefghijklmnopq"*9999),b"abcdefghijklmnopq"*9999)
F["headers.gz"]=(member(S,6,0,4|8|16|2,struct.pack("<H",300)+b"e"*300+b"name\0comment\0"),S)
F["members.gz"]=(b"".join(member(S[i:i+97]) for i in range(0,len(S),97)),S); F["padded.gz"]=(member(S)+b"\0"*1000,S); F["garbage.gz"]=(member(S)+b"junk after",S)
F["wbits9.gz"]=(member(L[:500000],9,0,0,b"",-9),L[:500000])
bad={"cut.gz":member(S)[:-200],"cuttrailer.gz":member(S)[:-3],"crc.gz":member(S)[:-8]+b"\0\0\0\0"+member(S)[-4:],"length.gz":member(S)[:-4]+b"\1\0\0\0"}
exp=[]
for n,(g,d) in F.items():
    open(n,"wb").write(g); exp.append(f"{len(d)} {zlib.crc32(d):08x} {'Garbage' if n=='garbage.gz' else 'End'} {n}")
    if n!="garbage.gz": assert gzip.decompress(g)==d
for n,g in bad.items():
    open(n,"wb").write(g); d=zlib.decompressobj(31).decompress(g) if n=="cut.gz" else S
    exp.append(f"{len(d)} {zlib.crc32(d):08x} {dict(zip(bad,('Truncated','Truncated','Checksum','Length')))[n]} {n}")
os.makedirs("damaged",exist_ok=True); verdicts=[]
bases=[member(S[:n],lv,st) for n in (40,700,5000) for lv,st in ((6,0),(1,0),(6,zlib.Z_FIXED),(0,0))]+[member(N[:200]+S[:200]*3)]
for i in range(1000):
    g=bytearray(r.choice(bases))
    for _ in range(r.choice((1,1,1,2))): g[r.randrange(10,len(g))]^=r.randrange(1,256)
    if r.randrange(4)==0: del g[r.randrange(10,len(g)):]
    z=zlib.decompressobj(31)
    try: d=z.decompress(g); verdict=f"{len(d)} {zlib.crc32(d):08x} {'Garbage' if z.unused_data.strip(bytes(1)) else 'End'}" if z.eof else "refused"
    except zlib.error: verdict="refused"
    open(f"damaged/{i:03}","wb").write(g); verdicts.append(f"{verdict} {i:03}")
open("damaged.txt","w",newline="\n").write("\n".join(verdicts)+"\n")
open("expected.txt","w",newline="\n").write("\n".join(sorted(exp))+"\n")
