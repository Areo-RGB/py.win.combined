from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from app.api import BackendApi
import app.api as api_module

PY_CONTROLLER_ROOT = Path(r"C:\Users\paul\Documents\.projects\py-combined_a\py-controller")
PY_CONTROLLER_SCRIPTS: dict[str, Path] = {
    "start_hotkeys": PY_CONTROLLER_ROOT / "scripts" / "start_hotkeys.ps1",
    "build_run_hotkeys_exe": PY_CONTROLLER_ROOT / "scripts" / "build_run_hotkeys_exe.ps1",
}
PY_CONTROLLER_SCRIPT_LABELS: dict[str, str] = {
    "start_hotkeys": "Start hotkeys",
    "build_run_hotkeys_exe": "Build + run hotkeys exe",
}


def _resolve_powershell_path() -> str:
    for command in ("powershell.exe", "powershell", "pwsh.exe", "pwsh"):
        resolved = shutil.which(command)
        if resolved:
            return resolved
    return "powershell.exe"


def _resolve_7zip_path() -> str:
    for command in ("7z.exe", "7z", "7za.exe", "7za"):
        resolved = shutil.which(command)
        if resolved:
            return resolved
    for candidate in (
        Path(r"C:\Program Files\7-Zip\7z.exe"),
        Path(r"C:\Program Files (x86)\7-Zip\7z.exe"),
        Path.home() / "AppData" / "Local" / "Programs" / "7-Zip" / "7z.exe",
    ):
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError("7-Zip CLI was not found. Install 7-Zip or add 7z.exe to PATH.")


def _run_powershell_script(script_path: Path) -> dict[str, Any]:
    started = time.time()
    command = [
        _resolve_powershell_path(),
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script_path),
    ]
    if not script_path.exists():
        return {
            "ok": False,
            "exitCode": 1,
            "stdout": "",
            "stderr": f"Script not found: {script_path}",
            "durationSeconds": 0,
            "command": " ".join(command),
        }
    completed = subprocess.run(
        command,
        cwd=str(PY_CONTROLLER_ROOT if PY_CONTROLLER_ROOT.exists() else script_path.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    return {
        "ok": completed.returncode == 0,
        "exitCode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "durationSeconds": round(time.time() - started, 3),
        "command": " ".join(command),
    }


def _run_py_controller_script(self: BackendApi, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    _ = self
    payload = payload or {}
    action = str(payload.get("action") or "").strip()
    script_path = PY_CONTROLLER_SCRIPTS.get(action)
    if not script_path:
        return {
            "ok": False,
            "error": f"Unknown py-controller action: {action or '<empty>'}",
            "actions": sorted(PY_CONTROLLER_SCRIPTS),
        }
    result = _run_powershell_script(script_path)
    result["action"] = action
    result["label"] = PY_CONTROLLER_SCRIPT_LABELS.get(action, action)
    result["scriptPath"] = str(script_path)
    result["projectRoot"] = str(PY_CONTROLLER_ROOT)
    return result


def _usable_gitignore_patterns(project_dir: Path) -> list[str]:
    """Read exclude-only patterns from the selected project's own .gitignore file."""
    ignore_file = project_dir / ".gitignore"
    if not ignore_file.exists():
        return []
    try:
        raw_lines = ignore_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    patterns: list[str] = []
    for raw_line in raw_lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("\\#") or line.startswith("\\!"):
            line = line[1:]
        elif line.startswith("#") or line.startswith("!"):
            # 7-Zip has excludes only, so Git's re-include rules cannot be represented safely.
            continue
        line = line.replace("/", "\\").strip("\\")
        if line:
            patterns.append(line)
    return patterns


def _make_7zip_filter_patterns(project_dir: Path) -> list[str]:
    """Convert project .gitignore entries to 7-Zip -xr! filters."""
    defaults = [".git", ".hg", ".svn", "__pycache__", "*.pyc", ".DS_Store"]
    root_name = project_dir.name
    filters: set[str] = set()

    def add(raw_pattern: str) -> None:
        pattern = raw_pattern.strip().strip("\\")
        if not pattern:
            return
        candidates = {pattern}
        if not pattern.startswith(root_name + "\\"):
            candidates.add(root_name + "\\" + pattern)
        for candidate in candidates:
            filters.add(candidate)
            if not any(char in candidate for char in "*?"):
                filters.add(candidate + "\\*")

    for pattern in [*defaults, *_usable_gitignore_patterns(project_dir)]:
        add(pattern)

    return sorted(filters, key=str.lower)


def _zip_project_with_7zip(source: Path, destination: Path) -> dict[str, Any]:
    """Zip source.name/source files using 7z CLI and filters extracted from source/.gitignore."""
    source = Path(source)
    destination = Path(destination)
    seven_zip = _resolve_7zip_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()

    filter_patterns = _make_7zip_filter_patterns(source)
    exclude_args = [f"-xr!{pattern}" for pattern in filter_patterns]
    command = [
        seven_zip,
        "a",
        "-tzip",
        "-mx=5",
        "-r",
        str(destination),
        source.name,
        *exclude_args,
    ]
    started = time.time()
    completed = subprocess.run(
        command,
        cwd=str(source.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
    )
    return {
        "ok": completed.returncode == 0,
        "exitCode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "durationSeconds": round(time.time() - started, 3),
        "command": " ".join(command),
        "excludeCount": len(exclude_args),
        "excludeFilters": exclude_args,
        "gitignorePath": str(source / ".gitignore"),
    }


PY_CONTROLLER_TAB_HTML = """      <!-- py-controller Tab -->
      <button class=\"tab-btn\" data-tab=\"py-controller\">
        <div class=\"icon-container\">
          <svg fill=\"none\" stroke=\"currentColor\" viewBox=\"0 0 24 24\" xmlns=\"http://www.w3.org/2000/svg\">
            <path stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z\"></path>
          </svg>
        </div>
        <span class=\"tab-label\">py-controller</span>
      </button>
"""

PY_CONTROLLER_FRONTEND_SCRIPT = r"""
  <script>
    (function installPyControllerTab() {
      if (typeof navigationData !== 'undefined') {
        navigationData['py-controller'] = {
          title: 'py-controller',
          submenus: [
            { id: 'py-controller-control', name: 'Hotkeys' }
          ],
          defaultContent: { title: 'py-controller', body: '' }
        };
      }

      function pyControllerResultText(result) {
        if (!result) return 'No result.';
        const parts = [];
        parts.push(`${result.label || result.action || 'Action'} ${result.ok ? 'finished' : 'failed'}`);
        if (result.scriptPath) parts.push(`Script: ${result.scriptPath}`);
        if (result.command) parts.push(`Command: ${result.command}`);
        if (typeof result.exitCode !== 'undefined') parts.push(`Exit code: ${result.exitCode}`);
        if (typeof result.durationSeconds !== 'undefined') parts.push(`Duration: ${result.durationSeconds}s`);
        if (result.stdout) parts.push(`\nSTDOUT\n${result.stdout}`);
        if (result.stderr) parts.push(`\nSTDERR\n${result.stderr}`);
        if (result.error) parts.push(`\nERROR\n${result.error}`);
        return parts.join('\n');
      }

      window.renderPyControllerControl = async function renderPyControllerControl() {
        breadcrumbTrail.textContent = 'py-controller / Hotkeys';
        contentTitle.textContent = 'py-controller';
        contentBody.innerHTML = `
          <div class="warehouse-grid">
            <div class="placeholder-card runner-stack">
              <h4>Hotkey controller</h4>
              <p>Run the py-controller hotkeys scripts from the combined shell.</p>
              <div class="path-text">Root: C:\\Users\\paul\\Documents\\.projects\\py-combined_a\\py-controller</div>
              <div class="path-text">Start: C:\\Users\\paul\\Documents\\.projects\\py-combined_a\\py-controller\\scripts\\start_hotkeys.ps1</div>
              <div class="path-text">Build: C:\\Users\\paul\\Documents\\.projects\\py-combined_a\\py-controller\\scripts\\build_run_hotkeys_exe.ps1</div>
              <div class="warehouse-actions">
                <button class="win-btn" onclick="runPyControllerScript('start_hotkeys')">Start hotkeys</button>
                <button class="win-btn btn-secondary" onclick="runPyControllerScript('build_run_hotkeys_exe')">Build + run hotkeys exe</button>
                <span id="pyControllerStatus" class="status-pill">Ready.</span>
              </div>
            </div>
            <div class="placeholder-card runner-stack">
              <h4>Output</h4>
              <pre id="pyControllerOutput" class="runner-output warehouse-output">No output yet.</pre>
            </div>
          </div>`;
      };

      window.runPyControllerScript = async function runPyControllerScript(action) {
        const status = document.getElementById('pyControllerStatus');
        const output = document.getElementById('pyControllerOutput');
        if (status) status.textContent = 'Running...';
        try {
          const result = await callBackend('run_py_controller_script', { action });
          if (output) output.textContent = pyControllerResultText(result);
          if (!result.ok) throw new Error(result.error || result.stderr || 'py-controller script failed');
          if (status) status.textContent = 'Done.';
        } catch (error) {
          if (status) status.textContent = `Error: ${error.message}`;
          if (output && !output.textContent.trim()) output.textContent = String(error.stack || error.message || error);
        }
      };

      if (typeof routeSubmenu === 'function' && !window.__pyControllerRouteInstalled) {
        const originalRouteSubmenu = routeSubmenu;
        routeSubmenu = function patchedRouteSubmenu(submenu, parentTitle) {
          if (submenu && submenu.id === 'py-controller-control') return window.renderPyControllerControl();
          return originalRouteSubmenu(submenu, parentTitle);
        };
        window.__pyControllerRouteInstalled = true;
      }
    })();
  </script>
"""


def patch_index_html(html: str) -> str:
    """Inject the py-controller tab/page into the generated in-memory frontend."""
    if 'data-tab="py-controller"' not in html:
        marker = "      <!-- MCP Hub Tab -->"
        html = html.replace(marker, PY_CONTROLLER_TAB_HTML + "\n" + marker, 1)
    if "installPyControllerTab" not in html:
        html = html.replace("</body>", PY_CONTROLLER_FRONTEND_SCRIPT + "\n</body>", 1)
    return html


def install_py_controller_integration() -> None:
    """Patch BackendApi with py-controller script actions and the gitignore-aware 7z zipper."""
    BackendApi.run_py_controller_script = _run_py_controller_script  # type: ignore[attr-defined]
    api_module._zip_project_with_7zip = _zip_project_with_7zip
