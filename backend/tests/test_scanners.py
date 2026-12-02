from backend.analyzer.detectors.scanners import (
    ComplexityAnalyzer,
    DuplicationDetector,
    QualityDetector,
    SecurityScanner,
)
from backend.analyzer.parsers.ast_parsers import (
    CppParser,
    JavaParser,
    JavaScriptParser,
    PythonParser,
    get_parser,
)


def test_get_parser():
    assert isinstance(get_parser("python"), PythonParser)
    assert isinstance(get_parser("javascript"), JavaScriptParser)
    assert isinstance(get_parser("ts"), JavaScriptParser)
    assert isinstance(get_parser("java"), JavaParser)
    assert isinstance(get_parser("c++"), CppParser)
    assert get_parser("unknown_lang") is None

def test_python_parser_valid():
    code = """
def greet(name):
    print("Hello, " + name)
"""
    parser = PythonParser()
    result = parser.parse(code, "test.py")
    assert result["type"] == "Module"
    assert "body" in result
    assert len(result["body"]) > 0
    assert result["body"][0]["type"] == "FunctionDef"
    assert result["body"][0]["name"] == "greet"

def test_python_parser_invalid():
    code = """
def greet(name)
    print("Missing colon")
"""
    parser = PythonParser()
    result = parser.parse(code, "test.py")
    assert "error" in result
    assert "Syntax error" in result["error"]

def test_javascript_parser():
    code = """
function greet(name) {
    console.log("Hello, " + name);
}
"""
    parser = JavaScriptParser()
    result = parser.parse(code, "test.js")
    assert "type" in result
    assert result["type"] == "Program"

def test_java_parser():
    code = """
import java.util.List;
public class Greet {
    public void sayHello(String name) {
        System.out.println("Hello " + name);
    }
}
"""
    parser = JavaParser()
    result = parser.parse(code, "Greet.java")
    assert "Greet" in result["classes"]
    assert "sayHello" in result["methods"]
    assert "java.util.List" in result["imports"]

def test_cpp_parser():
    code = """
#include <iostream>
using namespace std;
void sayHello() {
    cout << "Hello" << endl;
}
"""
    parser = CppParser()
    result = parser.parse(code, "test.cpp")
    assert "sayHello" in result["functions"]
    assert "iostream" in result["includes"]
    assert "std" in result["namespaces"]

def test_complexity_analyzer():
    code = """
def check_val(x):
    if x > 10:
        if x < 20:
            for i in range(x):
                print(i)
        else:
            print("too big")
    else:
        print("small")
"""
    analyzer = ComplexityAnalyzer()
    metrics = analyzer.analyze(code, "python")
    assert metrics["lines_of_code"] >= 10
    assert metrics["average_complexity"] > 1.0  # control flow keywords present
    assert metrics["cognitive_complexity"] > 0
    assert "maintainability_index" in metrics

def test_duplication_detector():
    code = """
line_one = "first line"
line_two = "second line"
line_three = "third line"
line_four = "fourth line"
line_five = "fifth line"
line_six = "sixth line"

# Duplicate block
line_one = "first line"
line_two = "second line"
line_three = "third line"
line_four = "fourth line"
line_five = "fifth line"
line_six = "sixth line"
"""
    detector = DuplicationDetector()
    dups = detector.detect(code, min_lines=5)
    assert len(dups) > 0
    assert dups[0]["lines_count"] == 5
    assert dups[0]["similarity"] == 100.0
    assert "line_one" in dups[0]["code_snippet"]

def test_security_scanner():
    code = """
# Insecure secrets
api_key = "ir_AbCdEfGhIjKlMnOpQrStUvWxYz123456"

# SQL Injection
execute(f"SELECT * FROM users WHERE username = {user_input}")

# Unsafe subprocess
import subprocess
subprocess.run("rm -rf /", shell=True)

# Outdated crypto
import hashlib
hashlib.md5(b"password")

# Assert checks
assert x == 10

# Insecure temp file
import tempfile
tempfile.mktemp()
"""
    scanner = SecurityScanner()
    issues = scanner.scan(code, "test.py", "python")
    cwes = [issue["cwe"] for issue in issues]
    assert "CWE-798" in cwes  # Secrets
    assert "CWE-89" in cwes   # SQLi
    assert "CWE-78" in cwes   # Subprocess shell
    assert "CWE-327" in cwes  # MD5
    assert "CWE-703" in cwes  # Assert
    assert "CWE-377" in cwes  # mktemp

def test_quality_detector():
    code = """
# Overly long line
long_line = "this is a very very very very very very very very very very very very very very very very very very very very very very very very long line"

try:
    x = 1 / 0
except Exception:
    pass

# Deep nesting
if a:
    if b:
        if c:
            if d:
                if e:
                    print("deep")
"""
    detector = QualityDetector()
    issues = detector.detect(code, "test.py", "python")
    types = [issue["type"] for issue in issues]
    assert "code_style" in types
    assert "anti_pattern" in types
