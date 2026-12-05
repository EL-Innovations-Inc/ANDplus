"""Measure file lengths for the same named cells, parent links, attributes and rules."""
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

from cells import Store, encode


def seed(store):
    store.seed('Seed')
    for path,value in [('body/energy',8),('senses/food',1),('body/reserve',2)]:
        store.assign('Seed',path,value)
    store.assign('Seed','rules/ready',['and+',['ge',['read','body/energy'],6],['read','senses/food']],True)
    store.assign('Seed','rules/bud',['and+',['ge',['read','rules/ready'],2],['ge',['read','body/reserve'],1]],True)


def grow(store, depth, unique):
    seed(store)
    layer=['Seed']
    names=layer.copy()
    for _ in range(depth):
        layer=[kid for parent in layer for kid in store.bud(parent,'rules/bud')]
        names.extend(layer)
    for i,name in enumerate(names):
        if unique:
            store.assign(name,'body/energy',1000+i)
        elif i%10==2:
            store.assign(name,'body/energy',3)


def read_andplus(path):
    with closing(Store(path)) as store:
        return [[name,parent,store.tree(name)] for name,parent in
                store.db.execute('SELECT name,parent FROM cell ORDER BY name')]


def sql_snapshot(path, rows, typed):
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        if typed:
            db.execute('CREATE TABLE rules(id INTEGER PRIMARY KEY, body TEXT NOT NULL UNIQUE)')
            db.execute('CREATE TABLE cell(name TEXT PRIMARY KEY,parent TEXT REFERENCES cell(name),energy INTEGER NOT NULL,reserve INTEGER NOT NULL,food INTEGER NOT NULL,rules INTEGER NOT NULL REFERENCES rules(id))')
        else:
            db.execute('CREATE TABLE cell(name TEXT PRIMARY KEY,parent TEXT REFERENCES cell(name),body TEXT NOT NULL)')
        db.execute('CREATE INDEX family ON cell(parent)')
        rule_ids={}
        for name,parent,tree in rows:
            if typed:
                rules=encode(tree['rules'])
                if rules not in rule_ids:
                    rule_ids[rules]=db.execute('INSERT INTO rules(body) VALUES(?)',(rules,)).lastrowid
                db.execute('INSERT INTO cell VALUES(?,?,?,?,?,?)',(name,parent,tree['body']['energy'],tree['body']['reserve'],tree['senses']['food'],rule_ids[rules]))
            else:
                db.execute('INSERT INTO cell VALUES(?,?,?)',(name,parent,encode(tree)))
        db.commit()
    with closing(sqlite3.connect(path)) as db:
        if not typed:
            return [[name,parent,json.loads(body)] for name,parent,body in db.execute('SELECT * FROM cell ORDER BY name')]
        readback=[]
        for name,parent,energy,reserve,food,rules in db.execute('SELECT name,parent,energy,reserve,food,body FROM cell JOIN rules ON cell.rules=rules.id ORDER BY name'):
            readback.append([name,parent,{'body':{'energy':energy,'reserve':reserve},'senses':{'food':food},'rules':json.loads(rules)}])
        return readback


def size(path):
    return path.stat().st_size


def zipped(src, dst):
    dst.write_bytes(gzip.compress(src.read_bytes(),compresslevel=9,mtime=0))


def measure(folder,depth,unique):
    folder.mkdir()
    a,full,typed,snap=[folder/n for n in ('andplus.db','per-cell.db','typed.db','snapshot.json')]
    with closing(Store(a)) as s:
        grow(s,depth,unique)
        nodes=s.db.execute('SELECT COUNT(*) FROM node').fetchone()[0]
        page_size=s.db.execute('PRAGMA page_size').fetchone()[0]
    original=read_andplus(a)
    assert sql_snapshot(full,original,False)==original
    assert sql_snapshot(typed,original,True)==original
    snap.write_bytes(encode(original).encode())
    zipped(snap,folder/'flat.gz')
    assert json.loads(gzip.decompress((folder/'flat.gz').read_bytes()))==original
    # Also try a conventional dictionary-encoded snapshot. Store identical attribute trees once.
    bank=[]; ids={};cells=[]
    for name,parent,tree in original:
        key=encode(tree)
        if key not in ids:
            ids[key]=len(bank);bank.append(tree)
        cells.append([name,parent,ids[key]])
    dictionary=folder/'shared.gz'
    dictionary.write_bytes(gzip.compress(encode([bank,cells]).encode(),compresslevel=9,mtime=0))
    trees,entries=json.loads(gzip.decompress(dictionary.read_bytes()))
    assert [[n,p,trees[i]] for n,p,i in entries]==original
    # Fixed-schema archive: three scalar columns per cell and one shared rule dictionary.
    shared_rules=[]; rule_index={}; scalar_rows=[]
    for name,parent,tree in original:
        key=encode(tree['rules'])
        if key not in rule_index:
            rule_index[key]=len(shared_rules);shared_rules.append(tree['rules'])
        scalar_rows.append([name,parent,tree['body']['energy'],tree['body']['reserve'],tree['senses']['food'],rule_index[key]])
    compact=folder/'columns.gz'
    compact.write_bytes(gzip.compress(encode([shared_rules,scalar_rows]).encode(),compresslevel=9,mtime=0))
    rule_bank,values=json.loads(gzip.decompress(compact.read_bytes()))
    assert [[n,p,{'body':{'energy':e,'reserve':r},'senses':{'food':f},'rules':rule_bank[i]}]
            for n,p,e,r,f,i in values]==original
    zipped(a,folder/'andplus.gz')
    assert gzip.decompress((folder/'andplus.gz').read_bytes())==a.read_bytes()
    return dict(cells=len(original),pattern='unique energy' if unique else 'mostly inherited',distinct_trees=len(bank),
                andplus_db=size(a),per_cell_json_db=size(full),shared_rules_typed_db=size(typed),
                flat_json=size(snap),flat_json_gzip=size(folder/'flat.gz'),dictionary_gzip=size(dictionary),typed_gzip=size(compact),
                andplus_db_gzip=size(folder/'andplus.gz'),andplus_nodes=nodes,sqlite_page_size=page_size,
                state_sha256=hashlib.sha256(snap.read_bytes()).hexdigest())


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        records=[measure(root/str(i),depth,unique) for i,(depth,unique) in enumerate([(1,False),(6,False),(6,True)])]
    print(json.dumps({'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,'measurements':records},indent=2))


if __name__=='__main__':
    main()
