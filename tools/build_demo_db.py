"""Create a clean hand-in database. Never overwrites an existing file."""
import argparse
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from backend import database, reporting

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',type=Path,default=ROOT/'data'/'demo.sqlite3'); args=parser.parse_args()
    if args.output.exists(): parser.error('Output already exists; choose a new --output file.')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with patch.object(database,'DB_PATH',args.output):
        database.initialize()
        with closing(database.connect()) as db, db:
            reporting.history(db,0)
            assert db.execute('SELECT COUNT(*) FROM accounts').fetchone()[0]==0
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            args.output.with_suffix('.sql').write_text('\n'.join(db.iterdump())+'\n',encoding='utf-8')
    print(args.output)

if __name__=='__main__': main()
