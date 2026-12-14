"""Audit top-gear drive states. Prints derived values, never writes game data."""
import os
from pathlib import Path
from struct import unpack_from
from .model import Drive, Setup, engine, rpm, thrust


def records():
    root = Path(os.environ.get("STUNTS_ASSET_DIR", Path(__file__).resolve().parents[3]/"assets"))
    for path in sorted(root.glob('CAR*.RES')):
        raw = path.read_bytes()
        n, = unpack_from('<H', raw, 4)
        ids = [raw[6+4*i:10+4*i] for i in range(n)]
        off, = unpack_from('<I', raw, 6+4*n+4*ids.index(b'simd'))
        pos = 6+8*n+off
        data = raw[pos:pos+0x308]
        if len(data) != 0x308:
            raise ValueError(path)
        yield path.stem, data


def top(spec, v):
    g = len(spec.ratios)-1
    r = spec.ratios[g]
    return Drive(v, v, rpm(0,v,r,False,spec.idle), g, r, spec.knobs[g])


def audit():
    print('car hz mass capRPM capNet capDelta capNext firstNegative nextMPH minStableCapMPH')
    for name, data in records():
        p = Setup.from_simd(data)
        cap = top(p,62720)
        def net(d):
            if d.rpm <= p.red:
                return ((d.ratio >> 8)*p.curve[d.rpm >> 7] >> 4) - (p.drag*(d.speed >> 10)**2 >> 9)
        for hz in (10,20):
            def tick(d):
                return engine(d,p,hz,1,2,2)
            n = net(cap)
            first = next((v for v in range(50,246) if (net(top(p,v*256)) or 0) < 0), None)
            stable = None
            for v in range(245,49,-1):
                d = top(p,v*256)
                if tick(d).speed != 62720:
                    break
                stable = v
            print(name,hz,p.mass,cap.rpm,n,thrust(n,p.mass) if n is not None else '-',
                  tick(cap).speed/256,first,tick(top(p,first*256)).speed/256 if first else '-',stable)


def traces():
    for name, data in records():
        p = Setup.from_simd(data)
        for start, air in {'CARPMIN': [(220,0),(213,6)], 'CARFGTO': [(224,0),(225,0)],
                           'CARVETT': [(245,0)], 'CARANSX': [(180,0)]}.get(name, []):
            d = top(p,256*start)
            print(name, start, 'air ticks', air, 'engine/road Q8')
            for i in range(air+6):
                d = engine(d,p,20,1,i >= air,i >= air)
                print(d.speed,d.road,end=' | ')
            print()


if __name__ == '__main__':
    audit()
    traces()
