#!/usr/bin/env python3
"""An SSD-backed attribute tree per cell. Run with --help for the CLI."""
import argparse
from contextlib import closing, contextmanager
import json
import sqlite3
from pathlib import Path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parts(path):
    keys = path.split('/')
    if not all(keys) or len(keys) > 64:
        raise ValueError('Use a slash-separated path with 1 to 64 nonempty names.')
    return keys


class Store:
    def __init__(self, file):
        self.db = sqlite3.connect(file, timeout=10, isolation_level=None)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS node (
                id INTEGER PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL, UNIQUE(kind,body));
            CREATE TABLE IF NOT EXISTS cell (
                name TEXT PRIMARY KEY, parent TEXT REFERENCES cell(name),
                root INTEGER NOT NULL REFERENCES node(id));
            CREATE INDEX IF NOT EXISTS family ON cell(parent);
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def write(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def intern(self, kind, body):
        key = (kind, encode(body))
        self.db.execute('INSERT OR IGNORE INTO node(kind,body) VALUES(?,?)', key)
        return self.db.execute('SELECT id FROM node WHERE kind=? AND body=?', key).fetchone()[0]

    def node(self, ident):
        kind, body = self.db.execute('SELECT kind,body FROM node WHERE id=?', (ident,)).fetchone()
        return kind, json.loads(body)

    def root(self, cell):
        row = self.db.execute('SELECT root FROM cell WHERE name=?', (cell,)).fetchone()
        if row is None:
            raise ValueError(f'Unknown cell {cell!r}.')
        return row[0]

    def lookup(self, root, path):
        node = root
        for key in parts(path):
            kind, branch = self.node(node)
            if kind != 'branch' or key not in branch:
                raise ValueError(f'Unknown attribute {path!r}.')
            node = branch[key]
        return node

    def replace(self, root, keys, leaf):
        kind, branch = self.node(root)
        if kind != 'branch':
            raise ValueError('A scalar or rule cannot also contain named children.')
        key = keys[0]
        if len(keys) == 1:
            branch[key] = leaf
        else:
            child = branch.get(key)
            if child is None:
                child = self.intern('branch', {})
            branch[key] = self.replace(child, keys[1:], leaf)
        return self.intern('branch', branch)

    def assign(self, cell, path, value, rule=False):
        if rule:
            validate(value)
        elif not isinstance(value, (int, float, str, bool, type(None))):
            raise ValueError('Use a JSON scalar, or use rule for an expression.')
        with self.write():
            leaf = self.intern('rule' if rule else 'value', value)
            root = self.replace(self.root(cell), parts(path), leaf)
            self.db.execute('UPDATE cell SET root=? WHERE name=?', (root, cell))

    def seed(self, name):
        with self.write():
            root = self.intern('branch', {})
            self.db.execute('INSERT INTO cell VALUES(?,NULL,?)', (name, root))

    def evaluate(self, cell, path):
        return self.evaluate_root(self.root(cell), path)

    def evaluate_root(self, root, path):
        active = set()
        def attr(p):
            if p in active or len(active) >= 64:
                raise ValueError('Cyclic or excessively deep rule reference at '+p)
            kind, val = self.node(self.lookup(root,p))
            if kind == 'value':
                return val
            if kind != 'rule':
                raise ValueError('Select a value or a rule, not a branch.')
            active.add(p)
            try:
                return expr(val)
            finally:
                active.remove(p)

        def expr(e):
            if type(e) is int:
                return e
            if e[0] == 'read':
                return attr(e[1])
            a,b = expr(e[1]),expr(e[2])
            if e[0] == 'ge':
                if type(a) not in (float,int) or type(b) not in (float,int):
                    raise ValueError('ge requires numbers.')
                return 1 if a>=b else -1
            if type(a) is not int or type(b) is not int or a not in (-1,1) or b not in (-1,1):
                raise ValueError('and+ takes two signs. Use ge to turn a numeric result into a sign.')
            return 2 if a==b==1 else 1 if a==b==-1 else 0
        return attr(path)

    def bud(self, cell, gate=None):
        with self.write():
            root = self.root(cell)
            if gate and self.evaluate_root(root,gate)!=2:
                return []
            if self.db.execute('SELECT 1 FROM cell WHERE parent=? LIMIT 1',(cell,)).fetchone():
                raise ValueError(f'{cell} has already budded.')
            kids = [cell+'.'+role for role in 'abc']
            self.db.executemany('INSERT INTO cell VALUES(?,?,?)',[(kid,cell,root) for kid in kids])
            return kids

    def tree(self, cell):
        def expand(ident):
            kind, data = self.node(ident)
            if kind=='branch':
                return {k:expand(v) for k,v in data.items()}
            return {'expression':data} if kind=='rule' else data
        return expand(self.root(cell))


def validate(e, depth=0):
    if depth>32:
        raise ValueError('Expression depth exceeds 32.')
    if type(e) is int:
        return
    if not isinstance(e,list) or not e:
        raise ValueError('Expected an integer, read, ge, or and+ expression.')
    if len(e)==2 and e[0]=='read' and isinstance(e[1],str):
        parts(e[1])
        return
    if len(e)==3 and e[0] in ('ge','and+'):
        validate(e[1],depth+1)
        validate(e[2],depth+1)
        return
    raise ValueError('Unknown expression: '+repr(e))


def demo(s):
    # A gate combines two internal attribute branches, then checks the cell's reserve.
    s.seed('Seed')
    for path,v in [('body/energy',8),('senses/food',1),('body/reserve',2)]:
        s.assign('Seed',path,v)
    s.assign('Seed','rules/ready',['and+',['ge',['read','body/energy'],6],['read','senses/food']],True)
    gate = ['and+',['ge',['read','rules/ready'],2],['ge',['read','body/reserve'],1]]
    s.assign('Seed','rules/bud',gate,True)
    kids = s.bud('Seed','rules/bud')
    print('Born together:',', '.join(kids))
    s.assign('Seed.b','body/energy',3)
    for cell in ['Seed',*kids]:
        print(f"{cell:7s}  root={s.root(cell):2d}  energy={s.evaluate(cell,'body/energy')}  bud={s.evaluate(cell,'rules/bud')}")
    print('Cells:',s.db.execute('SELECT count(*) FROM cell').fetchone()[0],
          '| distinct current roots:',s.db.execute('SELECT count(DISTINCT root) FROM cell').fetchone()[0])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path)
    commands = p.add_subparsers(dest='cmd',required=True)
    commands.add_parser('demo',help='Create and evaluate the example family')
    for cmd in ['seed','tree','bud','get','set','rule']:
        sub = commands.add_parser(cmd)
        sub.add_argument('cell')
        if cmd in ('get','set','rule'):
            sub.add_argument('path')
        if cmd in ('set','rule'):
            sub.add_argument('json_value')
        if cmd=='bud':
            sub.add_argument('--when',help='Require the selected rule to return 2')
    a = p.parse_args()
    try:
        with closing(Store(a.database)) as s:
            if a.cmd=='demo':demo(s)
            elif a.cmd=='seed':s.seed(a.cell)
            elif a.cmd=='tree':print(json.dumps(s.tree(a.cell),indent=2))
            elif a.cmd=='get':print(encode(s.evaluate(a.cell,a.path)))
            elif a.cmd=='bud':print(encode(s.bud(a.cell,a.when)))
            else:s.assign(a.cell,a.path,json.loads(a.json_value),a.cmd=='rule')
    except (ValueError,sqlite3.Error,OSError) as e:
        p.exit(1,str(e)+'\n')


if __name__=='__main__':
    main()
