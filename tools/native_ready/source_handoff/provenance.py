
"""Observe production rewrite sites and attribute effective C definitions."""
from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
import hashlib
import re

from host_probe_declarations import mask_comments, top_level_spans


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def blank(match):
    return re.sub(r"[^\n]", " ", match[0])


def c_code(text):
    code = re.sub(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""",
                  blank, mask_comments(text), flags=re.S)
    return re.sub(r"(?m)^[ \t]*#(?:[^\n]*\\\n)*[^\n]*", blank, code)


@dataclass(frozen=True)
class Definition:
    name: str
    line: int
    end_line: int
    body: str


def definitions(text):
    """List lexical definitions, retaining alternative preprocessing branches."""
    code = c_code(text)
    found, seen = {}, defaultdict(int)
    for start, end, kind in top_level_spans(code):
        if kind != "function":
            continue
        brace = code.index("{", start, end)
        match = re.search(r"([A-Za-z_]\w*)\s*\([^;{}]*\)\s*$", code[start:brace])
        if match is None:
            continue
        start += len(code[start:brace]) - len(code[start:brace].lstrip())
        name = match[1]
        found[name, seen[name]] = Definition(
            name, code.count("\n", 0, start) + 1, code.count("\n", 0, end) + 1, text[start:end])
        seen[name] += 1
    return found


# These describe the production operations. The executed build.py statement,
# per-step content hashes and changed ranges identify the concrete instance.
OPERATIONS = {
    "expand_project_headers": ("expand-headers", "Expand reconstruction includes in order and route the scalar header to the native width view."),
    "local_config": ("generate-declarations", "Generate forced declarations and select local aggregates from the source and accepted owner."),
    "transformed_source": ("compatibility-overlay", "Guard historical externs, prototypes and selected aggregates; adjust aliases, cast lvalues, timer and call spellings; replace two audio inline assembly blocks with C."),
    "adapt_host_idle_waits": ("schedule", "Yield at host input/tick waits while letting finite replay seek work run."),
    "adapt_render_layers": ("render-hook", "Mark world/compositor and camera scene boundaries."),
    "adapt_gameplay_word_arithmetic": ("word-arithmetic", "Retain locked word products, division, shifts and unsigned speed comparisons."),
    "adapt_preview_word_arithmetic": ("word-arithmetic", "Give track-preview DOS word operations their explicit width."),
    "adapt_renderer_word_arithmetic": ("word-arithmetic", "Translate packed render calculations to explicit host word operations."),
    "adapt_word_sentinels": ("word-arithmetic", "Preserve word bit patterns and sentinel checks under host promotion."),
    "adapt_wheel_update_inputs": ("abi", "Extend the wheel update interface with explicit host scene inputs."),
    "route_audio_vectors": ("abi", "Dispatch DOS far-vector calls through typed native audio entries."),
    "legacy_target_widths": ("abi", "Preserve widths of historical scalar storage and aggregate fields in the host."),
    "adapt_aggregate_views": ("abi", "Select native aggregate views with explicit pointer and fixed-width fields."),
    "adapt_result_track_comparison": ("word-arithmetic", "Preserve the locked byte equality in the results track comparison."),
    "adapt_highscore_dialog_alias": ("abi", "Make the high-score dialog's historical storage alias explicit."),
    "adapt_sound_observers": ("test-hook", "Record logical audio events and resource/voice state for bounded comparisons."),
    "adapt_polygon_storage": ("abi", "Provide a real head element and explicit alias for the original adjacent reset marker."),
    "adapt_render_stream": ("render-hook", "Emit polygon commands and bracket native world and camera capture."),
    "adapt_camera_capture": ("render-hook", "Expose projection and camera state to scene capture."),
    "adapt_trans_op": ("render-hook", "Expose transform inputs for native scene widening."),
    "adapt_scene_table_indices": ("abi", "Adapt original table indices for the native scene path."),
    "adapt_update_frame": ("render-hook", "Collect inputs for widened-scene tile submission."),
    "rewrite_calls": ("abi", "Route legacy line-editor calls through the typed deadline adapter."),
    "host_view_contracts": ("abi-check", "Emit compile-time checks of production layout and scalar contracts."),
    "adapt_boundary_phases": ("boundary-hook", "Insert scenario scopes, input checkpoints and frame publication."),
    "instrument_boundary": ("boundary-hook", "Wrap native definitions with optional bounded original-call observations."),
}
INLINE = (
    (r"cfg|host_config|central", "abi-declarations", "Align forced or central declarations with native providers and observers."),
    (r"random|rand\(", "startup/test-hook", "Use host entropy and expose the explicit test seed/wait boundary."),
    (r"protection|answer_read", "config/test-hook", "Implement manual-word-check policy and permit explicit scripted input."),
    (r"\bmain\b|stunts_game_main", "entry-point", "Rename the accepted game entry for the native process wrapper."),
    (r"cursor_draw|publish", "render-hook", "Publish the faithful surface at cursor or scene presentation boundaries."),
    (r"movesim|snapshot", "test-hook", "Expose post-commit simulation state to the native observer."),
    (r"determinism", "test-hook", "Expose opt-in replay, draw or checkpoint state to the determinism harness."),
    (r"audio_load_driver|port_audio_is_active|audio_.*silent|audio_.*shutdown|if \(!port_audio|boundaries|sample", "audio-boundary", "Isolate legacy driver loading and handle nullable or inactive native audio dispatch."),
    (r"audio_set_chunk_callback", "abi", "Use a typed completion function pointer."),
    (r"config_frame_rate|startup|clearwindow", "config", "Supply the configured native timing, detail and drawing profile."),
    (r"guest_exit", "lifecycle", "Unwind a guest startup failure through the native host."),
    (r"timer|ticks|activity|guest_check_stop", "schedule", "Adapt the DOS timer/poll boundary to native counters and guest scheduling."),
    (r"ctype", "abi", "Bind character classification to the private MSC byte table."),
    (r'transformed\.replace\(old, ""', "host-bounds", "Remove the old file-list count test after the signed-byte host bound."),
    (r"transformed\.replace\(old, new", "abi", "Resolve the historical course camera override from its associated camera-data span."),
    (r"file_row", "host-bounds", "Limit the native file chooser to the signed-byte list capacity."),
    (r"parse_shape2d|body.replace", "span-or-test-view", "Use the bounded host scanner or route the observed RNG call through the fixture boundary."),
    (r"ellipseh|loadfile|norm_zone|floadreq|instringz|trackData|port_call_read_line|read_file_with_retry|int cap", "abi", "Express an original stack word, near offset or call boundary in the native pointer/scalar ABI."),
)


class ProductionTrace:
    """Capture assignments in the actual builder, including their origins."""

    def __init__(self, builder):
        self.builder = builder
        self.source = builder.read_text(encoding="utf-8").splitlines()
        self.statements = {}
        for node in ast.walk(ast.parse("\n".join(self.source))):
            if isinstance(node, (ast.Assign, ast.AugAssign, ast.Expr)):
                for line in range(node.lineno, node.end_lineno + 1):
                    self.statements[line] = node
        self.rewrites = defaultdict(list)
        self.header_inputs = defaultdict(dict)

    def anchor(self, anchor, kind, reason):
        line, = [index for index, value in enumerate(self.source, 1) if anchor in value]
        return dict(kind=kind, reason=reason, origin=f"port/build.py:{line}",
                    operation=self.source[line - 1].strip())

    def describe(self, node):
        operation = " ".join(line.strip() for line in self.source[node.lineno - 1:node.end_lineno])
        adapters = [name for name in re.findall(r"\b(\w+)\(", operation) if name in OPERATIONS]
        if adapters:
            kind, reason = OPERATIONS[adapters[0]]
        else:
            kind, reason = next(((kind, reason) for pattern, kind, reason in INLINE
                                 if re.search(pattern, operation)),
                                ("text-rewrite", "Adapt the original source at the recorded production boundary."))
        return dict(kind=kind, reason=reason, origin=f"port/build.py:{node.lineno}",
                    operation=operation[:250], adapters=list(dict.fromkeys(adapters)))

    def __call__(self, frame, event, arg):
        if frame.f_code.co_name == "include" and frame.f_code.co_filename.endswith("project_headers.py"):
            def include_return(frame, event, arg):
                if event == "return":
                    header = frame.f_locals.get("path")
                    if header is not None and header.is_file():
                        caller = frame.f_back
                        while caller and caller.f_code.co_name != "build_game_objects":
                            caller = caller.f_back
                        if caller:
                            source = caller.f_locals["source"]
                            name = header.relative_to(self.builder.parents[1]).as_posix()
                            self.header_inputs[source][name] = None
                return include_return
            return include_return
        if frame.f_code.co_filename != str(self.builder):
            return None
        if frame.f_code.co_name not in ("build_game_objects", "compile_port_sources"):
            return None
        previous = frame.f_lineno

        def lines(frame, event, arg):
            nonlocal previous
            if event not in ("line", "return"):
                return lines
            statement = self.statements.get(previous)
            previous = frame.f_lineno
            if not isinstance(statement, (ast.Assign, ast.AugAssign)):
                return lines
            local = frame.f_locals
            source = local.get("source", "")
            for target in ast.walk(statement.targets[0] if isinstance(statement, ast.Assign)
                                   else statement.target):
                if not isinstance(target, ast.Name):
                    continue
                variable = target.id
                if variable in ("text", "transformed") and source:
                    path = "host-build/overlay/" + source
                elif variable in ("config", "cfg", "host_config") and source:
                    path = "config:" + source
                elif variable == "central":
                    path = "host-build/include/stunts_decls.h"
                elif variable == "observed":
                    path = "boundary-overlay/" + source
                else:
                    continue
                value = local.get(variable)
                if variable == "config" and value is not None:
                    value = value.read_text(encoding="latin-1")
                if isinstance(value, str):
                    if variable == "observed":
                        value = value.encode("utf-8").decode("latin-1")
                    self.rewrites[path].append((self.describe(statement), value))
            return lines

        return lines


RENAMES = {
    "stunts_game_main": "main", "stunts_update_gamestate": "movesim",
    "stunts_audio_load_driver_legacy": "audio_load_driver",
    "stunts_doshowmouse": "doshowmouse", "stunts_dohidemouse": "dohidemouse",
    "port_dodash_impl": "dodash",
}


def predecessor(name):
    return RENAMES.get(name, name.removeprefix("port_scope_impl_")
                       .removeprefix("port_boundary_impl_"))


def provenance(path, origin, original, effective, steps, providers):
    inventory_functions = path.endswith((".c", ".h"))
    old = definitions(original) if inventory_functions else {}
    before = old
    before_text = original
    affected = defaultdict(set)
    changes = []
    for instruction, after_text in steps:
        if before_text == after_text:
            continue
        after = definitions(after_text) if inventory_functions else {}
        changed = sorted(key for key in before.keys() | after.keys()
                         if (before[key].body if key in before else None)
                         != (after[key].body if key in after else None))
        for key in changed:
            affected[key].add(len(changes))
            affected[predecessor(key[0]), key[1]].add(len(changes))
        edits = SequenceMatcher(None, before_text.splitlines(), after_text.splitlines()).get_opcodes()
        changes.append(dict(
            instruction, before_sha256=digest(before_text.encode("latin-1")),
            after_sha256=digest(after_text.encode("latin-1")),
            edit_ranges=[dict(kind=tag, before=[a + 1, b + 1], after=[c + 1, d + 1])
                         for tag, a, b, c, d in edits if tag != "equal"],
            functions=sorted({key[0] for key in changed}),
        ))
        before_text, before = after_text, after
    if before_text != effective:
        raise RuntimeError(f"Unrecorded source change in {path}")
    functions = []
    for key, definition in before.items():
        original_key = (predecessor(key[0]), key[1])
        historical = old.get(original_key)
        functions.append(dict(
            name=definition.name, line=definition.line, end_line=definition.end_line,
            original=(dict(source=origin, name=historical.name, line=historical.line)
                      if historical else None),
            historical_candidates=providers.get((origin, original_key[0]), []),
            transformations=sorted(affected[key] | affected[original_key]),
        ))
    return changes, functions
