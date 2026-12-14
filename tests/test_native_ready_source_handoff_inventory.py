
import unittest

from tools.native_ready.source_handoff.inventory import (
    coverage_indexes, lexical_calls, recipe_identities, source_group, summarize,
)


class SourceHandoffInventoryTest(unittest.TestCase):
    def test_accepted_recipe_join_keeps_exact_address_and_aliases(self):
        recipe = {"members": [{"start": 10, "end": 20, "public": "__entry", "name": "older"}]}
        registry = {"10": {"name": "normalized", "inventory_name": "label"},
                    "11": {"name": "wrong", "inventory_name": "next_label"}}
        result = recipe_identities(recipe, registry)
        self.assertEqual(result["older"], result["label"])
        self.assertEqual(result["normalized"][0]["load_offset"], 10)
        self.assertEqual(result["normalized"][0]["public"], "__entry")
        self.assertNotIn("wrong", result)

    def test_coverage_hits_keep_original_scope_and_do_not_create_claims(self):
        row = dict(id="asm:example", kind="asm", source_ref="asm#/routines/0",
                   portable=[dict(source="port/provider.c", name="provider")],
                   status="not exercised", execution_coverage=dict(classification="never_executed"))
        funcs, asm, audit, claims = coverage_indexes(
            dict(rows=[row]), dict(functions=[], contracts=[]))
        self.assertEqual(funcs["port/provider.c", "provider"], [asm["asm#/routines/0"]])
        self.assertEqual(asm["asm#/routines/0"]["coverage"], "never_executed")
        self.assertEqual(audit["port/provider.c", "provider"], [])
        self.assertEqual(claims, {})

    def test_lexical_dependencies_ignore_comments_literals_and_directives(self):
        code = """void example(void) {
            /* comment_call(); */ log("string_call()");
#define IRRELEVANT macro_call()
            real_call();
        }"""
        self.assertEqual(lexical_calls(code, "example",
                         {"log", "comment_call", "string_call", "real_call", "macro_call"}),
                         ["log", "real_call"])

    def test_summary_retains_unknown_policy_for_new_source(self):
        source = "port/new_module.c"
        group = source_group(source)
        row = dict(source=source, name="unknown", kind="effective_c", subsystem=group,
                   execution_coverage=[], semantic_coverage=[])
        summary, = summarize([row], {})
        self.assertEqual(summary["classification"], "UNKNOWN")
        self.assertEqual(summary["routine_rows"], {"effective_c": 1})
        self.assertEqual(summary["validation_coverage"]["port_layer_row_counts"], {})
        self.assertTrue(summary["safe_removal"])


if __name__ == "__main__":
    unittest.main()
