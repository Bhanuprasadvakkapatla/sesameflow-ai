"""Local-only reset; delete only the fixed default database inside this repo."""
from pathlib import Path
import sys
def main():
    root=Path(__file__).resolve().parents[1]
    default=root/'runtime'/'sesameflow.sqlite'
    old_default=root/'var'/'sesameflow.sqlite'
    if not sys.stdin.isatty() or input('Stop the server first. Type RESET to delete local synthetic demo databases: ')!='RESET':
        print('Reset cancelled'); return
    for db in (default,old_default):
        for suffix in ('','-wal','-shm'):
            p=Path(str(db)+suffix)
            if p.is_file() and p.resolve().is_relative_to(root): p.unlink(); print('Removed',p.relative_to(root))
    print('Start the app and load seed 42 again.')
if __name__=='__main__': main()
