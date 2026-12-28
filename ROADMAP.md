# Roadmap

Planned direction for **pynng** after `1.0.0`. For completed changes, see
[CHANGELOG.md](CHANGELOG.md). To contribute, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Upcoming

### 1. Retire Python 3.10 Support
Python 3.10 reached EOL in October 2026. After `1.0.0`, an upcoming release will:

- Bump `requires-python` in `pyproject.toml` from `>=3.10` to `>=3.11`, remove the Python 3.10 classifier, set `wheel.py-api = "cp311"`, and set `USE_SABI 3.11` in `CMakeLists.txt`.
- Drop Python 3.10 from `.github/workflows/smoketest.yml` and `cibuildwheel` targets, and update `.pre-commit-config.yaml` to Python 3.11.
- Adopt Python 3.11+ standard-library features where useful (`typing.Self`, `asyncio.TaskGroup`, `ExceptionGroup` / `except*`).

### 2. NNG v2 Extended Transports & Socket Activation
- Expose NNG v2 `udp://` and `dtls://` options (`peer-expiry`, `peer-limit`, `retry-time`).
- Expose `winpipe://` on Windows under NNG v2 (since v2 `ipc://` uses `AF_UNIX`).
- Expose `NNG_OPT_LISTEN_FD` (`socket://`) for systemd, launchd, and pre-bound socket inheritance.

### 3. Windows IOCP Asyncio Integration
- On POSIX and `SelectorEventLoop`, the C11 MPSC queue dispatches completions via `loop.add_reader`. On Windows `ProactorEventLoop`, `pynng` falls back to `loop.call_soon_threadsafe`.
- Investigate native IOCP integration for direct completion dispatch on `ProactorEventLoop`.

### 4. Raw Streaming API (`nng_stream`)
- Expose `nng_stream_dialer`, `nng_stream_listener`, and `nng_stream` for byte-stream protocols outside SP.
