"""Lossless RGB565 spatial predictor + Rice coding, matching MeowArtRice.h."""
from array import array
from itertools import accumulate, islice
import struct

def predict(l,u,ul,mode):
    if mode==0:return l
    if mode==1:return u
    return max(min(l,u),min(max(l,u),l+u-ul))

SHIFTS=(11,5,0)
MASKS=(31,63,31)

# Exact Rice quotient costs at 16-pixel boundaries. Computing sums in
# advance lets the planner search packet lengths without encoding each one.
STEP = 16
QUOTIENT = tuple(bytes(z >> k for z in range(256)) for k in range(6))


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
        self.prefix = None

    def _parameters(self, a, b):
        best = None
        aligned = a % STEP == b % STEP == 0
        if aligned and self.prefix is None:
            # Each table starts at zero and stores one cumulative sum per STEP.
            self.prefix = [
                [[array("I", islice(accumulate(plane.translate(table), initial=0), 0, None, STEP))
                  for table in QUOTIENT] for plane in planes] for planes in self.planes
            ]
        size = b - a
        for mode, planes in enumerate(self.planes):
            ks = []
            cost = 0
            for c, plane in enumerate(planes):
                if aligned:
                    totals = self.prefix[mode][c]
                    costs = [t[b // STEP] - t[a // STEP] + size * (k + 1)
                             for k, t in enumerate(totals)]
                else:
                    segment = plane[a:b]
                    costs = [sum(segment.translate(t)) + size * (k + 1)
                             for k, t in enumerate(QUOTIENT)]
                bits = min(costs)
                ks.append(costs.index(bits))
                cost += bits
            encoded = 2 + (cost + 7) // 8
            if best is None or encoded < best[0]:
                best = (encoded, mode, ks)
        return best

    def fit_count(self, offset, limit=510):
        """Largest aligned lossless block fitting one firmware packet."""
        if offset < 0 or offset % 2 or offset >= len(self.planes[0][0]) * 2:
            return 0
        start = offset // 2
        hi = min(1280, len(self.planes[0][0]) - start) // STEP
        lo = 0
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self._parameters(start, start + mid * STEP)[0] <= limit:
                lo = mid
            else:
                hi = mid - 1
        return lo * STEP * 2

    def encode(self,offset,count,limit=510):
        if offset<0 or offset%2 or count%2 or count<=0:return None
        a=offset//2;b=a+count//2
        if b>len(self.planes[0][0]):return None
        size,mode,ks=self._parameters(a,b)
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

