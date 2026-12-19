"""Prova de símbolos nativos com arquivos e linhas reais."""
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from learning.codebase_intelligence_engine import CodebaseIntelligenceConfig, CodebaseIntelligenceEngine


@unittest.skipUnless(all(find_spec(p) for p in ("tree_sitter", "tree_sitter_rust", "tree_sitter_cpp")),
                     "instale requirements-codegraph-native.txt para testar Rust/C++")
class NativeCodeGraphTests(unittest.TestCase):
    def test_functions_from_rust_and_cpp_keep_file_and_real_lines(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "sample.py").write_text("def python_ok():\n    return 1\n")
            (root / "sample.rs").write_text("// fn not_rust() {}\npub fn rust_ok() -> u32 {\n    1\n}\n")
            (root / "sample.cpp").write_text(
                "// int not_cpp() {}\nint only_declared();\nnamespace demo {\n"
                "int cpp_ok() { return 1; }\n}\n"
            )
            engine = CodebaseIntelligenceEngine(config=CodebaseIntelligenceConfig(
                project_root=root, db_path=root / "index.sqlite3", native_symbols_enabled=True,
            ))
            indexed = engine.index(prefer_external=False)
            self.assertEqual(indexed["arquivos_indexados"], 3)
            for name, path, line in (
                ("python_ok", "sample.py", 1),
                ("rust_ok", "sample.rs", 2),
                ("cpp_ok", "sample.cpp", 4),
            ):
                with self.subTest(name=name):
                    answer = engine.search(name, prefer_external=False)
                    self.assertEqual(answer["quantidade"], 1)
                    self.assertEqual((answer["resultados"][0]["path"], answer["resultados"][0]["lineno"]),
                                     (path, line))
                    self.assertIn(name, engine.snippet(name)["conteudo"])
            for name in ("not_rust", "not_cpp", "only_declared"):
                self.assertEqual(engine.search(name, prefer_external=False)["quantidade"], 0)

    def test_ambiguous_cpp_does_not_resolve_python_calls(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "sample.py").write_text("def target():\n    return 1\n\ndef caller():\n    return target()\n")
            (root / "sample.cpp").write_text("int target() { return 2; }\n")
            engine = CodebaseIntelligenceEngine(config=CodebaseIntelligenceConfig(
                project_root=root, db_path=root / "index.sqlite3", native_symbols_enabled=True,
            ))
            engine.index(prefer_external=False)
            trace = engine.trace("sample.target", direction="inbound", prefer_external=False)
            self.assertTrue(any(row["evidence_path"] == "sample.py" for row in trace["arestas"]))

    def test_partial_file_shows_caution_and_never_indexes_invalid_function(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "partial.cpp").write_text(
                "int fine() { return 1; }\n"
                "int broken() { return @; }\n"
            )
            engine = CodebaseIntelligenceEngine(config=CodebaseIntelligenceConfig(
                project_root=root, db_path=root / "index.sqlite3", native_symbols_enabled=True,
            ))
            indexed = engine.index(prefer_external=False)
            self.assertEqual(indexed["arquivos_indexados"], 1)
            self.assertEqual(indexed["erros_parse"][0]["path"], "partial.cpp")
            self.assertEqual(engine.search("fine", prefer_external=False)["quantidade"], 1)
            self.assertEqual(engine.search("broken", prefer_external=False)["quantidade"], 0)
            self.assertEqual(engine.trace("fine", prefer_external=False)["status"], "indisponivel")
