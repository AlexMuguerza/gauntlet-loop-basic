"""YAML-lite parser (subset suficiente para gauntlet.yaml)."""

import re

from .constants import GauntletError


def _strip_comment(line):
    q = None
    for j, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (j == 0 or line[j - 1].isspace()):
            return line[:j]
    return line


def _split_commas(s):
    parts, cur, q = [], "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            cur += ch
        elif ch == ",":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return parts


def _parse_scalar(s):
    s = s.strip()
    if not s:
        return ""
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        body = s[1:-1]
        if s[0] == '"':
            out = []
            i = 0
            while i < len(body):
                ch = body[i]
                if ch == "\\" and i + 1 < len(body):
                    n = body[i + 1]
                    if n == "n":
                        out.append("\n"); i += 2; continue
                    if n == "t":
                        out.append("\t"); i += 2; continue
                    out.append(n); i += 2; continue
                out.append(ch); i += 1
            return "".join(out)
        return body.replace("''", "'")
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(x) for x in _split_commas(inner)]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


class _Yaml:
    def __init__(self, text):
        self.lines = []
        for raw in text.split("\n"):
            line = _strip_comment(raw).rstrip()
            if line.strip():
                self.lines.append(line)
        self.i = 0

    def parse(self):
        if not self.lines:
            return {}
        return self._block(0, "map")

    @staticmethod
    def _indent(line):
        return len(line) - len(line.lstrip(" "))

    def _block(self, indent, kind):
        if kind == "seq":
            result = []
            while self.i < len(self.lines):
                line = self.lines[self.i]
                cur = self._indent(line)
                if cur < indent:
                    break
                if cur > indent:
                    raise GauntletError("indentación inválida en: %r" % line)
                if not line.strip().startswith("-"):
                    break
                self.i += 1
                result.append(self._seq_item(cur))
            return result

        result = {}
        while self.i < len(self.lines):
            line = self.lines[self.i]
            cur = self._indent(line)
            if cur < indent:
                break
            if cur > indent:
                raise GauntletError("indentación inválida en: %r" % line)
            if line.strip().startswith("-"):
                raise GauntletError("secuencia inesperada en mapa: %r" % line)
            key, sep, rest = line.strip().partition(":")
            key = key.strip()
            if not sep or not key:
                raise GauntletError("línea inválida: %r" % line)
            rest = rest.strip()
            self.i += 1
            if rest == "":
                nxt = None
                while self.i < len(self.lines) and not self.lines[self.i].strip():
                    self.i += 1
                if self.i < len(self.lines) and self._indent(self.lines[self.i]) > cur:
                    nind = self._indent(self.lines[self.i])
                    nkind = "seq" if self.lines[self.i].strip().startswith("-") else "map"
                    result[key] = self._block(nind, nkind)
                    continue
                result[key] = None
                continue
            if rest in (">", "|"):
                buf = []
                while self.i < len(self.lines):
                    l2 = self.lines[self.i]
                    if self._indent(l2) <= cur:
                        break
                    buf.append(l2.strip())
                    self.i += 1
                result[key] = "\n".join(buf) if rest == "|" else " ".join(buf)
                continue
            result[key] = _parse_scalar(rest)
        return result

    def _seq_item(self, indent):
        raw = self.lines[self.i - 1]
        content = raw.strip()[1:].strip()
        if not content:
            while self.i < len(self.lines) and not self.lines[self.i].strip():
                self.i += 1
            if self.i < len(self.lines) and self._indent(self.lines[self.i]) > indent:
                nind = self._indent(self.lines[self.i])
                return self._block(nind, "map" if not self.lines[self.i].strip().startswith("-") else "seq")
            return None
        m = re.match(r"^([^:\"'\[\]{}]+):\s*(.*)$", content)
        if not m:
            return _parse_scalar(content)
        d = {}
        key = m.group(1).strip()
        rest = m.group(2).strip()
        self._assign(d, key, rest, indent)
        while self.i < len(self.lines):
            l2 = self.lines[self.i]
            nind = self._indent(l2)
            if nind <= indent or l2.strip().startswith("-"):
                break
            k2, sep, r2 = l2.strip().partition(":")
            if not sep or not k2.strip():
                break
            self.i += 1
            self._assign(d, k2.strip(), r2.strip(), nind)
        return d

    def _assign(self, d, key, rest, key_indent):
        """Asigna un valor a una clave de un mapa dentro de una secuencia,
        soportando escalares plegados (> / |) y bloques anidados."""
        if rest in (">", "|"):
            buf = []
            while self.i < len(self.lines):
                l2 = self.lines[self.i]
                if self._indent(l2) <= key_indent:
                    break
                buf.append(l2.strip())
                self.i += 1
            d[key] = "\n".join(buf) if rest == "|" else " ".join(buf)
            return
        if rest == "":
            while self.i < len(self.lines) and not self.lines[self.i].strip():
                self.i += 1
            if self.i < len(self.lines) and self._indent(self.lines[self.i]) > key_indent:
                nind = self._indent(self.lines[self.i])
                nkind = "seq" if self.lines[self.i].strip().startswith("-") else "map"
                d[key] = self._block(nind, nkind)
                return
            d[key] = None
            return
        d[key] = _parse_scalar(rest)
