"""Tests for the CFFI generation pipeline in build_pynng.py.

Validates that the generated FFI bindings contain all expected nng types,
functions, and constants, and that excluded patterns are properly filtered.

These tests operate on the already-compiled _nng module to verify the end
result of the build pipeline. Where nng headers are available (via
NNG_INCLUDE_DIR or the build cache), they also test the build functions
directly.
"""

import glob
import os
import sys

import pytest

# Ensure the project root is on sys.path so that build_pynng.py is importable.
# This is necessary in cibuildwheel and other environments where pytest runs
# from a directory that doesn't include the project root.
_PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT in sys.path:
    sys.path.remove(_PROJECT_ROOT)
sys.path.insert(0, _PROJECT_ROOT)

import build_pynng

try:
    from pynng._nng import ffi, lib

    _has_compiled_nng = True
except ImportError:
    _has_compiled_nng = False
    ffi = None
    lib = None


# -- Tests against the compiled FFI module ------------------------------------


_skip_no_compiled_nng = pytest.mark.skipif(
    not _has_compiled_nng,
    reason="pynng._nng extension not yet compiled",
)


@_skip_no_compiled_nng
class TestFFICoreTypes:
    """Verify that the FFI knows about all core nng types."""

    @pytest.mark.parametrize(
        "type_name",
        [
            "nng_socket",
            "nng_pipe",
            "nng_aio",
            "nng_ctx",
            "nng_msg",
            "nng_dialer",
            "nng_listener",
        ],
    )
    def test_ffi_knows_core_types(self, type_name):
        # ffi.typeof raises FFIError if the type is unknown
        ffi.typeof(type_name)

    @pytest.mark.parametrize(
        "type_name",
        [
            "nng_socket *",
            "nng_pipe *",
            "nng_aio *",
            "nng_ctx *",
            "nng_msg *",
            "nng_dialer *",
            "nng_listener *",
        ],
    )
    def test_ffi_knows_pointer_types(self, type_name):
        ffi.typeof(type_name)


@_skip_no_compiled_nng
class TestFFICoreFunctions:
    """Verify that all expected protocol openers and core functions exist."""

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_pair0_open",
            "nng_pair1_open",
            "nng_req0_open",
            "nng_rep0_open",
            "nng_pub0_open",
            "nng_sub0_open",
            "nng_push0_open",
            "nng_pull0_open",
            "nng_bus0_open",
            "nng_surveyor0_open",
            "nng_respondent0_open",
        ],
    )
    def test_ffi_has_protocol_openers(self, func_name):
        assert hasattr(lib, func_name)

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_send",
            "nng_recv",
            "nng_close",
            "nng_aio_alloc",
            "nng_ctx_open",
            "nng_dial",
            "nng_listen",
            "nng_strerror",
            "nng_msg_alloc",
            "nng_msg_free",
        ],
    )
    def test_ffi_has_core_functions(self, func_name):
        assert hasattr(lib, func_name)


@_skip_no_compiled_nng
class TestFFIExcludePatterns:
    """Verify that EXCLUDE_PATTERNS properly filter sensitive TLS functions."""

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_tls_config_pass",
            "nng_tls_config_key",
        ],
    )
    def test_ffi_excludes_filtered_functions(self, func_name):
        assert not hasattr(lib, func_name)

    def test_ffi_retains_non_excluded_tls_functions(self):
        # nng_tls_config_alloc should NOT be excluded
        assert hasattr(lib, "nng_tls_config_alloc")


@_skip_no_compiled_nng
class TestFFIDefines:
    """Verify that #define constants extracted from nng.h are present."""

    @pytest.mark.parametrize(
        "define_name",
        [
            "NNG_FLAG_ALLOC",
            "NNG_FLAG_NONBLOCK",
            "NNG_MAXADDRLEN",
        ],
    )
    def test_ffi_has_flag_defines(self, define_name):
        assert hasattr(lib, define_name)

    def test_flag_alloc_is_integer(self):
        assert isinstance(lib.NNG_FLAG_ALLOC, int)

    def test_flag_nonblock_is_integer(self):
        assert isinstance(lib.NNG_FLAG_NONBLOCK, int)

    def test_maxaddrlen_is_positive(self):
        assert lib.NNG_MAXADDRLEN > 0


# -- Tests against build_pynng functions directly ----------------------------
# These require the nng include directory to be available (either via env var
# or auto-detected from the build cache).


def _candidate_build_roots() -> list[str]:
    roots = [_PROJECT_ROOT]
    dot_git = os.path.join(_PROJECT_ROOT, ".git")
    if os.path.isfile(dot_git):
        with open(dot_git, encoding="utf-8") as f:
            line = f.read().strip()
        if line.startswith("gitdir:"):
            gitdir = line.split(":", 1)[1].strip()
            if not os.path.isabs(gitdir):
                gitdir = os.path.normpath(os.path.join(_PROJECT_ROOT, gitdir))
            # .git/worktrees/<name> -> main repo root is 3 levels up
            main_root = os.path.normpath(os.path.join(gitdir, "..", "..", ".."))
            if os.path.isdir(main_root) and main_root not in roots:
                roots.append(main_root)
    return roots


_PY_TAG = f"cpython-{sys.version_info.major}{sys.version_info.minor}"
_NNG_INCLUDE_DIR = os.environ.get("NNG_INCLUDE_DIR")
if not _NNG_INCLUDE_DIR:
    _all_v1_candidates: list[str] = []
    for _root in _candidate_build_roots():
        _all_v1_candidates.extend(
            glob.glob(os.path.join(_root, "build", "*", "_deps", "nng-src", "include"))
        )
    if _all_v1_candidates:
        _all_v1_candidates.sort(key=lambda p: (_PY_TAG not in p, p))
        _NNG_INCLUDE_DIR = _all_v1_candidates[0]

_skip_no_headers = pytest.mark.skipif(
    _NNG_INCLUDE_DIR is None,
    reason="nng headers not available (set NNG_INCLUDE_DIR or build first)",
)
_skip_no_headerkit = pytest.mark.skipif(
    not build_pynng._HAS_HEADERKIT,
    reason="headerkit not installed",
)


@_skip_no_headers
@_skip_no_headerkit
class TestHeaderkitWriters:
    """Test CffiWriter and PyiWriter integration in build_pynng against real nng headers."""

    @pytest.fixture(autouse=True)
    def _set_include_dir(self):
        old = os.environ.get("NNG_INCLUDE_DIR")
        os.environ["NNG_INCLUDE_DIR"] = _NNG_INCLUDE_DIR
        yield
        if old is None:
            os.environ.pop("NNG_INCLUDE_DIR", None)
        else:
            os.environ["NNG_INCLUDE_DIR"] = old

    def test_cdef_defines_are_deduplicated_and_exact(self):
        from build_pynng import generate_cdef

        cdef, _ = generate_cdef()
        define_lines = {
            line.split()[1]: line
            for line in cdef.splitlines()
            if line.startswith("#define ")
        }
        assert define_lines["NNG_FLAG_ALLOC"] == "#define NNG_FLAG_ALLOC 1"
        assert define_lines["NNG_FLAG_NONBLOCK"] == "#define NNG_FLAG_NONBLOCK 2"
        # Negative control: no duplicate #define ... lines appended at bottom
        alloc_lines = [line for line in cdef.splitlines() if "NNG_FLAG_ALLOC" in line]
        assert alloc_lines == ["#define NNG_FLAG_ALLOC 1"]

    def test_cdef_emits_extern_python_callbacks_and_aio_engine(self):
        from build_pynng import EXTERN_PYTHON_CALLBACKS, generate_cdef

        assert EXTERN_PYTHON_CALLBACKS == ["_async_complete", "_nng_pipe_cb"]
        cdef, _ = generate_cdef()
        lines = {line.strip() for line in cdef.splitlines()}
        assert 'extern "Python" void _async_complete(void *);' in lines
        assert (
            'extern "Python" void _nng_pipe_cb(nng_pipe, nng_pipe_ev, void *);' in lines
        )
        # Negative controls: callback prototypes must not be emitted twice without extern "Python"
        assert "void _async_complete(void *);" not in lines
        assert "void _nng_pipe_cb(nng_pipe, nng_pipe_ev, void *);" not in lines
        assert "typedef struct pynng_mpsc_queue pynng_mpsc_queue_t;" in lines
        assert "pynng_mpsc_queue_t * pynng_mpsc_queue_new(int write_fd);" in lines
        # Negative control: no invented `enum nng_pipe_ev` tag references
        assert [line for line in lines if "enum nng_pipe_ev" in line] == []

    def test_generate_pyi_emits_cffi_mode_stub(self):
        import ast

        from build_pynng import generate_pyi

        pyi_text = generate_pyi()
        tree = ast.parse(pyi_text)
        top_level_ann = {
            node.target.id: ast.unparse(node.annotation)
            for node in tree.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        assert top_level_ann == {"ffi": "cffi.FFI", "lib": "_Lib"}
        lib_classes = [
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "_Lib"
        ]
        assert len(lib_classes) == 1
        lib_methods = {
            node.name
            for node in lib_classes[0].body
            if isinstance(node, ast.FunctionDef)
        }
        lib_attrs = {
            node.target.id
            for node in lib_classes[0].body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        assert "nng_send" in lib_methods
        assert "nng_recv" in lib_methods
        assert "nng_tls_config_pass" not in lib_methods

        # All 13 aio_engine.h C functions and both extern "Python" callbacks must be on _Lib
        expected_aio_and_cb = {
            "_async_complete",
            "_nng_pipe_cb",
            "pynng_aio_entry_free",
            "pynng_aio_entry_is_idle",
            "pynng_aio_entry_new",
            "pynng_aio_entry_set_slot_id",
            "pynng_mpsc_drain_batch",
            "pynng_mpsc_queue_close",
            "pynng_mpsc_queue_free",
            "pynng_mpsc_queue_new",
            "pynng_native_aio_complete",
            "pynng_sync_recv_aio",
            "pynng_sync_recv_alloc",
            "pynng_sync_recv_free",
            "pynng_sync_recv_wait",
        }
        assert expected_aio_and_cb & lib_methods == expected_aio_and_cb

        # Negative controls: string macros and un-exported expression macros must not appear on _Lib
        assert "NNG_OPT_SOCKNAME" not in lib_attrs
        assert "NNG_RELEASE_SUFFIX" not in lib_attrs
        assert "NNG_MAXADDRSTRLEN" not in lib_attrs

        # If _nng is compiled, verify exact 1:1 member parity between _Lib and runtime dir(lib)
        if _has_compiled_nng:
            assert (lib_methods | lib_attrs) == set(dir(lib))

    def test_parse_nng_headers_memoization_avoids_duplicate_libclang_parses(
        self, monkeypatch
    ):
        import build_pynng

        build_pynng._PARSE_MEMO.clear()
        build_pynng._CDEF_MEMO.clear()
        parse_calls: list[str] = []
        real_get_backend = build_pynng.get_backend

        def tracking_get_backend(name: str):
            backend = real_get_backend(name)

            class _Proxy:
                def parse(self, *args, **kwargs):
                    parse_calls.append(name)
                    return backend.parse(*args, **kwargs)

            return _Proxy()

        monkeypatch.setattr(build_pynng, "get_backend", tracking_get_backend)
        cdef_out, _ = build_pynng.generate_cdef()
        pyi_out = build_pynng.generate_pyi()
        assert len(cdef_out) > 0
        assert len(pyi_out) > 0
        assert parse_calls == ["libclang"]

    def test_v2_cdef_emits_tagless_init_params_and_single_star_fn_ptrs(self):
        import ast

        from build_pynng import (
            EXCLUDE_PATTERNS_V2,
            NNG_V2_HEADERS,
            generate_cdef,
            generate_pyi,
        )

        v2_candidates: list[str] = []
        for root in _candidate_build_roots():
            v2_candidates.extend(
                glob.glob(os.path.join(root, "build", "*", "nng_v2_install", "include"))
            )
        if not v2_candidates:
            pytest.skip("nng v2 headers not found in build cache")
        v2_candidates.sort(key=lambda p: (_PY_TAG not in p, p))

        cdef, _ = generate_cdef(
            headers=NNG_V2_HEADERS,
            include_dir=v2_candidates[0],
            exclude_patterns=EXCLUDE_PATTERNS_V2,
        )
        lines = {line.strip() for line in cdef.splitlines()}
        assert "void * (*malloc_fn)(size_t);" in lines
        assert "void * (*calloc_fn)(size_t, size_t);" in lines
        assert "void (*free_fn)(void *, size_t);" in lines
        assert "nng_err nng_init(const nng_init_params * params);" in lines
        # Negative controls: no double-star function pointer fields or struct nng_init_params
        assert "void * (**malloc_fn)(size_t);" not in lines
        assert "typedef struct nng_init_params {" not in lines

        # Verify v2 .pyi stub matches runtime pynng._nng_v2.lib 1:1
        pyi_v2 = generate_pyi(
            headers=NNG_V2_HEADERS,
            include_dir=v2_candidates[0],
            exclude_patterns=EXCLUDE_PATTERNS_V2,
        )
        tree_v2 = ast.parse(pyi_v2)
        lib_cls_v2 = next(
            node
            for node in tree_v2.body
            if isinstance(node, ast.ClassDef) and node.name == "_Lib"
        )
        v2_pyi_members = {
            node.name for node in lib_cls_v2.body if isinstance(node, ast.FunctionDef)
        } | {
            node.target.id
            for node in lib_cls_v2.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        assert "NNG_OPT_SOCKNAME" not in v2_pyi_members
        assert "pynng_mpsc_queue_new" in v2_pyi_members
        assert "_async_complete" in v2_pyi_members
        try:
            import pynng._nng_v2 as nng_v2
        except ImportError:
            pass
        else:
            assert v2_pyi_members == set(dir(nng_v2.lib))


@_skip_no_headers
@_skip_no_headerkit
class TestGenerateCdef:
    """Test generate_cdef() from build_pynng against real nng headers."""

    @pytest.fixture(autouse=True)
    def _set_include_dir(self):
        old = os.environ.get("NNG_INCLUDE_DIR")
        os.environ["NNG_INCLUDE_DIR"] = _NNG_INCLUDE_DIR
        yield
        if old is None:
            os.environ.pop("NNG_INCLUDE_DIR", None)
        else:
            os.environ["NNG_INCLUDE_DIR"] = old

    def test_cdef_is_valid_cffi(self):
        """The generated cdef can be parsed by a fresh FFI without error."""
        from build_pynng import generate_cdef

        cdef, _headers = generate_cdef()
        test_ffi = __import__("cffi").FFI()
        # This will raise cffi.CDefError or cffi.FFIError if the cdef is bad
        test_ffi.cdef(cdef)

    def test_cdef_excludes_filtered_patterns(self):
        from build_pynng import generate_cdef

        cdef, _headers = generate_cdef()
        assert "nng_tls_config_pass" not in cdef
        assert "nng_tls_config_key" not in cdef
        # But other TLS functions should be present
        assert "nng_tls_config_alloc" in cdef


@_skip_no_headers
@_skip_no_headerkit
class TestUmbrellaHeader:
    """Test that the umbrella header logic includes expected components."""

    @pytest.fixture(autouse=True)
    def _set_include_dir(self):
        old = os.environ.get("NNG_INCLUDE_DIR")
        os.environ["NNG_INCLUDE_DIR"] = _NNG_INCLUDE_DIR
        yield
        if old is None:
            os.environ.pop("NNG_INCLUDE_DIR", None)
        else:
            os.environ["NNG_INCLUDE_DIR"] = old

    def test_all_existing_headers_are_included(self):
        """Verify generate_cdef() output contains types/functions from all NNG headers."""
        from build_pynng import NNG_HEADERS, generate_cdef

        existing = [
            h for h in NNG_HEADERS if os.path.exists(os.path.join(_NNG_INCLUDE_DIR, h))
        ]
        assert len(existing) > 0, "No NNG headers found"

        # The actual test: verify that generate_cdef() produces output that
        # includes declarations from across the header set, not just nng.h.
        cdef, _headers = generate_cdef()

        # Core nng.h types
        assert "nng_socket" in cdef, "Missing nng_socket from nng/nng.h"

        # Protocol-specific openers prove that protocol headers were included
        protocol_markers = {
            "nng/protocol/pair0/pair.h": "nng_pair0_open",
            "nng/protocol/pair1/pair.h": "nng_pair1_open",
            "nng/protocol/bus0/bus.h": "nng_bus0_open",
            "nng/protocol/reqrep0/req.h": "nng_req0_open",
            "nng/protocol/reqrep0/rep.h": "nng_rep0_open",
            "nng/protocol/pubsub0/pub.h": "nng_pub0_open",
            "nng/protocol/pubsub0/sub.h": "nng_sub0_open",
            "nng/protocol/pipeline0/push.h": "nng_push0_open",
            "nng/protocol/pipeline0/pull.h": "nng_pull0_open",
            "nng/protocol/survey0/survey.h": "nng_surveyor0_open",
            "nng/protocol/survey0/respond.h": "nng_respondent0_open",
        }
        for header, marker in protocol_markers.items():
            if header in existing:
                assert marker in cdef, (
                    f"Header {header} exists but {marker} missing from cdef"
                )

        # TLS header inclusion (if present)
        if "nng/supplemental/tls/tls.h" in existing:
            assert "nng_tls_config_alloc" in cdef, (
                "TLS header exists but nng_tls_config_alloc missing from cdef"
            )


# -- v2 CFFI module tests -----------------------------------------------------


@pytest.mark.nng_v2
class TestV2FFICoreTypes:
    """Verify that the v2 FFI module knows about core NNG types."""

    @pytest.fixture(autouse=True)
    def _import_v2(self):
        v2 = pytest.importorskip("pynng._nng_v2")
        self.ffi = v2.ffi
        self.lib = v2.lib

    @pytest.mark.parametrize(
        "type_name",
        [
            "nng_socket",
            "nng_pipe",
            "nng_aio",
            "nng_ctx",
            "nng_msg",
            "nng_dialer",
            "nng_listener",
        ],
    )
    def test_v2_ffi_knows_core_types(self, type_name):
        self.ffi.typeof(type_name)


@pytest.mark.nng_v2
class TestV2FFICoreFunctions:
    """Verify that all expected v2-specific functions exist."""

    @pytest.fixture(autouse=True)
    def _import_v2(self):
        v2 = pytest.importorskip("pynng._nng_v2")
        self.lib = v2.lib

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_init",
            "nng_fini",
            "nng_socket_close",
            "nng_socket_proto_id",
            "nng_socket_proto_name",
            "nng_socket_peer_id",
            "nng_socket_peer_name",
            "nng_socket_raw",
            "nng_socket_recv",
            "nng_socket_send",
            "nng_socket_get_recv_poll_fd",
            "nng_socket_get_send_poll_fd",
            "nng_sub0_socket_subscribe",
            "nng_sub0_socket_unsubscribe",
        ],
    )
    def test_v2_has_specific_functions(self, func_name):
        assert hasattr(self.lib, func_name)

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_pair0_open",
            "nng_pair1_open",
            "nng_req0_open",
            "nng_rep0_open",
            "nng_pub0_open",
            "nng_sub0_open",
            "nng_push0_open",
            "nng_pull0_open",
            "nng_bus0_open",
            "nng_surveyor0_open",
            "nng_respondent0_open",
        ],
    )
    def test_v2_has_protocol_openers(self, func_name):
        assert hasattr(self.lib, func_name)

    @pytest.mark.parametrize(
        "func_name",
        [
            "nng_send",
            "nng_aio_alloc",
            "nng_ctx_open",
            "nng_dial",
            "nng_listen",
            "nng_strerror",
            "nng_msg_alloc",
            "nng_msg_free",
            "nng_recvmsg",
            "nng_sendmsg",
        ],
    )
    def test_v2_has_core_functions(self, func_name):
        assert hasattr(self.lib, func_name)


@pytest.mark.nng_v2
class TestV2Differences:
    """Verify expected differences between v1 and v2 CFFI modules."""

    @pytest.fixture(autouse=True)
    def _import_both(self):
        self.v1 = pytest.importorskip("pynng._nng")
        self.v2 = pytest.importorskip("pynng._nng_v2")

    def test_v2_has_nng_init(self):
        assert hasattr(self.v2.lib, "nng_init")

    def test_v1_lacks_nng_init(self):
        assert not hasattr(self.v1.lib, "nng_init")

    def test_v2_has_socket_close(self):
        assert hasattr(self.v2.lib, "nng_socket_close")

    def test_v1_has_nng_close(self):
        assert hasattr(self.v1.lib, "nng_close")

    def test_v1_has_flag_alloc(self):
        assert hasattr(self.v1.lib, "NNG_FLAG_ALLOC")

    def test_v2_has_flag_nonblock(self):
        assert hasattr(self.v2.lib, "NNG_FLAG_NONBLOCK")


class TestPackagingAndBuildScript:
    """Verify PEP 508 metadata and build_pynng script execution hygiene."""

    def test_pyproject_requirements_are_valid_pep508(self):
        """Verify all pyproject.toml requirement strings parse cleanly under PEP 508."""
        import tomllib
        from packaging.requirements import Requirement

        pyproject_path = os.path.join(_PROJECT_ROOT, "pyproject.toml")
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)

        all_reqs = list(data["project"]["dependencies"]) + list(
            data["build-system"]["requires"]
        )
        for group_reqs in data["project"]["optional-dependencies"].values():
            all_reqs.extend(group_reqs)
        for req_str in all_reqs:
            Requirement(req_str)
        assert "headerkit" in {
            Requirement(req_str).name
            for req_str in data["project"]["optional-dependencies"]["codegen"]
        }
        assert "headerkit" not in {
            Requirement(req_str).name
            for req_str in data["project"]["optional-dependencies"]["dev"]
        }
        assert "headerkit" not in {
            Requirement(req_str).name for req_str in data["build-system"]["requires"]
        }

    def test_require_headerkit_raises_runtime_error_when_unavailable(self, monkeypatch):
        """Negative control: calling build functions without headerkit raises a clear RuntimeError."""
        import build_pynng

        monkeypatch.setattr(build_pynng, "_HAS_HEADERKIT", False)
        with pytest.raises(
            RuntimeError, match="headerkit \\(requires Python >= 3\\.11\\)"
        ):
            build_pynng._require_headerkit()

    @_skip_no_headers
    def test_build_pynng_executes_without_dunder_file_in_globals(self, monkeypatch):
        """Verify build_pynng.py runs cleanly via exec() when __file__ is absent from globals()."""
        assert _NNG_INCLUDE_DIR is not None
        monkeypatch.setenv("NNG_INCLUDE_DIR", _NNG_INCLUDE_DIR)
        monkeypatch.chdir(_PROJECT_ROOT)
        build_script = os.path.join(_PROJECT_ROOT, "build_pynng.py")
        pyi_path = os.path.join(_PROJECT_ROOT, "pynng", "_nng.pyi")
        prev_pyi: bytes | None = None
        if os.path.exists(pyi_path):
            with open(pyi_path, "rb") as f:
                prev_pyi = f.read()

        with open(build_script, encoding="utf-8") as f:
            source = f.read()

        globs: dict[str, object] = {"__name__": "gen-cffi-src"}
        compiled = compile(source, build_script, "exec")
        try:
            exec(compiled, globs, globs)  # noqa: S102
        finally:
            if prev_pyi is not None:
                with open(pyi_path, "wb") as f:
                    f.write(prev_pyi)
            elif os.path.exists(pyi_path):
                os.remove(pyi_path)

        assert "__file__" not in globs
        assert "ffibuilder" in globs
        assert globs["ffibuilder"] is not None


class TestTypingContracts:
    """Verify PEP 484 annotations, zero Any usage, stubs, and public __all__ exports."""

    def test_py_typed_marker_exists(self):
        """Verify PEP 561 py.typed marker exists in the pynng package directory."""
        py_typed_path = os.path.join(_PROJECT_ROOT, "pynng", "py.typed")
        assert os.path.isfile(py_typed_path)

    def test_all_python_modules_have_pep484_type_annotations(self):
        """Verify every function and method across all pynng Python modules has PEP 484 type annotations."""
        import ast
        import glob

        pynng_dir = os.path.join(_PROJECT_ROOT, "pynng")
        py_files = [
            path
            for path in sorted(
                glob.glob(os.path.join(pynng_dir, "**", "*.py"), recursive=True)
            )
            if not path.endswith("_version.py")
        ] + [os.path.join(_PROJECT_ROOT, "build_pynng.py")]
        assert py_files

        untyped: list[str] = []
        for path in py_files:
            rel_path = os.path.relpath(path, _PROJECT_ROOT)
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=rel_path)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.returns is None:
                        untyped.append(
                            f"{rel_path}:{node.lineno} {node.name} missing return annotation"
                        )
                    args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
                    if node.args.vararg is not None:
                        args.append(node.args.vararg)
                    if node.args.kwarg is not None:
                        args.append(node.args.kwarg)
                    for idx, arg in enumerate(args):
                        if idx == 0 and arg.arg in ("self", "cls"):
                            continue
                        if arg.annotation is None:
                            untyped.append(
                                f"{rel_path}:{node.lineno} {node.name}({arg.arg}) missing parameter annotation"
                            )

        assert untyped == []

    def test_zero_any_annotations_across_pynng(self):
        """Verify zero Any imports, zero | Any unions, and zero Any annotations across pynng (.py and .pyi)."""
        import ast
        import glob

        pynng_dir = os.path.join(_PROJECT_ROOT, "pynng")
        py_files = [
            path
            for path in sorted(
                glob.glob(os.path.join(pynng_dir, "**", "*.py"), recursive=True)
            )
            if not path.endswith("_version.py")
        ]
        pyi_files = sorted(
            glob.glob(os.path.join(pynng_dir, "**", "*.pyi"), recursive=True)
        )
        assert py_files
        assert pyi_files

        any_violations: list[str] = []
        for path in py_files + pyi_files:
            rel_path = os.path.relpath(path, _PROJECT_ROOT)
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=rel_path)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        if alias.name == "Any":
                            any_violations.append(
                                f"{rel_path}:{node.lineno} imports Any"
                            )
                elif isinstance(node, ast.Name) and node.id == "Any":
                    any_violations.append(f"{rel_path}:{node.lineno} references Any")

        assert any_violations == []

    @_skip_no_compiled_nng
    def test_protocol_sockets_have_explicit_init_parameters_without_kwargs(self):
        """Verify Socket and all 22 protocol classes in v1 and v2 expose explicit __init__ parameters and no **kwargs."""
        import inspect

        import pynng.nng as v1_nng

        protocol_classes = (
            "Socket",
            "Bus0",
            "Pair0",
            "Pair1",
            "Push0",
            "Pull0",
            "Pub0",
            "Sub0",
            "Req0",
            "Rep0",
            "Surveyor0",
            "Respondent0",
            "RawBus0",
            "RawPair0",
            "RawPair1",
            "RawPush0",
            "RawPull0",
            "RawPub0",
            "RawSub0",
            "RawReq0",
            "RawRep0",
            "RawSurveyor0",
            "RawRespondent0",
        )
        base_kwargs = {
            "dial",
            "listen",
            "recv_timeout",
            "send_timeout",
            "recv_buffer_size",
            "send_buffer_size",
            "recv_max_size",
            "reconnect_time_min",
            "reconnect_time_max",
            "opener",
            "raw",
            "block_on_dial",
            "async_backend",
            "tls_config",
        }
        extra_kwargs: dict[str, set[str]] = {
            "Pair1": {"polyamorous"},
            "RawPair1": {"polyamorous"},
            "Sub0": {"topics"},
            "RawSub0": {"topics"},
            "Req0": {"resend_time"},
            "RawReq0": {"resend_time"},
            "Surveyor0": {"survey_time"},
            "RawSurveyor0": {"survey_time"},
        }

        modules: list[tuple[object, bool]] = [(v1_nng, True)]
        try:
            import pynng.v2.nng as v2_nng

            modules.append((v2_nng, False))
        except ImportError:
            pass

        for mod, has_name in modules:
            for cls_name in protocol_classes:
                cls = getattr(mod, cls_name)
                sig = inspect.signature(cls.__init__)
                var_kw = [
                    p.name
                    for p in sig.parameters.values()
                    if p.kind is inspect.Parameter.VAR_KEYWORD
                ]
                assert var_kw == [], f"{mod.__name__}.{cls_name}.__init__ uses **kwargs"
                kwonly_names = {
                    p.name
                    for p in sig.parameters.values()
                    if p.kind is inspect.Parameter.KEYWORD_ONLY
                }
                expected = set(base_kwargs) | extra_kwargs.get(cls_name, set())
                if has_name:
                    expected.add("name")
                assert kwonly_names == expected, (
                    f"{mod.__name__}.{cls_name}.__init__ kwargs mismatch: "
                    f"{kwonly_names} != {expected}"
                )

    @_skip_no_compiled_nng
    def test_public_modules_define_explicit_all_exports(self):
        """Verify pynng, pynng.nng, pynng.v2, and pynng.v2.nng define explicit __all__ exports."""
        import pynng
        import pynng.nng

        for mod in (pynng, pynng.nng):
            assert hasattr(mod, "__all__")
            assert isinstance(mod.__all__, list)
            assert len(mod.__all__) > 0
            missing = [name for name in mod.__all__ if not hasattr(mod, name)]
            assert missing == [], (
                f"Missing attributes in {mod.__name__}.__all__: {missing}"
            )

        for required in (
            "__version__",
            "lib",
            "ffi",
            "Socket",
            "Pair0",
            "Req0",
            "Rep0",
            "PipeEvent",
            "PipeEventStream",
            "Request",
            "nng_fini",
            "nng_fini_at_exit",
        ):
            assert required in pynng.__all__

        try:
            import pynng.v2
            import pynng.v2.nng
        except ImportError:
            return

        for mod in (pynng.v2, pynng.v2.nng):
            assert hasattr(mod, "__all__")
            assert isinstance(mod.__all__, list)
            assert len(mod.__all__) > 0
            missing = [name for name in mod.__all__ if not hasattr(mod, name)]
            assert missing == [], (
                f"Missing attributes in {mod.__name__}.__all__: {missing}"
            )

        for required in (
            "__version__",
            "lib",
            "ffi",
            "Socket",
            "Pair0",
            "Req0",
            "Rep0",
            "PipeEvent",
            "PipeEventStream",
            "Request",
            "nng_fini",
            "nng_fini_at_exit",
        ):
            assert required in pynng.v2.__all__
        assert "nng_fini" in pynng.v2.nng.__all__
        assert "nng_fini_at_exit" in pynng.v2.nng.__all__

    def test_committed_pyi_stubs_match_runtime_and_resist_partial_overwrite(
        self, monkeypatch, tmp_path
    ):
        """Verify pynng/_nng.pyi and pynng/_nng_v2.pyi match runtime and resist partial-TLS overwrites."""
        import ast

        import build_pynng

        v1_pyi_path = os.path.join(_PROJECT_ROOT, "pynng", "_nng.pyi")
        v2_pyi_path = os.path.join(_PROJECT_ROOT, "pynng", "_nng_v2.pyi")
        assert os.path.isfile(v1_pyi_path)
        assert os.path.isfile(v2_pyi_path)

        with open(v1_pyi_path, encoding="utf-8") as f:
            v1_pyi_text = f.read()
        with open(v2_pyi_path, encoding="utf-8") as f:
            v2_pyi_text = f.read()

        v1_tree = ast.parse(v1_pyi_text, filename="pynng/_nng.pyi")
        v2_tree = ast.parse(v2_pyi_text, filename="pynng/_nng_v2.pyi")

        def _extract_lib_members(tree: ast.Module) -> set[str]:
            lib_cls = next(
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == "_Lib"
            )
            return {
                node.name for node in lib_cls.body if isinstance(node, ast.FunctionDef)
            } | {
                node.target.id
                for node in lib_cls.body
                if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
            }

        v1_members = _extract_lib_members(v1_tree)
        v2_members = _extract_lib_members(v2_tree)
        assert "NNG_TLS_AUTH_MODE_NONE" in v1_members
        assert "nng_tls_config_psk" in v1_members
        assert "NNG_TLS_AUTH_MODE_NONE" in v2_members
        assert "NNG_TLS_1_2" in v2_members

        if _has_compiled_nng:
            assert v1_members == set(dir(lib))
        try:
            import pynng._nng_v2 as nng_v2

            assert v2_members == set(dir(nng_v2.lib))
        except ImportError:
            pass

        if _NNG_INCLUDE_DIR is not None and build_pynng._HAS_HEADERKIT:
            pyi_no_tls = build_pynng.generate_pyi(
                include_dir=_NNG_INCLUDE_DIR,
                tls_enabled=False,
            )
            no_tls_members = _extract_lib_members(ast.parse(pyi_no_tls))
            assert "nng_tls_config_psk" not in no_tls_members

            # Verify partial build (tls_enabled=False) does not overwrite an existing .pyi stub
            fake_pkg_dir = tmp_path / "pynng"
            fake_pkg_dir.mkdir()
            fake_stub = fake_pkg_dir / "_nng.pyi"
            sentinel = "# existing full stub\n"
            fake_stub.write_text(sentinel, encoding="utf-8")
            with pytest.MonkeyPatch.context() as mp_stub:
                mp_stub.setattr(build_pynng, "_SCRIPT_DIR", str(tmp_path))
                mp_stub.setenv("PYNNG_USE_CACHED_CDEF", "0")
                build_pynng._build_ffi(
                    module_name="pynng._nng",
                    include_dir=_NNG_INCLUDE_DIR,
                    tls_enabled=False,
                )
                assert fake_stub.read_text(encoding="utf-8") == sentinel

                # Verify older headerkit output containing Any does not overwrite an existing .pyi stub
                mp_stub.setattr(
                    build_pynng,
                    "generate_pyi",
                    lambda *args, **kwargs: "from typing import Any\nffi: Any\n",
                )
                build_pynng._build_ffi(
                    module_name="pynng._nng",
                    include_dir=_NNG_INCLUDE_DIR,
                    tls_enabled=True,
                )
                assert fake_stub.read_text(encoding="utf-8") == sentinel

    def test_mypy_strict_and_pyright_pass_with_zero_issues(self, tmp_path):
        """Verify mypy --strict and pyright pass with zero errors on pynng and consumer code."""
        import subprocess
        import textwrap

        pytest.importorskip("mypy")
        pytest.importorskip("pyright")

        mypy_res = subprocess.run(
            [sys.executable, "-m", "mypy", "--strict", "pynng", "build_pynng.py"],
            cwd=_PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert mypy_res.returncode == 0, (
            f"mypy --strict failed:\n{mypy_res.stdout}\n{mypy_res.stderr}"
        )
        assert "Success: no issues found" in mypy_res.stdout

        pyright_res = subprocess.run(
            [
                sys.executable,
                "-m",
                "pyright",
                "--pythonpath",
                sys.executable,
                "pynng",
            ],
            cwd=_PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert pyright_res.returncode == 0, (
            f"pyright failed:\n{pyright_res.stdout}\n{pyright_res.stderr}"
        )
        assert "0 errors, 0 warnings, 0 informations" in pyright_res.stdout

        valid_consumer = tmp_path / "valid_consumer.py"
        valid_consumer.write_text(
            textwrap.dedent(
                """\
                from __future__ import annotations
                import pynng
                import pynng.v2 as v2
                from pynng._base import MsOption, PointerOption, ReadOnlyIntOption, SockAddrOption

                desc_proto: ReadOnlyIntOption = pynng.Socket.protocol
                desc_timeout: MsOption = pynng.Socket.recv_timeout
                desc_tls: PointerOption = pynng.Socket.tls_config
                desc_addr: SockAddrOption = pynng.Dialer.local_address

                async def exercise_types(req: pynng.Request) -> None:
                    def on_v1_pipe(p: pynng.Pipe) -> None:
                        _ = p.protocol_name

                    def on_v2_pipe(p: v2.Pipe) -> None:
                        _ = p.scheme

                    with pynng.Pair0(listen="inproc://t1", name=b"bname") as s1:
                        proto: int = s1.protocol
                        s1.name = b"updated"
                        s1.name = "updated-str"
                        s1.add_pre_pipe_connect_cb(on_v1_pipe)
                        s1.add_post_pipe_connect_cb(on_v1_pipe)
                        s1.add_post_pipe_remove_cb(on_v1_pipe)
                        s1.remove_pre_pipe_connect_cb(on_v1_pipe)
                        s1.remove_post_pipe_connect_cb(on_v1_pipe)
                        s1.remove_post_pipe_remove_cb(on_v1_pipe)
                        async with s1.pipe_events() as v1_events:
                            async for ev in v1_events:
                                v1_pipe: pynng.Pipe = ev.pipe
                                _ = v1_pipe.protocol_name
                        with s1.listen("inproc://t2") as listener:
                            lsock: pynng.Socket = listener.socket
                            _ = lsock.protocol
                        with s1.dial("inproc://t1") as dialer:
                            dsock: pynng.Socket = dialer.socket
                            _ = dsock.protocol
                        msg = pynng.Message(b"hello")
                        msg2: pynng.Message = msg.copy()
                        msg3: pynng.Message = msg.dup()
                        _ = (proto, msg2, msg3)

                    with v2.Pair0(listen="inproc://v2_t1") as vs1:
                        vs1.add_pre_pipe_connect_cb(on_v2_pipe)
                        vs1.add_post_pipe_connect_cb(on_v2_pipe)
                        vs1.add_post_pipe_remove_cb(on_v2_pipe)
                        vs1.remove_pre_pipe_connect_cb(on_v2_pipe)
                        vs1.remove_post_pipe_connect_cb(on_v2_pipe)
                        vs1.remove_post_pipe_remove_cb(on_v2_pipe)
                        async with vs1.pipe_events() as v2_events:
                            async for vev in v2_events:
                                v2_pipe: v2.Pipe = vev.pipe
                                _ = v2_pipe.scheme
                        with vs1.listen("inproc://v2_t2") as vlistener:
                            vlsock: v2.Socket = vlistener.socket
                            _ = vlsock.protocol
                        vmsg = v2.Message(b"hello")
                        vmsg2: v2.Message = vmsg.copy()
                        _ = vmsg2

                    async with v2.Rep0Service("inproc://v2_svc") as svc:
                        svc_typed: v2.Rep0Service = svc
                        _ = svc_typed

                    await req.reply(bytearray(b"ok"))
                    await req.reply(memoryview(b"ok"))
                    _ = v2.nng.nng_fini
                    _ = v2.nng.nng_fini_at_exit
                """
            ),
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["MYPYPATH"] = _PROJECT_ROOT
        env["PYTHONPATH"] = _PROJECT_ROOT

        valid_mypy = subprocess.run(
            [sys.executable, "-m", "mypy", "--strict", str(valid_consumer)],
            cwd=_PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert valid_mypy.returncode == 0, (
            f"valid_consumer mypy failed:\n{valid_mypy.stdout}\n{valid_mypy.stderr}"
        )

        import json

        pipe_cb_consumer = tmp_path / "pipe_cb_consumer.py"
        pipe_cb_consumer.write_text(
            textwrap.dedent(
                """\
                from __future__ import annotations
                import pynng
                import pynng.v2 as v2

                async def exercise_pipe_callbacks() -> None:
                    def on_v1_pipe(p: pynng.Pipe) -> None:
                        _ = p.protocol_name

                    def on_v2_pipe(p: v2.Pipe) -> None:
                        _ = p.scheme

                    unparam_ev1: pynng.PipeEvent
                    unparam_st1: pynng.PipeEventStream
                    unparam_ev2: v2.PipeEvent
                    unparam_st2: v2.PipeEventStream

                    with pynng.Pair0(listen="inproc://t1", name=b"bname") as s1:
                        s1.add_pre_pipe_connect_cb(on_v1_pipe)
                        s1.add_post_pipe_connect_cb(on_v1_pipe)
                        s1.add_post_pipe_remove_cb(on_v1_pipe)
                        s1.add_post_pipe_connect_cb(lambda p: p.url)
                        s1.remove_pre_pipe_connect_cb(on_v1_pipe)
                        s1.remove_post_pipe_connect_cb(on_v1_pipe)
                        s1.remove_post_pipe_remove_cb(on_v1_pipe)
                        unparam_st1 = s1.pipe_events()
                        async with unparam_st1 as v1_events:
                            async for ev in v1_events:
                                unparam_ev1 = ev
                                v1_pipe: pynng.Pipe = ev.pipe
                                _ = v1_pipe.protocol_name
                                p1, et1 = ev
                                p1.close()
                                ev[0].close()
                                _ = (
                                    et1,
                                    ev[1],
                                    ev[0].url,
                                    ev._asdict(),
                                    ev._replace(event_type="remove"),
                                    ev._fields,
                                    ev._field_defaults,
                                )
                                match ev:
                                    case pynng.PipeEvent(mp1, met1):
                                        _ = (mp1.url, met1)

                    with v2.Pair0(listen="inproc://v2_t1") as vs1:
                        vs1.add_pre_pipe_connect_cb(on_v2_pipe)
                        vs1.add_post_pipe_connect_cb(on_v2_pipe)
                        vs1.add_post_pipe_remove_cb(on_v2_pipe)
                        vs1.add_post_pipe_connect_cb(lambda p: p.scheme)
                        vs1.remove_pre_pipe_connect_cb(on_v2_pipe)
                        vs1.remove_post_pipe_connect_cb(on_v2_pipe)
                        vs1.remove_post_pipe_remove_cb(on_v2_pipe)
                        unparam_st2 = vs1.pipe_events()
                        async with unparam_st2 as v2_events:
                            async for vev in v2_events:
                                unparam_ev2 = vev
                                v2_pipe: v2.Pipe = vev.pipe
                                _ = v2_pipe.scheme
                                p2, et2 = vev
                                p2.close()
                                vev[0].close()
                                _ = (
                                    et2,
                                    vev[1],
                                    vev[0].scheme,
                                    vev._asdict(),
                                    vev._replace(event_type="post_add"),
                                    vev._fields,
                                    vev._field_defaults,
                                )
                                match vev:
                                    case v2.PipeEvent(mp2, met2):
                                        _ = (mp2.scheme, met2)
                """
            ),
            encoding="utf-8",
        )
        pipe_cb_mypy = subprocess.run(
            [sys.executable, "-m", "mypy", "--strict", str(pipe_cb_consumer)],
            cwd=_PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert pipe_cb_mypy.returncode == 0, (
            f"pipe_cb_consumer mypy failed:\n{pipe_cb_mypy.stdout}\n{pipe_cb_mypy.stderr}"
        )
        pyright_config = tmp_path / "pyrightconfig.json"
        pyright_config.write_text(
            json.dumps({"extraPaths": [_PROJECT_ROOT]}),
            encoding="utf-8",
        )
        valid_pyright = subprocess.run(
            [
                sys.executable,
                "-m",
                "pyright",
                "-p",
                str(pyright_config),
                "--pythonpath",
                sys.executable,
                str(pipe_cb_consumer),
            ],
            cwd=_PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert valid_pyright.returncode == 0, (
            f"valid_consumer pyright failed:\n{valid_pyright.stdout}\n{valid_pyright.stderr}"
        )

        invalid_consumer = tmp_path / "invalid_consumer.py"
        invalid_consumer.write_text(
            textwrap.dedent(
                """\
                import pynng
                import pynng.v2 as v2

                def bad(s: pynng.Pair0, d: pynng.Dialer, vd: v2.Dialer) -> None:
                    s.protocol = 1
                    s.raw = True
                    d.url = "tcp://127.0.0.1:80"
                    _ = s.tls_config
                    _ = vd.tcp_nodelay
                """
            ),
            encoding="utf-8",
        )
        invalid_mypy = subprocess.run(
            [sys.executable, "-m", "mypy", "--strict", str(invalid_consumer)],
            cwd=_PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert invalid_mypy.returncode != 0
        assert invalid_mypy.stdout.count("error:") == 5

    @_skip_no_compiled_nng
    def test_option_descriptors_and_v1_v2_runtime_contracts(self):
        """Verify runtime option descriptor behavior, sync endpoint context managers, and v1/v2 separation."""
        import pynng
        from pynng._base import (
            MsOption,
            PointerOption,
            ReadOnlyBooleanOption,
            ReadOnlyIntOption,
            ReadOnlyStringOption,
            SockAddrOption,
        )

        # Class-level descriptor access returns the descriptor object itself
        assert isinstance(pynng.Socket.recv_timeout, MsOption)
        assert isinstance(pynng.Socket.raw, ReadOnlyBooleanOption)
        assert isinstance(pynng.Socket.protocol, ReadOnlyIntOption)
        assert isinstance(pynng.Socket.protocol_name, ReadOnlyStringOption)
        assert isinstance(pynng.Socket.tls_config, PointerOption)
        assert isinstance(pynng.Dialer.local_address, SockAddrOption)
        assert isinstance(pynng.Dialer.url, ReadOnlyStringOption)
        assert isinstance(pynng.Pipe.local_address, SockAddrOption)

        with pynng.Pair0() as sock:
            sock.name = b"bytes-sock-name"
            assert sock.name == "bytes-sock-name"

            # Read-only options raise TypeError on write
            with pytest.raises(TypeError, match="readonly"):
                sock.protocol = 1  # type: ignore[misc]
            with pytest.raises(TypeError, match="readonly"):
                sock.raw = True  # type: ignore[misc]
            with pytest.raises(TypeError, match="readonly"):
                sock.recv_fd = 1  # type: ignore[misc]

            # Write-only PointerOption raises TypeError on instance read
            with pytest.raises(TypeError, match="write-only"):
                _ = sock.tls_config  # type: ignore[arg-type]

            # Synchronous context manager on Listener and Dialer
            with sock.listen("inproc://sync-cm-test") as listener:
                assert listener.id > 0
                assert listener.socket is sock
                with pytest.raises(TypeError, match="readonly"):
                    listener.url = "inproc://other"  # type: ignore[misc]
                with pynng.Pair0() as client:
                    with client.dial("inproc://sync-cm-test") as dialer:
                        assert dialer.id > 0
                        assert dialer.socket is client
                    assert client.dialers == ()
            assert sock.listeners == ()

            msg = pynng.Message(b"abc")
            dup_msg = msg.copy()
            assert isinstance(dup_msg, pynng.Message)
            assert dup_msg.bytes == b"abc"

        try:
            import pynng.v2.nng as v2_nng
            from pynng import v2
        except ImportError:
            return

        # v1-only option descriptors are not inherited by v2.Dialer, v2.Listener, or v2.Pipe
        for v1_only_attr in (
            "tcp_nodelay",
            "tcp_keepalive",
            "reconnect_time_min",
            "reconnect_time_max",
            "recv_max_size",
            "peer",
            "peer_name",
        ):
            assert not hasattr(v2.Dialer, v1_only_attr)
            assert not hasattr(v2.Listener, v1_only_attr)

        for v1_only_pipe_attr in (
            "url",
            "protocol",
            "protocol_name",
            "peer",
            "peer_name",
        ):
            assert not hasattr(v2.Pipe, v1_only_pipe_attr)

        # v2.nng_fini_at_exit forwards to v2.nng.nng_fini_at_exit
        orig_flag = v2_nng.nng_fini_at_exit
        try:
            v2.nng_fini_at_exit = True
            assert v2_nng.nng_fini_at_exit is True
            v2_nng.nng_fini_at_exit = False
            assert v2.nng_fini_at_exit is False
        finally:
            v2_nng.nng_fini_at_exit = orig_flag

    @_skip_no_compiled_nng
    def test_pipe_event_namedtuple_runtime(self):
        """Verify PipeEvent runtime tuple/NamedTuple behavior for v1 and v2."""
        import pynng
        from pynng import _base

        assert pynng.PipeEvent is not _base.PipeEvent
        assert pynng.PipeEvent._fields == ("pipe", "event_type")
        assert pynng.PipeEvent._field_defaults == {}

        with (
            pynng.Pair0(listen="inproc://pipe-ev-tuple-v1") as s1,
            pynng.Pair0(dial="inproc://pipe-ev-tuple-v1") as c1,
        ):
            c1.send(b"ping")
            assert s1.recv() == b"ping"
            v1_pipe = s1.pipes[0]
            ev1 = pynng.PipeEvent(v1_pipe, "post_add")
            assert isinstance(ev1, tuple)
            assert isinstance(ev1, pynng.PipeEvent)
            assert isinstance(ev1, _base.PipeEvent)
            assert len(ev1) == 2
            p_unpacked, et_unpacked = ev1
            assert p_unpacked is v1_pipe
            assert et_unpacked == "post_add"
            assert ev1[0] is v1_pipe
            assert ev1[1] == "post_add"
            assert ev1.pipe is v1_pipe
            assert ev1.event_type == "post_add"
            assert ev1._asdict() == {"pipe": v1_pipe, "event_type": "post_add"}
            assert ev1._replace(event_type="remove") == pynng.PipeEvent(
                v1_pipe, "remove"
            )
            match ev1:
                case pynng.PipeEvent(mp1, met1):
                    assert mp1 is v1_pipe
                    assert met1 == "post_add"
                case _:
                    pytest.fail("PipeEvent positional pattern match failed")

        try:
            from pynng import v2
        except ImportError:
            v2 = None  # type: ignore[assignment]

        if v2 is not None:
            assert v2.PipeEvent is not _base.PipeEvent
            assert pynng.PipeEvent is not v2.PipeEvent
            assert v2.PipeEvent._fields == ("pipe", "event_type")
            assert v2.PipeEvent._field_defaults == {}
            with (
                v2.Pair0(listen="inproc://pipe-ev-tuple-v2") as s2,
                v2.Pair0(dial="inproc://pipe-ev-tuple-v2") as c2,
            ):
                c2.send(b"ping")
                assert s2.recv() == b"ping"
                v2_pipe = s2.pipes[0]
                ev2 = v2.PipeEvent(v2_pipe, "remove")
                assert isinstance(ev2, tuple)
                assert isinstance(ev2, v2.PipeEvent)
                assert isinstance(ev2, _base.PipeEvent)
                assert not isinstance(ev2, pynng.PipeEvent)
                assert len(ev2) == 2
                p2_unpacked, et2_unpacked = ev2
                assert p2_unpacked is v2_pipe
                assert et2_unpacked == "remove"
                assert ev2[0] is v2_pipe
                assert ev2[1] == "remove"
                assert ev2.pipe is v2_pipe
                assert ev2.event_type == "remove"
                assert ev2._asdict() == {"pipe": v2_pipe, "event_type": "remove"}
                assert ev2._replace(event_type="post_add") == v2.PipeEvent(
                    v2_pipe, "post_add"
                )
                match ev2:
                    case v2.PipeEvent(mp2, met2):
                        assert mp2 is v2_pipe
                        assert met2 == "remove"
                    case _:
                        pytest.fail("v2.PipeEvent positional pattern match failed")


def _extract_cdef_version(cdef_text: str) -> tuple[int, int, int]:
    import re

    m_maj = re.search(r"^#define NNG_MAJOR_VERSION\s+(\d+)$", cdef_text, re.MULTILINE)
    m_min = re.search(r"^#define NNG_MINOR_VERSION\s+(\d+)$", cdef_text, re.MULTILINE)
    m_pat = re.search(r"^#define NNG_PATCH_VERSION\s+(\d+)$", cdef_text, re.MULTILINE)
    assert m_maj is not None and m_min is not None and m_pat is not None
    return (int(m_maj.group(1)), int(m_min.group(1)), int(m_pat.group(1)))


def _extract_pyi_version(pyi_text: str) -> tuple[int, int, int]:
    import re

    m_maj = re.search(
        r"^\s*NNG_MAJOR_VERSION:\s*int\s*=\s*(\d+)$", pyi_text, re.MULTILINE
    )
    m_min = re.search(
        r"^\s*NNG_MINOR_VERSION:\s*int\s*=\s*(\d+)$", pyi_text, re.MULTILINE
    )
    m_pat = re.search(
        r"^\s*NNG_PATCH_VERSION:\s*int\s*=\s*(\d+)$", pyi_text, re.MULTILINE
    )
    assert m_maj is not None and m_min is not None and m_pat is not None
    return (int(m_maj.group(1)), int(m_min.group(1)), int(m_pat.group(1)))


def _find_v2_include_dir() -> tuple[str | None, tuple[int, int, int]]:
    import pathlib
    import re

    v2_candidates: list[str] = []
    for root in _candidate_build_roots():
        v2_candidates.extend(
            glob.glob(os.path.join(root, "build", "*", "nng_v2_install", "include"))
        )
    if v2_candidates:
        v2_candidates.sort(key=lambda p: (_PY_TAG not in p, p))
        v2_inc = v2_candidates[0]
        v2_nng_h_path = pathlib.Path(v2_inc, "nng", "nng.h")
        return v2_inc, _extract_cdef_version(v2_nng_h_path.read_text(encoding="utf-8"))

    cmake_text = pathlib.Path(_PROJECT_ROOT, "CMakeLists.txt").read_text(
        encoding="utf-8"
    )
    m_v2_rev = re.search(r'set\(NNG_V2_REV\s+"v(\d+)\.(\d+)\.(\d+)"', cmake_text)
    assert m_v2_rev is not None
    return None, (
        int(m_v2_rev.group(1)),
        int(m_v2_rev.group(2)),
        int(m_v2_rev.group(3)),
    )


class TestCachedCdef:
    """Verify cached pynng._nng_cdef parity, opt-in refresh, and headerkit-free builds."""

    @_skip_no_headers
    def test_cached_cdef_and_pyi_versions_match_headers(self):
        import pathlib

        from pynng._nng_cdef import (
            CDEF_V1_NO_TLS,
            CDEF_V1_TLS,
            CDEF_V2_NO_TLS,
            CDEF_V2_TLS,
        )

        assert _NNG_INCLUDE_DIR is not None
        _, expected_v2_ver = _find_v2_include_dir()
        v1_pyi_text = pathlib.Path(_PROJECT_ROOT, "pynng", "_nng.pyi").read_text(
            encoding="utf-8"
        )
        v2_pyi_text = pathlib.Path(_PROJECT_ROOT, "pynng", "_nng_v2.pyi").read_text(
            encoding="utf-8"
        )
        # Note: upstream nanomsg/nng v1.12.5 defines NNG_PATCH_VERSION 4 in include/nng/nng.h;
        # CFFI verifies cdef #define integers against the C preprocessor value in nng.h.
        nng_h_path = pathlib.Path(_NNG_INCLUDE_DIR, "nng", "nng.h")
        expected_v1_ver = _extract_cdef_version(nng_h_path.read_text(encoding="utf-8"))
        assert _extract_cdef_version(CDEF_V1_TLS) == expected_v1_ver
        assert _extract_cdef_version(CDEF_V1_NO_TLS) == expected_v1_ver
        assert _extract_pyi_version(v1_pyi_text) == expected_v1_ver
        if _has_compiled_nng and lib is not None:
            assert (
                lib.NNG_MAJOR_VERSION,
                lib.NNG_MINOR_VERSION,
                lib.NNG_PATCH_VERSION,
            ) == expected_v1_ver
        assert _extract_cdef_version(CDEF_V2_TLS) == expected_v2_ver
        assert _extract_cdef_version(CDEF_V2_NO_TLS) == expected_v2_ver
        assert _extract_pyi_version(v2_pyi_text) == expected_v2_ver

    @_skip_no_headers
    @_skip_no_headerkit
    def test_cached_cdef_matches_live_headerkit_output(self):
        from pynng._nng_cdef import get_cached_cdef

        assert _NNG_INCLUDE_DIR is not None
        v2_inc, _ = _find_v2_include_dir()

        live_v1_tls, live_h1_tls = build_pynng.generate_cdef(
            headers=build_pynng.NNG_V1_HEADERS,
            include_dir=_NNG_INCLUDE_DIR,
            exclude_patterns=build_pynng.EXCLUDE_PATTERNS,
        )
        live_v1_notls, live_h1_notls = build_pynng.generate_cdef(
            headers=build_pynng.NNG_V1_HEADERS,
            include_dir=_NNG_INCLUDE_DIR,
            exclude_patterns=list(build_pynng.EXCLUDE_PATTERNS)
            + build_pynng.EXCLUDE_PATTERNS_NO_TLS,
        )
        cached_v1_tls, cached_h1_tls = get_cached_cdef("pynng._nng", tls_enabled=True)
        cached_v1_notls, cached_h1_notls = get_cached_cdef(
            "pynng._nng", tls_enabled=False
        )
        assert (cached_v1_tls, cached_h1_tls) == (live_v1_tls, live_h1_tls)
        assert (cached_v1_notls, cached_h1_notls) == (live_v1_notls, live_h1_notls)

        if v2_inc is not None:
            live_v2_tls, live_h2_tls = build_pynng.generate_cdef(
                headers=build_pynng.NNG_V2_HEADERS,
                include_dir=v2_inc,
                exclude_patterns=build_pynng.EXCLUDE_PATTERNS_V2,
            )
            live_v2_notls, live_h2_notls = build_pynng.generate_cdef(
                headers=build_pynng.NNG_V2_HEADERS,
                include_dir=v2_inc,
                exclude_patterns=list(build_pynng.EXCLUDE_PATTERNS_V2)
                + build_pynng.EXCLUDE_PATTERNS_NO_TLS,
            )
            cached_v2_tls, cached_h2_tls = get_cached_cdef(
                "pynng._nng_v2", tls_enabled=True
            )
            cached_v2_notls, cached_h2_notls = get_cached_cdef(
                "pynng._nng_v2", tls_enabled=False
            )
            assert (cached_v2_tls, cached_h2_tls) == (live_v2_tls, live_h2_tls)
            assert (cached_v2_notls, cached_h2_notls) == (live_v2_notls, live_h2_notls)

    @_skip_no_headers
    @_skip_no_headerkit
    def test_build_ffi_refreshes_cached_cdef_only_when_opted_in(self, tmp_path):
        import pathlib

        assert _NNG_INCLUDE_DIR is not None
        v2_inc, expected_v2_ver = _find_v2_include_dir()
        nng_h_path = pathlib.Path(_NNG_INCLUDE_DIR, "nng", "nng.h")
        expected_v1_ver = _extract_cdef_version(nng_h_path.read_text(encoding="utf-8"))

        canonical_cdef_path = pathlib.Path(_PROJECT_ROOT, "pynng", "_nng_cdef.py")
        canonical_cdef_text = canonical_cdef_path.read_text(encoding="utf-8")
        stale_cdef_text = canonical_cdef_text.replace(
            "CDEF_V1_TLS: str = "
            f"'#define NNG_MAJOR_VERSION {expected_v1_ver[0]}\\n"
            f"#define NNG_MINOR_VERSION {expected_v1_ver[1]}\\n"
            f"#define NNG_PATCH_VERSION {expected_v1_ver[2]}",
            "CDEF_V1_TLS: str = "
            f"'#define NNG_MAJOR_VERSION {expected_v1_ver[0]}\\n"
            f"#define NNG_MINOR_VERSION {expected_v1_ver[1]}\\n"
            "#define NNG_PATCH_VERSION 99999",
            1,
        ).replace(
            "CDEF_V1_NO_TLS: str = "
            f"'#define NNG_MAJOR_VERSION {expected_v1_ver[0]}\\n"
            f"#define NNG_MINOR_VERSION {expected_v1_ver[1]}\\n"
            f"#define NNG_PATCH_VERSION {expected_v1_ver[2]}",
            "CDEF_V1_NO_TLS: str = "
            f"'#define NNG_MAJOR_VERSION {expected_v1_ver[0]}\\n"
            f"#define NNG_MINOR_VERSION {expected_v1_ver[1]}\\n"
            "#define NNG_PATCH_VERSION 99999",
            1,
        )
        assert stale_cdef_text != canonical_cdef_text

        temp_pkg_dir = tmp_path / "refresh_pkg" / "pynng"
        temp_pkg_dir.mkdir(parents=True)
        temp_cdef_path = temp_pkg_dir / "_nng_cdef.py"
        temp_cdef_path.write_text(stale_cdef_text, encoding="utf-8")

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(build_pynng, "_SCRIPT_DIR", str(tmp_path / "refresh_pkg"))
            mp.delenv("PYNNG_USE_CACHED_CDEF", raising=False)
            build_pynng._build_ffi(
                module_name="pynng._nng",
                include_dir=_NNG_INCLUDE_DIR,
                tls_enabled=True,
            )
            assert temp_cdef_path.read_text(encoding="utf-8") == stale_cdef_text

            mp.setenv("PYNNG_USE_CACHED_CDEF", "1")
            build_pynng._build_ffi(
                module_name="pynng._nng",
                include_dir=_NNG_INCLUDE_DIR,
                tls_enabled=True,
            )
            assert temp_cdef_path.read_text(encoding="utf-8") == stale_cdef_text

            mp.setenv("PYNNG_USE_CACHED_CDEF", "0")
            build_pynng._build_ffi(
                module_name="pynng._nng",
                include_dir=_NNG_INCLUDE_DIR,
                tls_enabled=False,
            )
            assert temp_cdef_path.read_text(encoding="utf-8") == canonical_cdef_text

        if v2_inc is not None:
            stale_v2_cdef_text = canonical_cdef_text.replace(
                "CDEF_V2_TLS: str = "
                f"'#define NNG_MAJOR_VERSION {expected_v2_ver[0]}\\n"
                f"#define NNG_MINOR_VERSION {expected_v2_ver[1]}\\n"
                f"#define NNG_PATCH_VERSION {expected_v2_ver[2]}",
                "CDEF_V2_TLS: str = "
                f"'#define NNG_MAJOR_VERSION {expected_v2_ver[0]}\\n"
                f"#define NNG_MINOR_VERSION {expected_v2_ver[1]}\\n"
                "#define NNG_PATCH_VERSION 99999",
                1,
            ).replace(
                "CDEF_V2_NO_TLS: str = "
                f"'#define NNG_MAJOR_VERSION {expected_v2_ver[0]}\\n"
                f"#define NNG_MINOR_VERSION {expected_v2_ver[1]}\\n"
                f"#define NNG_PATCH_VERSION {expected_v2_ver[2]}",
                "CDEF_V2_NO_TLS: str = "
                f"'#define NNG_MAJOR_VERSION {expected_v2_ver[0]}\\n"
                f"#define NNG_MINOR_VERSION {expected_v2_ver[1]}\\n"
                "#define NNG_PATCH_VERSION 99999",
                1,
            )
            assert stale_v2_cdef_text != canonical_cdef_text
            temp_cdef_path.write_text(stale_v2_cdef_text, encoding="utf-8")
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr(build_pynng, "_SCRIPT_DIR", str(tmp_path / "refresh_pkg"))
                mp.setenv("PYNNG_USE_CACHED_CDEF", "0")
                build_pynng._build_ffi(
                    module_name="pynng._nng_v2",
                    include_dir=v2_inc,
                    tls_enabled=True,
                )
                assert temp_cdef_path.read_text(encoding="utf-8") == canonical_cdef_text

    @_skip_no_headers
    def test_build_ffi_emits_c_sources_without_headerkit(self, monkeypatch, tmp_path):
        """Simulate building without headerkit / libclang and before CFFI extensions compile."""
        import subprocess

        assert _NNG_INCLUDE_DIR is not None
        monkeypatch.setattr(build_pynng, "_HAS_HEADERKIT", False)
        monkeypatch.setattr(build_pynng, "get_backend", None)
        monkeypatch.delitem(sys.modules, "pynng", raising=False)
        monkeypatch.delitem(sys.modules, "pynng.v2", raising=False)
        monkeypatch.delitem(sys.modules, "pynng._nng_cdef", raising=False)
        monkeypatch.setitem(sys.modules, "pynng._nng", None)
        monkeypatch.setitem(sys.modules, "pynng._nng_v2", None)
        ffi_v1 = build_pynng._build_ffi(
            module_name="pynng._nng",
            include_dir=_NNG_INCLUDE_DIR,
            tls_enabled=True,
        )
        ffi_v2 = build_pynng._build_ffi(
            module_name="pynng._nng_v2",
            include_dir=_NNG_INCLUDE_DIR,
            tls_enabled=True,
        )
        c_v1 = tmp_path / "_nng.c"
        c_v2 = tmp_path / "_nng_v2.c"
        ffi_v1.emit_c_code(str(c_v1))
        ffi_v2.emit_c_code(str(c_v2))
        assert c_v1.is_file() and c_v1.stat().st_size > 10000
        assert c_v2.is_file() and c_v2.stat().st_size > 10000

        for mod_name, out_c in (
            ("pynng._nng", tmp_path / "sub_nng.c"),
            ("pynng._nng_v2", tmp_path / "sub_nng_v2.c"),
        ):
            sub_env = os.environ.copy()
            sub_env["NNG_INCLUDE_DIR"] = _NNG_INCLUDE_DIR
            sub_env["NNG_MODULE_NAME"] = mod_name
            sub_env["PYNNG_USE_CACHED_CDEF"] = "1"
            sub_res = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import sys, runpy; "
                        "sys.modules['pynng._nng'] = None; "
                        "sys.modules['pynng._nng_v2'] = None; "
                        "sys.modules['headerkit'] = None; "
                        "sys.modules['headerkit.backends'] = None; "
                        "sys.argv = ['build_pynng.py', sys.argv[1]]; "
                        "runpy.run_path('build_pynng.py', run_name='__main__')"
                    ),
                    str(out_c),
                ],
                cwd=_PROJECT_ROOT,
                env=sub_env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert sub_res.returncode == 0, (
                f"build_pynng.py subprocess failed for {mod_name}:\n"
                f"{sub_res.stdout}\n{sub_res.stderr}"
            )
            assert out_c.is_file() and out_c.stat().st_size > 10000


class TestAioEngineHeader:
    """Verify compiled AIO engine symbols and symbol visibility hygiene."""

    @_skip_no_compiled_nng
    def test_compiled_nng_has_aio_engine_symbols(self):
        """Verify compiled _nng extension exports all 13 AIO engine functions."""
        required_symbols = [
            "pynng_mpsc_queue_new",
            "pynng_mpsc_queue_close",
            "pynng_mpsc_queue_free",
            "pynng_aio_entry_new",
            "pynng_aio_entry_set_slot_id",
            "pynng_aio_entry_is_idle",
            "pynng_aio_entry_free",
            "pynng_native_aio_complete",
            "pynng_mpsc_drain_batch",
            "pynng_sync_recv_alloc",
            "pynng_sync_recv_aio",
            "pynng_sync_recv_wait",
            "pynng_sync_recv_free",
        ]
        for sym in required_symbols:
            assert hasattr(lib, sym), f"_nng.lib missing AIO symbol {sym}"
            assert callable(getattr(lib, sym)), f"_nng.lib.{sym} is not callable"

    @_skip_no_compiled_nng
    @pytest.mark.skipif(sys.platform == "win32", reason="nm is POSIX-only")
    def test_compiled_extensions_hide_internal_symbols(self):
        """Verify _nng and _nng_v2 only export their PyInit entrypoints and do not leak NNG/TLS symbols."""
        import shutil
        import subprocess

        import pynng._nng as nng_ext
        import pynng._nng_v2 as nng_v2_ext

        nm_bin = shutil.which("nm")
        if nm_bin is None:
            pytest.skip("nm not available")

        for ext_mod, expected_init in (
            (nng_ext, "PyInit__nng"),
            (nng_v2_ext, "PyInit__nng_v2"),
        ):
            so_path = ext_mod.__file__
            assert so_path is not None and os.path.isfile(so_path)
            nm_args = (
                [nm_bin, "-gU", so_path]
                if sys.platform == "darwin"
                else [nm_bin, "-D", "--defined-only", so_path]
            )
            proc = subprocess.run(nm_args, capture_output=True, text=True, check=True)
            exported = [
                line.split()[-1].lstrip("_")
                for line in proc.stdout.splitlines()
                if line.strip()
            ]
            assert expected_init in exported
            leaked = [
                sym
                for sym in exported
                if sym.startswith(("nng_", "nni_", "mbedtls_", "psa_", "wolfSSL_"))
            ]
            assert leaked == []


class TestWheelPackagingHygiene:
    """Verify bundled C dependencies do not leak headers or static libraries into wheels."""

    def test_built_wheel_contains_only_pynng_package(self):
        import glob
        import re
        import zipfile

        dist_dir = os.path.join(_PROJECT_ROOT, "dist")
        wheels = glob.glob(os.path.join(dist_dir, "*.whl"))
        if not wheels:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                pytest.fail(f"Expected built wheel in {dist_dir} under CI")
            pytest.skip("no built wheel in dist/")

        for whl_path in wheels:
            with zipfile.ZipFile(whl_path) as zf:
                names = zf.namelist()
            leaked = [
                name
                for name in names
                if not (
                    name.startswith("pynng/")
                    or re.match(r"^pynng-[^/]+\.dist-info/", name)
                )
            ]
            assert leaked == [], f"Unexpected non-package files in {whl_path}: {leaked}"
            assert "pynng/__init__.py" in names
            assert any(
                name.startswith("pynng/_nng.") and name.endswith((".so", ".pyd"))
                for name in names
            )
