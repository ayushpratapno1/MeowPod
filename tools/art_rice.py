"""Lossless RGB565 spatial predictor + Rice coding, matching MeowArtRice.h."""
from collections import Counter
import struct

def predict(l,u,ul,mode):
    if mode==0:return l
    if mode==1:return u
    return max(min(l,u),min(max(l,u),l+u-ul))

SHIFTS=(11,5,0)
MASKS=(31,63,31)

class RiceImage:
    def __init__(self,raw):
        if len(raw)%2:raise ValueError("odd RGB565 size")
        words=struct.unpack("<"+"H"*(len(raw)//2),raw)
        self.planes=[]
        for mode in range(3):
            planes=[bytearray() for _ in range(3)]
            for i,v in enumerate(words):
                left=i%160!=0;up=i>=160
                l=words[i-1] if left else 0;u=words[i-160] if up else 0
                ul=words[i-161] if left and up else 0
                for c,(shift,mask) in enumerate(zip(SHIFTS,MASKS)):
                    p=predict((l>>shift)&mask,(u>>shift)&mask,(ul>>shift)&mask,mode)
                    d=(((v>>shift)&mask)-p)&mask
                    if d>mask//2:d-=mask+1
                    planes[c].append(-2*d-1 if d<0 else 2*d)
            self.planes.append(planes)
    def encode(self,offset,count,limit=510):
        if offset%2 or count%2 or count<=0:return None
        a=offset//2;b=a+count//2
        best=None
        for mode,planes in enumerate(self.planes):
            if b>len(planes[0]):return None
            ks=[];cost=0
            for plane in planes:
                hist=Counter(plane[a:b])
                bits,k=min((sum(n*((z>>k)+1+k) for z,n in hist.items()),k) for k in range(6))
                ks.append(k);cost+=bits
            size=2+(cost+7)//8
            if best is None or size<best[0]:best=(size,mode,ks)
        size,mode,ks=best
        if size>limit:return None
        out=bytearray((mode|(ks[0]<<2)|(ks[1]<<5),ks[2]))
        acc=used=0
        for values in zip(*(p[a:b] for p in self.planes[mode])):
            for z,k in zip(values,ks):
                q=z>>k
                acc|=(1|((z&((1<<k)-1))<<1))<<(used+q)
                used+=q+1+k
                while used>=8:
                    out.append(acc&255);acc>>=8;used-=8
        if used:out.append(acc&255)
        if len(out)!=size:raise AssertionError("Rice size mismatch")
        return bytes(out)

def decode_rice(encoded,prefix,count):
    """Host reference decoder; prefix contains already reconstructed pixels."""
    if len(encoded)<3 or len(prefix)%2 or count%2 or count<=0:raise ValueError("Rice size")
    mode=encoded[0]&3;ks=((encoded[0]>>2)&7,encoded[0]>>5,encoded[1])
    if mode>2 or max(ks)>5:raise ValueError("Rice header")
    words=list(struct.unpack("<"+"H"*(len(prefix)//2),prefix))
    bit=16;total=len(encoded)*8
    def get():
        nonlocal bit
        if bit>=total:raise ValueError("truncated Rice stream")
        v=(encoded[bit//8]>>(bit%8))&1;bit+=1;return v
    for i in range(len(words),len(words)+count//2):
        left=i%160!=0;up=i>=160
        l=words[i-1] if left else 0;u=words[i-160] if up else 0
        ul=words[i-161] if left and up else 0;v=0
        for shift,mask,k in zip(SHIFTS,MASKS,ks):
            q=0
            while not get():
                q+=1
                if q>mask>>k:raise ValueError("Rice quotient")
            z=(q<<k)|sum(get()<<j for j in range(k))
            if z>mask:raise ValueError("Rice residual")
            p=predict((l>>shift)&mask,(u>>shift)&mask,(ul>>shift)&mask,mode)
            delta=-(z+1)//2 if z&1 else z//2
            v|=((p+delta)&mask)<<shift
        words.append(v)
    if total-bit>7 or any(get() for _ in range(total-bit)):raise ValueError("Rice padding")
    return struct.pack("<"+"H"*(count//2),*words[-count//2:])
