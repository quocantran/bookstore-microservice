import ast, glob, os
base = r'd:\Workspace\Python\bookstore\bookstore-microservice'
ok = err = 0
for f in glob.glob(os.path.join(base,'**','settings.py'),recursive=True):
    try:
        ast.parse(open(f,encoding='utf-8').read())
        ok += 1
    except SyntaxError as e:
        print(f'ERR: {f}  line {e.lineno}: {e.msg}')
        err += 1
print(f'\nValid: {ok}, Errors: {err}')
