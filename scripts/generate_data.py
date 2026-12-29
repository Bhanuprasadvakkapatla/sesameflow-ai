#!/usr/bin/env python3
"""Generate CSV inputs and isolated labels with reproducible hashes."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.domain import FIELDS,TAXONOMY,LANGUAGES,LEVELS,AS_OF,GENERATOR_VERSION,generate_with_truth

def write(root:Path,seed:int,scale:int=1):
    root.mkdir(parents=True,exist_ok=True)
    data,truth=generate_with_truth(seed,scale)
    for table,rows in data.items():
        with (root/f"{table}.csv").open("w",encoding="utf-8",newline="") as handle:
            writer=csv.DictWriter(handle,fieldnames=FIELDS[table],lineterminator="\n");writer.writeheader()
            for row in rows:
                writer.writerow({k:json.dumps(v,ensure_ascii=False,separators=(",",":")) if isinstance(v,(list,bool)) else v for k,v in row.items()})
    def dump(path,obj):
        path.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False)+"\n",encoding="utf-8")
    dump(root/"taxonomy.json",{"categories":TAXONOMY,"languages":sorted(LANGUAGES),"levels":sorted(LEVELS)})
    # Labels remain in a separate directory and are never loaded as analytical inputs.
    label_root=root.parent/"truth"; label_root.mkdir(exist_ok=True)
    dump(label_root/f"{root.name}.json",truth)
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.iterdir()) if p.name!="manifest.json" and p.is_file()}
    dump(root/"manifest.json",{"generator_version":GENERATOR_VERSION,"seed":seed,"scale":scale,"as_of":AS_OF,"row_counts":{k:len(v) for k,v in data.items()},"sha256":files,"truth_sha256":hashlib.sha256((label_root/f"{root.name}.json").read_bytes()).hexdigest()})
    return files

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,default=42);parser.add_argument("--scale",type=int,default=1)
    parser.add_argument("--out",type=Path,default=Path("data/seed"));args=parser.parse_args()
    write(args.out,args.seed,args.scale)
    print(args.out)
