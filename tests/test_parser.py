from __future__ import annotations

import unittest

from mneme_graph.parser import parse_file
from tests.support import Repo


class ParserTests(unittest.TestCase):
    def parse(self, name: str, text: str):
        with Repo() as repo:
            path = repo.write(name, text)
            return parse_file(path, name)

    def test_python_symbols_imports_and_calls(self) -> None:
        parsed = self.parse(
            "sample.py",
            '''"""Sample module."""
import os
from collections import OrderedDict


class Router:
    """Routes context."""

    def route(self, task):
        return helper(task)


def helper(task):
    return os.path.basename(task)
''',
        )
        names = {s.qualname for s in parsed.symbols}
        self.assertTrue({"Router", "Router.route", "helper"} <= names)
        kinds = {s.qualname: s.kind for s in parsed.symbols}
        self.assertEqual(kinds["Router"], "class")
        self.assertEqual(kinds["Router.route"], "method")
        self.assertEqual(kinds["helper"], "function")
        router = next(s for s in parsed.symbols if s.qualname == "Router")
        self.assertEqual(router.doc, "Routes context.")
        self.assertIn("class Router", router.signature)

        imports = {i.target for i in parsed.imports}
        self.assertTrue({"os", "collections"} <= imports)
        calls = {(c.source_qualname, c.target) for c in parsed.calls}
        self.assertIn(("Router.route", "helper"), calls)
        self.assertIn(("helper", "basename"), calls)
        self.assertFalse(any(c.source_qualname == "Router" for c in parsed.calls))

    def test_javascript_class_function_and_arrow(self) -> None:
        parsed = self.parse(
            "router.js",
            '''import { helper } from "./util.js";

export class Router {
  constructor(name) {
    this.name = name;
  }
  route(task) {
    return helper(task);
  }
}

export function boot() {
  const router = new Router("main");
  return router.route("x");
}

export const quick = (value) => helper(value);
''',
        )
        names = {s.qualname for s in parsed.symbols}
        self.assertTrue({"Router", "Router.route", "boot", "quick"} <= names)
        self.assertEqual(sum(1 for s in parsed.symbols if s.qualname == "quick"), 1)
        self.assertIn("./util.js", {i.target for i in parsed.imports})
        calls = {(c.source_qualname, c.target) for c in parsed.calls}
        self.assertIn(("Router.route", "helper"), calls)
        self.assertIn(("boot", "Router"), calls)
        self.assertIn(("quick", "helper"), calls)
        self.assertFalse(any(c.source_qualname == "Router" for c in parsed.calls))

    def test_go_struct_and_functions(self) -> None:
        parsed = self.parse(
            "main.go",
            '''package demo

import (
    "fmt"
    "strings"
)

// Greeter says hello.
type Greeter struct {
    Name string
}

func (g *Greeter) Greet(msg string) string {
    return fmt.Sprintf("%s %s", strings.TrimSpace(msg), g.Name)
}

func Boot() {
    g := Greeter{Name: "x"}
    g.Greet("hi")
}
''',
        )
        names = {s.qualname for s in parsed.symbols}
        self.assertTrue({"Greeter", "Greet", "Boot"} <= names)
        self.assertTrue({"fmt", "strings"} <= {i.target for i in parsed.imports})
        self.assertIn("Boot", {c.source_qualname for c in parsed.calls})

    def test_rust_struct_and_methods(self) -> None:
        parsed = self.parse(
            "cache.rs",
            '''use std::collections::HashMap;

/// A cache.
pub struct Cache {
    map: HashMap<String, String>,
}

impl Cache {
    pub fn new() -> Self {
        Self { map: HashMap::new() }
    }

    pub fn get(&self, key: &str) -> Option<&String> {
        self.map.get(key)
    }
}
''',
        )
        names = {s.qualname for s in parsed.symbols}
        self.assertIn("Cache", names)
        self.assertIn("Cache.new", names)
        self.assertIn("Cache.get", names)
        self.assertIn("std::collections::HashMap", {i.target for i in parsed.imports})

    def test_java_methods_are_not_duplicated(self) -> None:
        parsed = self.parse(
            "Counter.java",
            '''package demo;
import java.util.List;

public class Counter {
    private int value;

    public Counter(int start) {
        this.value = start;
    }

    public int bump() {
        return value + 1;
    }
}
''',
        )
        names = [s.qualname for s in parsed.symbols]
        self.assertIn("Counter", names)
        self.assertEqual(names.count("Counter.bump"), 1)
        self.assertIn("java.util.List", {i.target for i in parsed.imports})

    def test_markdown_headings_become_sections(self) -> None:
        parsed = self.parse(
            "guide.md",
            """# Title

Intro text.

## Install

Run the command.

## Usage

Call the tool.
""",
        )
        sections = [s for s in parsed.symbols if s.kind == "section"]
        self.assertEqual([s.name for s in sections], ["Title", "Install", "Usage"])
        self.assertIn("Intro text.", sections[0].code)
        self.assertNotIn("Run the command.", sections[0].code)

    def test_plain_text_has_no_symbols(self) -> None:
        parsed = self.parse("notes.txt", "just notes\n")
        self.assertEqual(parsed.symbols, [])

    def test_invalid_python_falls_back(self) -> None:
        parsed = self.parse("broken.py", "def broken(:\n    pass\n")
        self.assertEqual(parsed.lang, "python")


if __name__ == "__main__":
    unittest.main()
