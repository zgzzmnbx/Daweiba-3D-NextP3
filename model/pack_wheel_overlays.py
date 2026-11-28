"""Package the paint-independent, occlusion-masked wheel pixels at their native resolution."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pack_orbit_native import encode, save

def pack(source,output,part):
    inputs=[]
    if part=='level':
        for i in range(180):
            if i%5: key,slot='dense',i
            else:
                slot=i//5
                key='base' if slot%3==0 or slot in (4,13) else 'detail'
            inputs.append((key,source/'level'/f'{i:03}.png',3,slot))
    else:
        for ring,row in enumerate((0,1,2,4,5,6)):
            for slot in range(12):
                key='elev-base' if slot%3==0 else 'elev-detail'
                inputs.append((key,source/'elevations'/f'{ring}-{slot:02}.png',row,slot))
    packs={}
    with ThreadPoolExecutor(max_workers=4) as workers:
        for key,record in workers.map(lambda item:(item[0],encode(*item[1:])),inputs):
            packs.setdefault(key,[]).append(record)
    for key,records in packs.items():
        save('wheel-cross-'+key,records,output)
        print(key,len(records),'wheel masks',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'cockpit/assets/orbit-hd')
    parser.add_argument('--part',choices=['level','elevations'])
    opt=parser.parse_args()
    opt.output.mkdir(parents=True,exist_ok=True)
    for part in ([opt.part] if opt.part else ['level','elevations']):pack(opt.source,opt.output,part)
