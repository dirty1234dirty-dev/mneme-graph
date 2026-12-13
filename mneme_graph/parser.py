"""Lightweight structural parsers. Python uses ast; other languages use safe heuristics."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from .config import MAX_CODE_CHARS, TEXT_SUFFIXES, detect_language
from .models import ParsedCall, ParsedFile, ParsedImport, ParsedSymbol

NOISE_CALLS = {
    "a", "add", "all", "any", "append", "apply", "assert", "bool", "byte", "bytes",
    "call", "capitalize", "close", "commit", "connect", "copy", "count", "decode", "new",
    "delete", "dict", "dir", "encode", "enumerate", "eval", "execute", "exists",
    "extend", "fetch", "fetchall", "fetchone", "filter", "find", "float", "format",
    "get", "getattr", "glob", "hasattr", "index", "input", "insert", "int", "is_dir",
    "is_file", "items", "iter", "join", "keys", "len", "list", "load", "loads", "log",
    "lower", "map", "max", "min", "mkdir", "open", "parse", "path", "pop", "print",
    "put", "query", "raise", "read", "read_text", "replace", "resolve", "reverse",
    "run", "set", "setattr", "sort", "split", "splitlines", "startswith", "stat",
    "str", "strip", "sum", "super", "tuple", "type", "update", "upper", "values",
    "write", "write_text", "zip",
}

RESERVED = {
    "if", "for", "while", "switch", "catch", "function", "return", "with", "else",
    "do", "try", "finally", "class", "await", "yield", "typeof", "delete",
    "constructor", "sizeof", "case", "throw", "import", "export", "default", "async",
    "static", "public", "private", "protected", "const", "let", "var",
}

CLASS_PATTERNS = {
    "go": [r"(?m)^type\s+([A-Za-z_]\w*)\s+(?:struct|interface)\b"],
    "rust": [r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union)\s+([A-Za-z_]\w*)"],
    "java": [r"(?m)^\s*(?:(?:public|private|protected|static|final|abstract|sealed|non-sealed)\s+)*(?:class|interface|enum|record)\s+([A-Za-z_]\w*)"],
    "kotlin": [r"(?m)^\s*(?:(?:public|private|protected|internal|open|sealed|abstract|data|enum|annotation)\s+)*(?:class|interface|object)\s+([A-Za-z_]\w*)"],
    "csharp": [r"(?m)^\s*(?:(?:public|private|protected|internal|static|sealed|abstract|partial)\s+)*(?:class|interface|struct|enum|record)\s+([A-Za-z_]\w*)"],
    "c": [r"(?m)^\s*(?:typedef\s+)?(?:struct|union|enum)\s+([A-Za-z_]\w*)\s*\{"],
    "cpp": [r"(?m)^\s*(?:template\s*<[^>]*>\s*)?(?:class|struct|union|enum)\s+([A-Za-z_]\w*)"],
    "swift": [r"(?m)^\s*(?:(?:public|private|internal|open|final)\s+)*(?:class|struct|enum|protocol|extension)\s+([A-Za-z_]\w*)"],
    "dart": [r"(?m)^\s*(?:abstract\s+|base\s+|final\s+|sealed\s+)?(?:class|mixin|enum|extension)\s+([A-Za-z_]\w*)"],
    "javascript": [r"(?m)^\s*(?:export\s+)?(?:default\s+)?class\s+([A-Za-z_$][\w$]*)"],
    "typescript": [r"(?m)^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"],
}

FUNCTION_PATTERNS = {
    "go": [r"(?m)^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\("],
    "rust": [r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:const\s+)?(?:unsafe\s+)?(?:extern\s+\"[^\"]+\"\s+)?fn\s+([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\("],
    "java": [r"(?m)^\s*(?:(?:public|private|protected|static|final|abstract|synchronized|native|default|strictfp)\s+)+[\w<>\[\],.?]+\s+([A-Za-z_]\w*)\s*\("],
    "kotlin": [r"(?m)^\s*(?:(?:public|private|protected|internal|open|override|suspend|inline|operator|tailrec)\s+)*fun\s+(?:<[^>]*>\s*)?([A-Za-z_]\w*)\s*\("],
    "csharp": [r"(?m)^\s*(?:(?:public|private|protected|internal|static|virtual|override|async|sealed|partial|extern|unsafe|new)\s+)+[\w<>\[\],.?]+\s+([A-Za-z_]\w*)\s*\("],
    "c": [r"(?m)^\s*(?:static\s+|inline\s+|extern\s+)*[\w:*&<>]+\s+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{"],
    "cpp": [r"(?m)^\s*(?:static\s+|inline\s+|virtual\s+|explicit\s+|constexpr\s+|extern\s+)*[\w:*&<>]+\s+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?\{"],
    "swift": [r"(?m)^\s*(?:(?:public|private|internal|open|static|class|override|mutating|nonmutating|async)\s+)*func\s+([A-Za-z_]\w*)\s*\("],
    "dart": [r"(?m)^\s*(?:(?:static|async|Future|void|String|int|double|bool|dynamic)\s+)*([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:async\s*)?\{"],
    "ruby": [r"(?m)^\s*def\s+(?:self\.)?([A-Za-z_]\w*[!?=]?)"],
    "php": [r"(?m)^\s*(?:(?:public|private|protected|static|final|abstract)\s+)*function\s+([A-Za-z_]\w*)\s*\("],
    "lua": [r"(?m)^\s*(?:local\s+)?function\s+([A-Za-z_][\w.:]*)\s*\("],
    "elixir": [r"(?m)^\s*defp?\s+([A-Za-z_]\w*[!?]?)\s*\("],
    "shell": [r"(?m)^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{"],
    "scala": [r"(?m)^\s*(?:(?:private|protected|override|final|implicit)\s+)*def\s+([A-Za-z_]\w*)"],
}

IMPORT_PATTERNS = {
    "go": [r"import\s+(?:\(\s*([\s\S]*?)\s*\)|\"([^\"]+)\")"],
    "rust": [r"(?m)^\s*(?:pub\s+)?use\s+([^;]+);"],
    "java": [r"(?m)^\s*import\s+(?:static\s+)?([\w.*]+)\s*;"],
    "kotlin": [r"(?m)^\s*import\s+([\w.*]+)"],
    "csharp": [r"(?m)^\s*using\s+([\w.]+)\s*;"],
    "python": [],
    "javascript": [
        r"import\s+(?:[^'\"]+?\s+from\s+)?['\"]([^'\"]+)['\"]",
        r"export\s+[^'\"]*?\s+from\s+['\"]([^'\"]+)['\"]",
        r"require\(\s*['\"]([^'\"]+)['\"]\s*\)",
    ],
    "typescript": [
        r"import\s+(?:[^'\"]+?\s+from\s+)?['\"]([^'\"]+)['\"]",
        r"export\s+[^'\"]*?\s+from\s+['\"]([^'\"]+)['\"]",
        r"require\(\s*['\"]([^'\"]+)['\"]\s*\)",
    ],
    "php": [r"(?:require|include)(?:_once)?\s*\(?\s*['\"]([^'\"]+)['\"]"],
    "swift": [r"(?m)^\s*import\s+([\w.]+)"],
    "dart": [r"(?m)^\s*import\s+['\"]([^'\"]+)['\"]"],
    "elixir": [r"(?m)^\s*(?:alias|import|use)\s+([\w.]+)"],
    "c": [r"(?m)^\s*#\s*include\s+[<\"]([^>\"]+)[>\"]"],
    "cpp": [r"(?m)^\s*#\s*include\s+[<\"]([^>\"]+)[>\"]"],
}


def parse_file(path: Path, rel_path: str) -> ParsedFile:
    lang = detect_language(path) or "text"
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        source = ""
    if lang == "python":
        parsed = _parse_python(source)
    elif lang in {"javascript", "typescript"}:
        parsed = _parse_js(source, lang)
    elif path.suffix.lower() in TEXT_SUFFIXES or lang == "text":
        parsed = _parse_text(source, path.suffix.lower())
    else:
        parsed = _parse_c_like(source, lang)
    parsed.path = rel_path
    parsed.lang = lang
    return parsed


# --------------------------------------------------------------------- Python
def _parse_python(source: str) -> ParsedFile:
    result = ParsedFile(path="", lang="python")
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _parse_c_like(source, "python")
    lines = source.splitlines()

    def signature(node: ast.AST) -> str:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            try:
                args = ast.unparse(node.args)
            except Exception:
                args = "..."
            return f"{prefix} {node.name}({args})"[:240]
        if isinstance(node, ast.ClassDef):
            bases = []
            for base in node.bases:
                try:
                    bases.append(ast.unparse(base))
                except Exception:
                    pass
            return ("class " + node.name + ("(" + ", ".join(bases) + ")" if bases else ""))[:240]
        return ""

    def add(node: ast.AST, qualname: str) -> None:
        start = int(getattr(node, "lineno", 1))
        end = int(getattr(node, "end_lineno", start))
        name = getattr(node, "name", qualname.split(".")[-1])
        if isinstance(node, ast.ClassDef):
            kind = "class"
        elif qualname.count(".") >= 1:
            kind = "method"
        else:
            kind = "function"
        doc = ast.get_docstring(node, clean=True) or ""
        code = "\n".join(lines[start - 1:end])[:MAX_CODE_CHARS]
        result.symbols.append(
            ParsedSymbol(
                name=name,
                qualname=qualname,
                kind=kind,
                start_line=start,
                end_line=end,
                signature=signature(node),
                doc=doc[:800],
                code=code,
                is_public=not name.startswith("_"),
            )
        )
        for child in getattr(node, "body", []):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                add(child, f"{qualname}.{child.name}")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for sub in ast.walk(node):
                if not isinstance(sub, ast.Call):
                    continue
                target = _py_call_name(sub.func)
                if target and target not in NOISE_CALLS and not target.startswith("_"):
                    result.calls.append(
                        ParsedCall(source_qualname=qualname, target=target, line=int(getattr(sub, "lineno", start)))
                    )

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            add(node, node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                result.imports.append(ParsedImport(target=alias.name, line=int(node.lineno)))
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                result.imports.append(ParsedImport(target=node.module, line=int(node.lineno)))

    # Imports nested inside functions are still project dependencies.
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                result.imports.append(ParsedImport(target=alias.name, line=int(node.lineno)))
        elif isinstance(node, ast.ImportFrom) and node.module:
            result.imports.append(ParsedImport(target=node.module, line=int(node.lineno)))

    return _dedupe(result)


def _py_call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


# ---------------------------------------------------------------- JavaScript
def _parse_js(source: str, lang: str) -> ParsedFile:
    result = ParsedFile(path="", lang=lang)
    masked = _mask_code(source)
    class_spans: list[tuple[int, int, str, int]] = []

    for pattern in CLASS_PATTERNS.get(lang, []):
        for match in re.finditer(pattern, masked):
            name = match.group(1)
            block = _body_block(masked, match.end())
            end = block[1] if block else _line_end(source, match.start())
            qual = name
            _add_span(result, source, masked, name, qual, "class", match.start(), end)
            if block:
                class_spans.append((block[0], block[1], qual, match.start()))
                _add_js_methods(result, source, masked, block[0], block[1], qual)

    for match in re.finditer(
        r"(?m)^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(",
        masked,
    ):
        name = match.group(1)
        block = _body_block(masked, match.end())
        end = block[1] if block else _line_end(source, match.start())
        _add_span(result, source, masked, name, name, "function", match.start(), end)

    arrow = re.compile(
        r"(?m)^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*"
        r"(?::[^=\n]+)?=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)"
    )
    for match in arrow.finditer(masked):
        name = match.group(1)
        if "=>" in match.group(0):
            block = _immediate_brace(masked, match.end())
        else:
            block = _body_block(masked, match.end())
        end = block[1] if block else _expression_end(masked, match.end())
        _add_span(result, source, masked, name, name, "function", match.start(), end)

    for match in re.finditer(r"(?m)^\s*(?:export\s+)?(?:interface|type)\s+([A-Za-z_$][\w$]*)", masked):
        name = match.group(1)
        block = _body_block(masked, match.end(), line_only=True)
        end = block[1] if block else _line_end(source, match.start())
        _add_span(result, source, masked, name, name, "type", match.start(), end)

    for pattern in IMPORT_PATTERNS.get(lang, []):
        for match in re.finditer(pattern, source):
            target = match.group(1) or (match.group(2) if match.lastindex and match.lastindex >= 2 else "")
            if target:
                result.imports.append(ParsedImport(target=target.strip(), line=_line_of(source, match.start())))

    _add_calls(result, source)
    return _dedupe(result)


def _add_js_methods(result: ParsedFile, source: str, masked: str, start: int, end: int, class_qual: str) -> None:
    body = masked[start:end]
    method_re = re.compile(
        r"(?m)(?:^|\n)\s*(?:public\s+|private\s+|protected\s+|static\s+|async\s+|readonly\s+|"
        r"override\s+|abstract\s+|get\s+|set\s+)*([A-Za-z_$][\w$]*)\s*\([^;{}]*\)\s*"
        r"(?::\s*[^{;]+)?\{"
    )
    for match in method_re.finditer(body):
        name = match.group(1)
        if name in RESERVED:
            continue
        absolute = start + match.start(1)
        block = _brace_block(masked, start + match.end() - 1)
        if not block:
            continue
        _add_span(
            result, source, masked, name, f"{class_qual}.{name}", "method",
            absolute, block[1],
        )


# ------------------------------------------------------- Go / Rust / JVM / C
def _parse_c_like(source: str, lang: str) -> ParsedFile:
    result = ParsedFile(path="", lang=lang)
    masked = _mask_code(source)
    class_spans: list[tuple[int, int, str]] = []

    for pattern in CLASS_PATTERNS.get(lang, []):
        for match in re.finditer(pattern, masked):
            name = match.group(1)
            block = _body_block(masked, match.end())
            end = block[1] if block else _line_end(source, match.start())
            _add_span(result, source, masked, name, name, "class", match.start(), end)
            if block:
                class_spans.append((block[0], block[1], name))

    if lang == "rust":
        for match in re.finditer(
            r"(?m)^\s*impl(?:\s*<[^>]*>)?\s+(?:[\w:<>]+\s+for\s+)?([A-Za-z_]\w*)", masked
        ):
            block = _body_block(masked, match.end())
            if block:
                class_spans.append((block[0], block[1], match.group(1)))

    patterns = FUNCTION_PATTERNS.get(lang, [])
    if not patterns:
        patterns = [r"(?m)^\s*(?:async\s+)?(?:def|function|fn|func)\s+([A-Za-z_]\w*)\s*\("]
    for pattern in patterns:
        for match in re.finditer(pattern, masked):
            name = match.group(1)
            if name in RESERVED or name in {"function", "def", "fn", "func"}:
                continue
            start = match.start()
            block = _body_block(masked, match.end())
            end = block[1] if block else _statement_end(masked, match.end())
            qual = name
            for c_start, c_end, c_name in class_spans:
                if c_start < start < c_end:
                    qual = f"{c_name}.{name}"
                    break
            _add_span(result, source, masked, name, qual, "method" if "." in qual else "function", start, end)

    if lang in {"java", "kotlin", "csharp", "cpp", "dart"}:
        for c_start, c_end, c_name in class_spans:
            _add_js_methods(result, source, masked, c_start, c_end, c_name)

    for pattern in IMPORT_PATTERNS.get(lang, []):
        for match in re.finditer(pattern, source):
            if lang == "go":
                group = match.group(1)
                targets = re.findall(r"\"([^\"]+)\"", group) if group else [match.group(2) or ""]
                for target in targets:
                    if target:
                        result.imports.append(ParsedImport(target=target, line=_line_of(source, match.start())))
            else:
                target = match.group(1) if match.lastindex else ""
                if target:
                    result.imports.append(
                        ParsedImport(target=target.strip(), line=_line_of(source, match.start()))
                    )

    _add_calls(result, source)
    return _dedupe(result)


# --------------------------------------------------------------------- text
def _parse_text(source: str, suffix: str) -> ParsedFile:
    result = ParsedFile(path="", lang="text")
    lines = source.splitlines()
    if suffix in {".md", ".mdx", ".rst"}:
        heading_re = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
        matches = [(i, m.group(1), m.group(2).strip()) for i, line in enumerate(lines) if (m := heading_re.match(line))]
        for index, (line_no, hashes, title) in enumerate(matches):
            end = matches[index + 1][0] if index + 1 < len(matches) else len(lines)
            code = "\n".join(lines[line_no:end]).strip()
            result.symbols.append(
                ParsedSymbol(
                    name=title[:120],
                    qualname=f"md:{title[:120]}",
                    kind="section",
                    start_line=line_no + 1,
                    end_line=max(line_no + 1, end),
                    signature=f"{hashes} {title}"[:240],
                    doc=title,
                    code=code[:MAX_CODE_CHARS],
                    is_public=True,
                )
            )
    return _dedupe(result)


# ------------------------------------------------------------------ helpers
def _add_span(
    result: ParsedFile,
    source: str,
    masked: str,
    name: str,
    qualname: str,
    kind: str,
    start: int,
    end: int,
) -> None:
    if end <= start:
        end = _line_end(source, start)
    start_line = _line_of(source, start)
    end_line = _line_of(source, end)
    signature = source[start:max(start + 1, min(end, start + 260))]
    signature = re.sub(r"\s+", " ", signature.split("{", 1)[0]).strip()[:240]
    doc = _leading_doc(source, start)
    code = source[start:end + 1][:MAX_CODE_CHARS]
    result.symbols.append(
        ParsedSymbol(
            name=name,
            qualname=qualname,
            kind=kind,
            start_line=start_line,
            end_line=max(start_line, end_line),
            signature=signature,
            doc=doc,
            code=code,
            is_public=not name.startswith("_") and not name.startswith("#"),
        )
    )


def _add_calls(result: ParsedFile, source: str) -> None:
    seen: set[tuple[str, str, int]] = set()
    for sym in result.symbols:
        if sym.kind in {"class", "type", "section"}:
            continue
        for match in re.finditer(r"\b([A-Za-z_$][\w$]*)\s*\(", sym.code):
            target = match.group(1)
            if target in NOISE_CALLS or target in RESERVED or target == sym.name:
                continue
            absolute_line = sym.start_line + sym.code[: match.start()].count("\n")
            key = (sym.qualname, target, absolute_line)
            if key in seen:
                continue
            seen.add(key)
            result.calls.append(ParsedCall(source_qualname=sym.qualname, target=target, line=absolute_line))


def _dedupe(result: ParsedFile) -> ParsedFile:
    symbols: dict[tuple, ParsedSymbol] = {}
    for sym in result.symbols:
        key = (sym.qualname, sym.kind, sym.start_line if sym.kind == "section" else None)
        existing = symbols.get(key)
        if existing is None or len(sym.code) > len(existing.code):
            symbols[key] = sym
    result.symbols = sorted(symbols.values(), key=lambda s: (s.start_line, -len(s.code), s.qualname))
    imports: dict[tuple[str, int], ParsedImport] = {}
    for imp in result.imports:
        imports[(imp.target, imp.line)] = imp
    result.imports = sorted(imports.values(), key=lambda i: (i.line, i.target))
    calls: dict[tuple[str, str, int], ParsedCall] = {}
    for call in result.calls:
        calls[(call.source_qualname, call.target, call.line)] = call
    result.calls = sorted(calls.values(), key=lambda c: (c.line, c.target))
    return result


def _mask_code(source: str) -> str:
    """Replace comments and string contents with spaces while keeping offsets."""
    out = list(source)
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            j = source.find("\n", i)
            if j < 0:
                j = n
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif ch == "/" and nxt == "*":
            j = source.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif ch in {"'", '"', "`"}:
            quote = ch
            j = i + 1
            while j < n:
                if source[j] == "\\":
                    j += 2
                    continue
                if source[j] == quote:
                    j += 1
                    break
                j += 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        else:
            i += 1
    return "".join(out)


def _brace_block(masked: str, start: int) -> tuple[int, int] | None:
    open_idx = masked.find("{", start)
    if open_idx < 0:
        return None
    depth = 0
    for i in range(open_idx, len(masked)):
        if masked[i] == "{":
            depth += 1
        elif masked[i] == "}":
            depth -= 1
            if depth == 0:
                return open_idx, i
    return open_idx, len(masked) - 1


def _body_block(masked: str, start: int, line_only: bool = False) -> tuple[int, int] | None:
    """Only accept a brace that belongs to this declaration, not a later one."""
    open_idx = masked.find("{", start)
    if open_idx < 0:
        return None
    limit = _line_end(masked, start) if line_only else len(masked)
    semi = masked.find(";", start)
    if semi >= 0 and semi < open_idx and semi <= limit:
        return None
    if line_only and open_idx > limit:
        return None
    return _brace_block(masked, open_idx)


def _immediate_brace(masked: str, start: int) -> tuple[int, int] | None:
    i = start
    while i < len(masked) and masked[i] in " \t\r\n":
        i += 1
    if i < len(masked) and masked[i] == "{":
        return _brace_block(masked, i)
    return None


def _statement_end(masked: str, start: int) -> int:
    semi = masked.find(";", start)
    newline = masked.find("\n", start)
    candidates = [x for x in (semi, newline) if x >= 0]
    return min(candidates) if candidates else len(masked) - 1


def _expression_end(masked: str, start: int) -> int:
    return _statement_end(masked, start)


def _line_end(source: str, start: int) -> int:
    idx = source.find("\n", start)
    return len(source) - 1 if idx < 0 else idx


def _line_of(source: str, offset: int) -> int:
    return source.count("\n", 0, max(0, offset)) + 1


def _leading_doc(source: str, start: int) -> str:
    before = source[:start].rstrip()
    if before.endswith("*/"):
        idx = before.rfind("/*")
        if idx >= 0:
            return re.sub(r"\s+", " ", before[idx + 2:-2]).strip()[:800]
    lines = before.splitlines()
    collected: list[str] = []
    for line in reversed(lines[-6:]):
        stripped = line.strip()
        if stripped.startswith(("///", "//", "#")):
            collected.append(re.sub(r"^[#/\s]+", "", stripped))
        elif not stripped:
            continue
        else:
            break
    return " ".join(reversed(collected))[:800]
