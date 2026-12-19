"""Function definitions from optional Tree-sitter grammars, not a linker."""
from __future__ import annotations

from functools import lru_cache

EXTENSIONS = {".rs": "rust", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
              ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp"}


@lru_cache(maxsize=2)
def make_language(language):
    from tree_sitter import Language

    if language == "rust":
        import tree_sitter_rust as grammar
    elif language == "cpp":
        import tree_sitter_cpp as grammar
    else:
        raise ValueError(language)
    return Language(grammar.language())


def function_definitions(raw: bytes, language: str):
    from tree_sitter import Parser

    tree = Parser(make_language(language)).parse(raw)
    definitions = []
    function_type = "function_item" if language == "rust" else "function_definition"
    pending = [tree.root_node]
    while pending:
        node = pending.pop()
        if node.type == "ERROR":
            continue
        pending.extend(reversed(node.named_children))
        if node.type != function_type or node.has_error or node.child_by_field_name("body") is None:
            continue
        if language == "rust":
            name = node.child_by_field_name("name")
            qualified = name
        else:
            decl = node.child_by_field_name("declarator")
            while decl is not None and decl.type != "function_declarator":
                decl = decl.child_by_field_name("declarator")
            qualified = decl.child_by_field_name("declarator") if decl else None
            name = qualified
            while name is not None and name.type == "qualified_identifier":
                name = name.child_by_field_name("name")
        if name is None or qualified is None or name.type not in {
            "identifier", "field_identifier", "operator_name", "destructor_name",
        }:
            continue
        definitions.append(dict(
            name=raw[name.start_byte:name.end_byte].decode("utf-8"),
            qualification=raw[qualified.start_byte:qualified.end_byte].decode("utf-8"),
            offset=node.start_byte,
            lineno=node.start_point.row + 1,
            end_lineno=node.end_point.row + int(node.end_point.column > 0),
        ))
    return definitions, tree.root_node.has_error
