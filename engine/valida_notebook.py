#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
valida_notebook.py [render_colab.ipynb]
Teste ESTATICO do notebook (sem executar / sem renderizar):
  - JSON valido com nbformat 4
  - cada celula de codigo compila (py_compile)
  - todo comando '!' usa variaveis ja definidas nas celulas/linhas anteriores
Sai com codigo != 0 se algo falhar.
"""
import json, re, sys, os


def strip_magics(src):
    out = []
    for ln in src.splitlines():
        s = ln.lstrip()
        is_magic = re.match(r'^![A-Za-z]', s) or re.match(r'^%%?[A-Za-z]', s)
        if is_magic:
            indent = ln[:len(ln) - len(s)]
            out.append(indent + 'pass  # magic ' + s[:60])
        else:
            out.append(ln)
    return '\n'.join(out)


def add_import_names(line, acc):
    s = line.strip()
    m = re.match(r'import\s+(.+)$', s)
    if m:
        for p in m.group(1).split(','):
            p = p.strip()
            if ' as ' in p: p = p.split(' as ')[-1].strip()
            if p and (p[0].isalpha() or p[0] == '_'): acc.add(p.split('.')[0])
        return
    m = re.match(r'from\s+([\w\.]+)\s+import\s+(.+)$', s)
    if m:
        acc.add(m.group(1).split('.')[0])
        if m.group(2).strip() != '*':
            for p in m.group(2).split(','):
                p = p.strip()
                if ' as ' in p: p = p.split(' as ')[-1].strip()
                if p and (p[0].isalpha() or p[0] == '_'): acc.add(p.split('.')[0])


def add_line_names(line, acc):
    s = line.strip()
    add_import_names(s, acc)
    for m in re.finditer(r'^\s*([A-Za-z_]\w*)\s*(?::[^=\n]+)?=(?!=)', line):
        acc.add(m.group(1))
    for m in re.finditer(r'^\s*for\s+([A-Za-z_]\w*)(?:\s*,\s*([A-Za-z_]\w*))?\s+in\s', line):
        acc.add(m.group(1))
        if m.group(2): acc.add(m.group(2))
    for m in re.finditer(r'^\s*def\s+([A-Za-z_]\w*)', line):
        acc.add(m.group(1))
    for m in re.finditer(r'^\s*class\s+([A-Za-z_]\w*)', line):
        acc.add(m.group(1))
    for m in re.finditer(r'\bwith\s+.*\bas\s+([A-Za-z_]\w*)', line):
        acc.add(m.group(1))


def shell_vars(line):
    return set(re.findall(r'\{([A-Za-z_]\w*)\}', line)) | set(re.findall(r'\$([A-Za-z_]\w*)', line))


def main():
    p = sys.argv[1] if len(sys.argv) > 1 else 'render_colab.ipynb'
    try:
        nb = json.load(open(p, encoding='utf-8'))
    except Exception as e:
        print('FALHA: JSON invalido:', e); return 1
    errs = []
    if nb.get('nbformat') != 4:
        errs.append('nbformat != 4')
    cells = nb.get('cells', [])
    print('arquivo :', p)
    print('celulas :', len(cells))
    defined = set()
    ncode = 0
    for ci, c in enumerate(cells, 1):
        src = ''.join(c.get('source', []))
        if c.get('cell_type') != 'code':
            continue
        ncode += 1
        try:
            compile(strip_magics(src), '<cell%d>' % ci, 'exec')
            print('  cell %-2d compila OK' % ci)
        except SyntaxError as e:
            errs.append('cell %d: SyntaxError: %s (linha %s)' % (ci, e.msg, e.lineno))
            print('  cell %-2d SYNTAX ERROR: %s' % (ci, e.msg))
        for line in src.splitlines():
            s = line.strip()
            if re.match(r'^![A-Za-z]', s):
                for v in shell_vars(s):
                    if v not in defined:
                        errs.append('cell %d: comando ! usa %r antes de definir: %s' % (ci, v, s[:90]))
            add_line_names(line, defined)
    print('celulas de codigo:', ncode)
    print('variaveis conhecidas:', len(defined))
    if errs:
        print('---- FALHAS ----')
        for e in errs: print('  ', e)
        print('NOTEBOOK: FALHA')
        return 1
    print('NOTEBOOK: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
