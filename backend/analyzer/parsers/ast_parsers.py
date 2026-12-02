import ast
import re
from typing import Any

import esprima


class BaseParser:
    def parse(self, code: str, filepath: str) -> dict[str, Any]:
        raise NotImplementedError


class PythonParser(BaseParser):
    def parse(self, code: str, filepath: str) -> dict[str, Any]:
        try:
            tree = ast.parse(code)
            return self._node_to_dict(tree)
        except SyntaxError as e:
            return {"error": f"Syntax error at line {e.lineno}, col {e.offset}: {e.msg}"}
        except Exception as e:  # noqa: BLE001 - the parser runs over untrusted code and must report failures as data, never raise.
            return {"error": str(e)}

    def _node_to_dict(self, node: Any) -> dict[str, Any]:
        if not isinstance(node, ast.AST):
            return {}

        result: dict[str, Any] = {
            "type": node.__class__.__name__,
            "lineno": getattr(node, "lineno", None),
            "col_offset": getattr(node, "col_offset", None),
        }

        for key, val in ast.iter_fields(node):
            if isinstance(val, ast.AST):
                result[key] = self._node_to_dict(val)
            elif isinstance(val, list):
                result[key] = [self._node_to_dict(item) if isinstance(item, ast.AST) else item for item in val]
            else:
                result[key] = val

        return result


class JavaScriptParser(BaseParser):
    def parse(self, code: str, filepath: str) -> dict[str, Any]:
        try:
            # esprima is used for JS/TS scanning
            parsed = esprima.parseScript(code, {"loc": True, "tolerant": True})
            return parsed.toDict()
        except Exception as e:  # noqa: BLE001 - the parser runs over untrusted code and must report failures as data, never raise.
            return {"error": str(e)}


class JavaParser(BaseParser):
    def parse(self, code: str, filepath: str) -> dict[str, Any]:
        # Lightweight token-based structure extraction for Java
        classes = re.findall(r"(?:public|private|protected)?\s*class\s+(\w+)", code)
        methods = re.findall(r"(?:public|private|protected|static|\s) +[\w\<\>\[\]]+\s+(\w+)\s*\([^\)]*\)\s*\{", code)
        imports = re.findall(r"import\s+([\w\.]+);", code)
        
        return {
            "type": "JavaProgram",
            "classes": classes,
            "methods": methods,
            "imports": imports,
            "lines_count": len(code.splitlines())
        }


class CppParser(BaseParser):
    def parse(self, code: str, filepath: str) -> dict[str, Any]:
        # Lightweight structural scanner for C++
        functions = re.findall(r"(?:[\w\:<\>]+)\s+(\w+)\s*\([^\)]*\)\s*(?:const)?\s*\{", code)
        includes = re.findall(r"#include\s+[<\"]([^>\"]+)[>\"]", code)
        namespaces = re.findall(r"using\s+namespace\s+(\w+);", code)
        
        return {
            "type": "CppProgram",
            "functions": functions,
            "includes": includes,
            "namespaces": namespaces,
            "lines_count": len(code.splitlines())
        }


def get_parser(language: str) -> BaseParser | None:
    lang = language.lower()
    if lang == "python":
        return PythonParser()
    elif lang in ["javascript", "typescript", "js", "ts", "jsx", "tsx"]:
        return JavaScriptParser()
    elif lang == "java":
        return JavaParser()
    elif lang in ["cpp", "c", "c++", "h", "hpp"]:
        return CppParser()
    return None
