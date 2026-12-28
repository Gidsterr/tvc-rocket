"""Tiny S-expression reader/writer for KiCad files."""

BS = chr(92)  # backslash


class Q(str):
    """A quoted string atom."""
    pass


def parse(text):
    i, n = 0, len(text)
    stack = [[]]
    while i < n:
        c = text[i]
        if c == '(':
            stack.append([])
            i += 1
        elif c == ')':
            done = stack.pop()
            stack[-1].append(done)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while text[j] != '"':
                if text[j] == BS:
                    buf.append(text[j:j + 2])
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            stack[-1].append(Q(''.join(buf)))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in '()':
                j += 1
            stack[-1].append(text[i:j])
            i = j
    return stack[0][0]


def dumps(x, ind=0):
    if isinstance(x, Q):
        return '"' + x + '"'
    if not isinstance(x, list):
        return str(x)
    if all(not isinstance(e, list) for e in x):
        return '(' + ' '.join(dumps(e) for e in x) + ')'
    pad = '\t' * (ind + 1)
    head = []
    k = 0
    while k < len(x) and not isinstance(x[k], list):
        head.append(dumps(x[k]))
        k += 1
    out = '(' + ' '.join(head)
    for e in x[k:]:
        out += '\n' + pad + dumps(e, ind + 1)
    out += '\n' + '\t' * ind + ')'
    return out


def find(x, key):
    for e in x:
        if isinstance(e, list) and e and e[0] == key:
            return e
    return None


def findall(x, key):
    return [e for e in x if isinstance(e, list) and e and e[0] == key]
