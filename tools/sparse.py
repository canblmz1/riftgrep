#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Finds 1 + x^8a + x^8b + x^8c = 0 mod P, so that a byte may be moved forward by c-b, c-a and c bytes.
import numpy as np, zlib, random, time
P=0x04C11DB7
N=6000
T=np.zeros(N,dtype=np.uint64); v=1
for n in range(N):
    T[n]=v
    for _ in range(8): v=((v<<1)^((v>>31)*0x104C11DB7))&0xffffffff
order=np.argsort(T); S=T[order]
t0=time.time(); found=[]
for c in range(64,N):
    want=T[1:c]^T[c]^T[0]
    at=np.minimum(np.searchsorted(S,want),N-1)
    for a in np.nonzero(S[at]==want)[0]:
        b=int(order[at[a]]); a=int(a)+1
        if a<b<c: found.append((c,c-b,c-a))
print("4 terms (offsets d3,d1,d2):",len(found),"in",round(time.time()-t0,1),"s"); 
for f in found[:8]: print("  ",f)
good=[f for f in found if f[1]>=128]; print("with least offset >= 128:",good[:5])
def check(d3,d1,d2):
    r=random.Random(1); n=d3*3+77; b=bytearray(r.randbytes(n)); want=zlib.crc32(bytes(b))
    for i in range(4): b[i]^=0xff
    for i in range(n-d3):
        for d in (d1,d2,d3): b[i+d]^=b[i]
        b[i]=0
    crc=0
    tail=bytes(b[n-d3:])
    # raw remainder with a zero start: zlib's start is all ones, so undo it on the first four bytes
    t=bytearray(tail)
    for i in range(4): t[i]^=0xff
    return zlib.crc32(bytes(t))==want
for f in (good or found)[:3]: print(f,"folding keeps zlib's CRC:",check(*f))
