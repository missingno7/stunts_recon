import unittest

from tools.native_ready.source.candidates import Edit, decode, encode, patch, propose
from tools.native_ready.source.metrics import census
from tools.native_ready.source.record_order import record_span


class SourceMetricsTests(unittest.TestCase):
    def test_scopes_and_literals(self):
        text = """
/* Local view: only this comment is counted. */
extern int global;
struct R { int field_0C; };
int run(int flag) {
    extern int shared;
    register int tmp = 0xffU;
    char *label = "goto no; 100 tmp";
    /* goto other; */
again:
    tmp = (unsigned int) shared + sizeof(int);
    if (flag) goto again;
    return tmp + 1U;
}
"""
        hits = list(census(text))
        values = lambda kind: [(hit.text, hit.function) for hit in hits if hit.kind == kind]
        self.assertEqual(values("local_views"), [("Local view:", None)])
        self.assertEqual(values("gotos"), [("goto", "run")])
        self.assertEqual(values("labels"), [("again", "run")])
        self.assertEqual(values("casts"), [("(unsigned int)", "run")])
        self.assertEqual(values("block_externs"), [("extern", "run")])
        self.assertEqual(values("magic_numbers"), [("0xffU", "run")])
        self.assertEqual(values("offset_names"), [("field_0C", None)])
        self.assertEqual(len(values("temporary_names")), 3)

    def test_masm_comment_blocks_and_label(self):
        text = """COMMENT !
shadow:
    mov ax, 100
!
worker PROC
finish: mov ax, 0021h
    db 'fake: 25', 0 ; keep the zero
worker ENDP
"""
        hits = list(census(text, asm=True))
        self.assertEqual([(h.text, h.function) for h in hits if h.kind == "labels"], [("finish", "worker")])
        self.assertEqual([h.text for h in hits if h.kind == "magic_numbers"], ["0021h"])

    def test_record_locator_handles_nested_union_and_comments(self):
        text = "struct R;\nstruct R { union { int n; } u; /* } */ };\nint a;"
        first, end = record_span(text, "R")
        self.assertEqual(text[first:end], "struct R { union { int n; } u; /* } */ };")


class SourceCandidateTests(unittest.TestCase):
    def test_unreferenced_label_and_same_type_cast(self):
        text = """I8 process(I8 value) {
    /* MSC 5.10: removing this unused label changes the complete object. */
unused:
    return (I8)value;
}
"""
        edits = list(propose("lib/example.c", text))
        self.assertEqual({edit.rule for edit in edits}, {"cast", "unused-label"})
        self.assertEqual(patch(text, edits), "I8 process(I8 value) {\n    return value;\n}\n")

    def test_tail_loop_requires_one_incoming_branch(self):
        text = """int process(int value) {
again:
    value--;
    if (value) goto again;
    return value;
}
"""
        [loop] = [edit for edit in propose("lib/example.c", text) if edit.rule == "tail-loop"]
        self.assertIn("    do {\n        value--;\n    } while (value);", patch(text, [loop]))
        multiple_entries = text.replace("again:", "    if (value) goto again;\nagain:")
        self.assertNotIn("tail-loop", {edit.rule for edit in propose("lib/example.c", multiple_entries)})

    def test_implicit_return_keeps_sign_extension(self):
        text = "I16 process(I16 value) {\n    return (I8)value;\n}\n"
        self.assertNotIn("cast", {edit.rule for edit in propose("lib/example.c", text)})

    def test_preserve_line_endings_and_refuse_overlapping_edits(self):
        baseline = b"abc\r\n"
        self.assertEqual(encode(decode(baseline), baseline), baseline)
        one = Edit("test", "f", 1, 0, 2, "")
        two = Edit("test", "f", 1, 1, 3, "")
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            patch("abc", [one, two])


if __name__ == "__main__":
    unittest.main()

