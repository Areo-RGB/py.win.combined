from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from app.api import BackendApi
from app.core.paths import PROJECT_ROOT
from app import py_controller_integration as base
import app.api as api_module

PROJECTS_ROOT = Path(r"C:\Users\paul\Documents\.projects")
MANAGEMENT_DIR = Path(r"C:\Users\paul\Documents\.project-managment")
ZIP_DIR = MANAGEMENT_DIR / "zips"
LARGE_FOLDER_BYTES = 10 * 1024 * 1024
_base_run_warehouse_action = None


def _run(command: list[str] | str, cwd: Path | None = None, shell: bool = False) -> dict[str, Any]:
    started = time.time()
    completed = subprocess.run(
        command,
        cwd=str(cwd or PROJECTS_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=shell,
    )
    return {
        "ok": completed.returncode == 0,
        "exitCode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "durationSeconds": round(time.time() - started, 3),
        "command": command if isinstance(command, str) else " ".join(command),
    }


def _combined(parts: list[dict[str, Any]], label: str, **extra: Any) -> dict[str, Any]:
    ok = all(bool(part.get("ok")) for part in parts)
    stdout = []
    stderr = []
    for part in parts:
        cmd = str(part.get("command") or "")
        out = str(part.get("stdout") or "").rstrip()
        err = str(part.get("stderr") or "").rstrip()
        if cmd or out:
            stdout.append(f"$ {cmd}\n{out}".rstrip())
        if err:
            stderr.append(f"$ {cmd}\n{err}".rstrip())
    return {
        "ok": ok,
        "exitCode": 0 if ok else 1,
        "stdout": f"# {label}\n" + "\n\n".join(stdout),
        "stderr": "\n\n".join(stderr),
        "command": label,
        **extra,
    }


def _folder_size(path: Path) -> int:
    total = 0
    for child in path.rglob("*"):
        try:
            if child.is_file():
                total += child.stat().st_size
        except OSError:
            continue
    return total


def _large_folders(project_dir: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not project_dir.exists():
        return items
    for child in project_dir.iterdir():
        if not child.is_dir() or child.name in {".git", "__pycache__"}:
            continue
        size = _folder_size(child)
        if size > LARGE_FOLDER_BYTES:
            items.append({"name": child.name, "path": str(child), "sizeBytes": size, "sizeMB": round(size / 1048576, 2)})
    items.sort(key=lambda item: item["sizeBytes"], reverse=True)
    return items


def _project_info(project_dir: Path) -> dict[str, Any]:
    git = shutil.which("git") or "git"
    info: dict[str, Any] = {
        "ok": True,
        "projectName": project_dir.name,
        "projectPath": str(project_dir),
        "isGitRepo": False,
        "branch": "",
        "remoteOrigin": "",
        "statusShort": "",
        "largeFolders": [],
    }
    if not project_dir.exists() or not project_dir.is_dir():
        return {**info, "ok": False, "error": f"Project folder not found: {project_dir}"}
    probe = _run([git, "rev-parse", "--is-inside-work-tree"], project_dir)
    if not probe.get("ok"):
        return info
    info["isGitRepo"] = True
    branch = _run([git, "branch", "--show-current"], project_dir)
    remote = _run([git, "remote", "get-url", "origin"], project_dir)
    status = _run([git, "status", "--short", "--branch"], project_dir)
    info["branch"] = str(branch.get("stdout") or "").strip()
    info["remoteOrigin"] = str(remote.get("stdout") or "").strip() if remote.get("ok") else ""
    info["statusShort"] = str(status.get("stdout") or "").strip() if status.get("ok") else ""
    info["largeFolders"] = _large_folders(project_dir)
    return info


def _zip_project_with_7zip(
    source: Path,
    destination: Path,
    *,
    ignore_gitignore: bool = True,
    store_only: bool = True,
) -> dict[str, Any]:
    seven_zip = base._resolve_7zip_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()
    filters = base._expand_7zip_exclude_patterns(source) if ignore_gitignore else ["-xr!.git", "-xr!.git\\*"]
    command = [seven_zip, "a", "-tzip", "-mx=0" if store_only else "-mx=5", "-r", str(destination), source.name, *filters]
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
        "excludeCount": len(filters),
        "excludeFilters": filters,
        "gitignorePath": str(source / ".gitignore"),
        "ignoreGitignore": ignore_gitignore,
        "storeOnly": store_only,
    }


def _zip_projects(paths: list[Path], *, ignore_gitignore: bool, store_only: bool) -> dict[str, Any]:
    ZIP_DIR.mkdir(parents=True, exist_ok=True)
    ok = True
    logs: list[str] = []
    for source in paths:
        if not source.exists() or not source.is_dir():
            ok = False
            logs.append(f"SKIP missing folder: {source}")
            continue
        dest = ZIP_DIR / source.name / f"{source.name}.zip"
        try:
            result = _zip_project_with_7zip(source, dest, ignore_gitignore=ignore_gitignore, store_only=store_only)
        except Exception as exc:  # noqa: BLE001
            ok = False
            logs.append(f"FAIL {source}: {type(exc).__name__}: {exc}")
            continue
        ok = ok and bool(result.get("ok"))
        logs.append(f"{'OK' if result.get('ok') else 'FAIL'} {source} -> {dest} (filters: {result.get('excludeCount')}, store-only: {result.get('storeOnly')})")
        logs.append(f"Command: {result.get('command')}")
        if result.get("stdout"):
            logs.append(str(result["stdout"])[-4000:])
        if result.get("stderr"):
            logs.append(str(result["stderr"])[-4000:])
    return {"ok": ok, "stdout": "\n".join(logs), "zipDir": str(ZIP_DIR)}


def _run_project_action(self: BackendApi, payload: dict[str, Any]) -> dict[str, Any]:
    global _base_run_warehouse_action
    payload = payload or {}
    action = str(payload.get("action") or "")
    project_dir = Path(str(payload.get("projectDir") or payload.get("targetDir") or PROJECTS_ROOT)).expanduser()

    if action == "project_info":
        return _project_info(project_dir)

    if action == "zip_selected":
        selected = payload.get("projects") or []
        paths = [Path(str(item.get("path") if isinstance(item, dict) else item)).expanduser() for item in selected] if isinstance(selected, list) and selected else [project_dir]
        return _zip_projects(paths, ignore_gitignore=bool(payload.get("ignoreGitignore", True)), store_only=bool(payload.get("storeOnly", True)))

    if action == "git_push":
        git = shutil.which("git") or "git"
        if not project_dir.exists() or not project_dir.is_dir():
            return {"ok": False, "error": f"Project folder not found: {project_dir}"}
        remote = _run([git, "remote", "get-url", "origin"], project_dir)
        if not remote.get("ok"):
            return {"ok": False, "error": "No origin remote configured. Connect or create a remote first.", "stderr": str(remote.get("stderr") or "")}
        large = _large_folders(project_dir)
        if large and not bool(payload.get("approveLargeFolders")):
            lines = "\n".join(f"- {item['name']}: {item['sizeMB']} MB" for item in large[:25])
            return {
                "ok": False,
                "requiresApproval": True,
                "largeFolders": large,
                "projectInfo": _project_info(project_dir),
                "warning": f"Large folders above 10 MB were found before push:\n{lines}\n\nApprove to stage all changes, commit if needed, and push anyway.",
            }
        parts: list[dict[str, Any]] = [_run([git, "add", "-A"], project_dir)]
        staged = _run([git, "diff", "--cached", "--quiet"], project_dir)
        if int(staged.get("exitCode") or 0) == 1:
            message = str(payload.get("commitMessage") or f"Update project files {time.strftime('%Y-%m-%d %H:%M:%S')}").strip()
            parts.append(_run([git, "commit", "-m", message], project_dir))
        branch_probe = _run([git, "branch", "--show-current"], project_dir)
        branch = str(branch_probe.get("stdout") or "").strip() or "main"
        if not str(branch_probe.get("stdout") or "").strip():
            parts.append(_run([git, "branch", "-M", branch], project_dir))
        upstream = _run([git, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], project_dir)
        parts.append(_run([git, "push"], project_dir) if upstream.get("ok") else _run([git, "push", "-u", "origin", branch], project_dir))
        return _combined(parts, f"Stage all, commit if needed, and push {project_dir.name}", largeFolders=large, projectInfo=_project_info(project_dir))

    if _base_run_warehouse_action:
        result = _base_run_warehouse_action(self, payload)
        if isinstance(result, dict) and action in {"git_status", "git_connect_remote", "git_create_remote_repo", "git_fetch"}:
            result["projectInfo"] = _project_info(project_dir)
        return result
    return {"ok": False, "error": "Base project action handler was not installed."}


def _script_presets() -> list[dict[str, Any]]:
    ps = base._resolve_powershell_path()
    presets: list[dict[str, Any]] = []
    for name, path in (("Run combined app", PROJECT_ROOT / "run.ps1"), ("Setup combined app", PROJECT_ROOT / "setup.ps1")):
        if path.exists():
            presets.append({"id": path.stem, "name": name, "cwd": str(PROJECT_ROOT), "command": [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)]})
    for action, path in base.PY_CONTROLLER_SCRIPTS.items():
        presets.append({"id": f"py-controller-{action}", "name": base.PY_CONTROLLER_SCRIPT_LABELS.get(action, action), "cwd": str(base.PY_CONTROLLER_ROOT), "command": [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)]})
    return presets


def _get_script_presets(self: BackendApi) -> dict[str, Any]:
    _ = self
    return {"ok": True, "presets": _script_presets()}


def _run_script_preset(self: BackendApi, payload: dict[str, Any]) -> dict[str, Any]:
    _ = self
    preset_id = str((payload or {}).get("id") or "")
    preset = next((item for item in _script_presets() if item["id"] == preset_id), None)
    if not preset:
        return {"ok": False, "error": f"Unknown script preset: {preset_id}"}
    result = _run(list(preset["command"]), Path(str(preset["cwd"])))
    result["preset"] = preset
    return result


PROJECTS_UI_SCRIPT = r"""
  <script>
  (function installProjectsUiIntegration(){
    const css=document.createElement('style');css.textContent=`.selected-project-hero{border:1px solid var(--accent-light);background:linear-gradient(180deg,#f7fbff,#fff);border-radius:10px;padding:18px;display:grid;gap:8px}.selected-project-title{font-size:22px;font-weight:700;letter-spacing:-.2px}.project-meta-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}.project-meta-item{border:1px solid var(--border-color);border-radius:8px;padding:10px;background:#fff;min-width:0}.project-meta-label{font-size:11px;color:var(--text-secondary);text-transform:uppercase;letter-spacing:.45px;margin-bottom:4px}.project-meta-value{font-family:Consolas,"Cascadia Mono",monospace;font-size:12px;overflow-wrap:anywhere}.preset-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px;align-items:stretch}.preset-card{display:flex;flex-direction:column;min-height:46vh}.preset-command{min-height:54px;white-space:pre-wrap;overflow-wrap:anywhere}.preset-output{flex:1 1 auto;min-height:260px;max-height:none}.inline-warning{border-left:3px solid #d97706;background:#fff7ed;padding:10px 12px;border-radius:8px;color:#7c2d12;white-space:pre-wrap}`;document.head.appendChild(css);
    const wl=document.querySelector('[data-tab="warehouse"] .tab-label');if(wl)wl.textContent='Projects';
    if(typeof navigationData!=='undefined'){navigationData.warehouse={title:'Projects',submenus:[{id:'project-github',name:'GitHub'},{id:'project-zip',name:'Zip'},{id:'project-repomix',name:'Repomix'},{id:'project-settings',name:'Settings'}],defaultContent:{title:'Projects',body:''}};navigationData.scripts={title:'Run Scripts',submenus:[{id:'script-presets',name:'Presets'},{id:'script-history',name:'Run History'}],defaultContent:{title:'Presets',body:''}};}
    const opts=(projects,sel='')=>(projects||[]).map(p=>`<option value="${escapeHtml(p.path)}" data-name="${escapeHtml(p.name)}"${p.path===sel?' selected':''}>${escapeHtml(p.name)} · ${escapeHtml(p.lastChanged||'unknown')}</option>`).join('')||'<option value="">No projects found</option>';
    const text=r=>!r?'No result.':[r.command?`Command: ${r.command}`:'',r.exitCode!==undefined?`Exit: ${r.exitCode}`:'',r.warning?`# warning\n${r.warning}`:'',r.stdout||'',r.stderr?`# stderr\n${r.stderr}`:'',r.error?`# error\n${r.error}`:''].filter(Boolean).join('\n\n')||JSON.stringify(r,null,2);
    const hero=i=>`<div class="selected-project-hero"><div class="project-meta-label">Current selected project</div><div class="selected-project-title">${escapeHtml(i.projectName||'No project selected')}</div><div class="project-meta-grid"><div class="project-meta-item"><div class="project-meta-label">Path</div><div class="project-meta-value">${escapeHtml(i.projectPath||'')}</div></div><div class="project-meta-item"><div class="project-meta-label">Branch</div><div class="project-meta-value">${escapeHtml(i.branch||'not a git repo')}</div></div><div class="project-meta-item"><div class="project-meta-label">Origin remote</div><div class="project-meta-value">${escapeHtml(i.remoteOrigin||'No origin remote configured')}</div></div></div>${Array.isArray(i.largeFolders)&&i.largeFolders.length?`<div class="inline-warning">Large folders over 10 MB:\n${i.largeFolders.map(x=>`- ${x.name}: ${x.sizeMB} MB`).join('\n')}</div>`:''}</div>`;
    async function info(path){try{return await callBackend('run_warehouse_action',{action:'project_info',projectDir:path});}catch(e){return{ok:false,error:e.message,projectPath:path||''};}}
    window.refreshSelectedProjectInfo=async function(){const s=document.getElementById('projectSelect'),p=document.getElementById('projectPath'),n=document.getElementById('projectNewRepoName');if(s&&p)p.value=s.value||p.value;const o=s?.options?.[s.selectedIndex];if(n&&o)n.value=o.dataset.name||'';const i=await info(p?.value||s?.value||'');const h=document.getElementById('projectHero'),r=document.getElementById('projectRemoteInfo');if(h)h.innerHTML=hero(i);if(r)r.textContent=i.remoteOrigin?`Configured origin: ${i.remoteOrigin}`:'No origin remote configured yet.';};
    window.renderProjectsGitHub=async function(){breadcrumbTrail.textContent='Projects / GitHub';contentTitle.textContent='Projects';contentBody.innerHTML='<div class="placeholder-card"><p>Loading project tools...</p></div>';let st;try{st=await getWarehouseState(true);}catch(e){return renderWarehouseError(e);}const ps=st.projects||[],fp=ps[0]||{};contentBody.innerHTML=`<div class="runner-stack"><div id="projectHero">${hero({projectName:fp.name,projectPath:fp.path})}</div><div class="warehouse-grid"><div class="placeholder-card runner-stack"><h4>GitHub for selected project</h4><p>Push stages all changes, checks folders over 10 MB, asks for approval when needed, commits if there are staged changes, then pushes.</p><label><span class="field-label">Project</span><select id="projectSelect" class="win-input" onchange="refreshSelectedProjectInfo()">${opts(ps)}</select></label><label><span class="field-label">Project path</span><input id="projectPath" class="win-input" value="${escapeHtml(fp.path||st.defaultProjectDir)}" onblur="refreshSelectedProjectInfo()"></label><div id="projectRemoteInfo" class="status-pill">Checking origin remote...</div><label><span class="field-label">Remote / repo</span><input id="projectRemoteInput" class="win-input" placeholder="Areo-RGB/repo-name, repo-name, or https://github.com/owner/repo.git"></label><div class="form-row"><label style="flex:1 1 260px"><span class="field-label">New remote repo name</span><input id="projectNewRepoName" class="win-input" value="${escapeHtml(fp.name||'')}"></label><label style="width:150px"><span class="field-label">Visibility</span><select id="projectNewRepoVisibility" class="win-input"><option value="private">Private</option><option value="public">Public</option><option value="internal">Internal</option></select></label></div><label><span class="field-label">Commit message used by Push when changes exist</span><input id="projectCommitMessage" class="win-input" value="Update project files"></label><div class="warehouse-actions"><button class="win-btn btn-secondary" onclick="runProjectGitAction('git_status')">Status</button><button class="win-btn" onclick="runProjectGitAction('git_connect_remote')">Connect Remote</button><button class="win-btn" onclick="runProjectGitAction('git_create_remote_repo')">Create Remote Repo</button><button class="win-btn btn-secondary" onclick="runProjectGitAction('git_fetch')">Fetch</button><button class="win-btn" onclick="runProjectGitAction('git_push')">Stage + Push</button><button class="win-btn btn-secondary" onclick="runSelectedProjectRepomix()">Repomix Selected</button><span id="projectGitStatus" class="status-pill">Ready.</span></div></div><div class="placeholder-card runner-stack"><h4>Output</h4><pre id="projectOutput" class="runner-output warehouse-output">No output yet.</pre></div></div></div>`;await refreshSelectedProjectInfo();};
    window.runProjectGitAction=async function(action,approveLargeFolders=false){const status=document.getElementById('projectGitStatus'),out=document.getElementById('projectOutput'),projectDir=document.getElementById('projectPath')?.value||document.getElementById('projectSelect')?.value||'';const payload={action,projectDir,remote:document.getElementById('projectRemoteInput')?.value||'',repoName:document.getElementById('projectNewRepoName')?.value||'',visibility:document.getElementById('projectNewRepoVisibility')?.value||'private',commitMessage:document.getElementById('projectCommitMessage')?.value||'Update project files',approveLargeFolders};if(status)status.textContent='Running...';try{let r=await callBackend('run_warehouse_action',payload);if(r.requiresApproval){if(out)out.textContent=text(r);if(!confirm(r.warning||'Large folders over 10 MB found. Continue push?')){if(status)status.textContent='Push cancelled.';return;}r=await callBackend('run_warehouse_action',{...payload,approveLargeFolders:true});}if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Action failed');if(status)status.textContent='Done.';await refreshSelectedProjectInfo();}catch(e){if(status)status.textContent=`Error: ${e.message}`;}};
    window.renderProjectsZip=async function(){breadcrumbTrail.textContent='Projects / Zip';contentTitle.textContent='Zip selected project';let st;try{st=await getWarehouseState(true);}catch(e){return renderWarehouseError(e);}contentBody.innerHTML=`<div class="warehouse-grid"><div class="placeholder-card runner-stack"><h4>7-Zip project archive</h4><p>Creates a zip via 7z CLI, store mode by default, with filters extracted from the selected project .gitignore.</p><label><span class="field-label">Project</span><select id="zipProjectSelect" class="win-input">${opts(st.projects||[])}</select></label><div class="path-text">Zip output: ${escapeHtml(st.zipDir)}</div><label class="form-row"><input id="zipIgnoreGitignore" type="checkbox" checked> <span>Ignore files from selected project .gitignore</span></label><label class="form-row"><input id="zipStoreOnly" type="checkbox" checked> <span>No compression / store mode (-mx=0)</span></label><div class="warehouse-actions"><button class="win-btn" onclick="zipSelectedProjectOnly()">Zip Selected Project</button><span id="zipProjectStatus" class="status-pill">Ready.</span></div></div><div class="placeholder-card runner-stack"><h4>Output</h4><pre id="zipProjectOutput" class="runner-output warehouse-output">No output yet.</pre></div></div>`;};
    window.zipSelectedProjectOnly=async function(){const s=document.getElementById('zipProjectSelect'),status=document.getElementById('zipProjectStatus'),out=document.getElementById('zipProjectOutput');if(status)status.textContent='Zipping...';try{const r=await callBackend('run_warehouse_action',{action:'zip_selected',projectDir:s?.value||'',projects:[{path:s?.value||''}],ignoreGitignore:document.getElementById('zipIgnoreGitignore')?.checked!==false,storeOnly:document.getElementById('zipStoreOnly')?.checked!==false});if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Zip failed');if(status)status.textContent='Zipped.';}catch(e){if(status)status.textContent=`Error: ${e.message}`;}};
    window.renderProjectsRepomix=async function(){breadcrumbTrail.textContent='Projects / Repomix';contentTitle.textContent='Repomix selected project';let st;try{st=await getWarehouseState(true);}catch(e){return renderWarehouseError(e);}contentBody.innerHTML=`<div class="warehouse-grid"><div class="placeholder-card runner-stack"><h4>Repomix</h4><p>Run Repomix on the selected project.</p><label><span class="field-label">Project</span><select id="repomixProjectSelect" class="win-input">${opts(st.projects||[])}</select></label><label class="form-row"><input id="repomixSubfolders" type="checkbox"> <span>Run each level-1 subfolder separately</span></label><div class="path-text">Config: ${escapeHtml(st.configPath)}</div><div class="path-text">Output: ${escapeHtml(st.outputDir)}</div><div class="warehouse-actions"><button class="win-btn" onclick="runSelectedProjectRepomix('repomixProjectSelect','repomixSubfolders','repomixOutput','repomixStatus')">Run Repomix</button><span id="repomixStatus" class="status-pill">Ready.</span></div></div><div class="placeholder-card runner-stack"><h4>Output</h4><pre id="repomixOutput" class="runner-output warehouse-output">No output yet.</pre></div></div>`;};
    window.runSelectedProjectRepomix=async function(selectId='projectSelect',subfoldersId='',outputId='projectOutput',statusId='projectGitStatus'){const status=document.getElementById(statusId),out=document.getElementById(outputId),projectDir=document.getElementById(selectId)?.value||document.getElementById('projectPath')?.value||'';if(status)status.textContent='Running Repomix...';try{const r=await callBackend('run_warehouse_action',{action:'repomix',targetDir:projectDir,subfolders:!!document.getElementById(subfoldersId)?.checked});if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Repomix failed');if(status)status.textContent='Done.';}catch(e){if(status)status.textContent=`Error: ${e.message}`;}};
    window.renderProjectsSettings=async function(){breadcrumbTrail.textContent='Projects / Settings';contentTitle.textContent='Project settings';let st;try{st=await getWarehouseState(true);}catch(e){return renderWarehouseError(e);}const rows=Object.entries(st.scriptAvailability||{}).map(([k,v])=>`<tr><td>${escapeHtml(k)}</td><td>${v?'Available':'Missing'}</td></tr>`).join('');contentBody.innerHTML=`<div class="runner-stack"><div class="placeholder-card"><h4>Paths</h4><table class="win-table"><tbody><tr><td>Default project dir</td><td class="path-text">${escapeHtml(st.defaultProjectDir)}</td></tr><tr><td>Management dir</td><td class="path-text">${escapeHtml(st.managementDir)}</td></tr><tr><td>Scripts dir</td><td class="path-text">${escapeHtml(st.scriptsDir)}</td></tr><tr><td>Repo outputs</td><td class="path-text">${escapeHtml(st.outputDir)}</td></tr><tr><td>Zip dir</td><td class="path-text">${escapeHtml(st.zipDir)}</td></tr></tbody></table></div><div class="placeholder-card"><h4>Tool availability</h4><table class="win-table"><thead><tr><th>Feature</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table></div><div class="placeholder-card runner-stack"><h4>GitHub repositories</h4><p>Refresh repos moved here from the GitHub page.</p><div class="warehouse-actions"><button class="win-btn" onclick="loadProjectRepos()">Refresh Repos</button><span id="projectReposStatus" class="status-pill">Ready.</span></div><table class="win-table"><thead><tr><th>Repository</th><th>Visibility</th><th>Last change</th><th>Action</th></tr></thead><tbody id="projectRepoRows"><tr><td colspan="4">Click Refresh Repos.</td></tr></tbody></table><pre id="projectSettingsOutput" class="runner-output warehouse-output">No output yet.</pre></div></div>`;};
    window.loadProjectRepos=async function(){const status=document.getElementById('projectReposStatus'),out=document.getElementById('projectSettingsOutput'),rows=document.getElementById('projectRepoRows');if(status)status.textContent='Loading...';try{const r=await callBackend('run_warehouse_action',{action:'repo_visibility_list'});if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Repository list failed');if(rows)rows.innerHTML=(r.repos||[]).map(repo=>`<tr><td>${escapeHtml(repo.name)}</td><td>${escapeHtml(repo.visibility)}</td><td>${escapeHtml(repo.lastChanged||'unknown')}</td><td><button class="win-btn btn-sm btn-secondary" onclick="toggleProjectRepo('${escapeJs(repo.name)}')">Toggle</button></td></tr>`).join('')||'<tr><td colspan="4">No repositories returned.</td></tr>';if(status)status.textContent=`${(r.repos||[]).length} repos loaded.`;}catch(e){if(status)status.textContent=`Error: ${e.message}`;}};
    window.toggleProjectRepo=async repo=>{const status=document.getElementById('projectReposStatus'),out=document.getElementById('projectSettingsOutput');if(status)status.textContent=`Toggling ${repo}...`;try{const r=await callBackend('run_warehouse_action',{action:'repo_visibility_toggle',repo});if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Toggle failed');if(status)status.textContent=`Toggled ${repo}.`;await loadProjectRepos();}catch(e){if(status)status.textContent=`Error: ${e.message}`;}};
    window.renderScriptPresets=async function(){breadcrumbTrail.textContent='Run Scripts / Presets';contentTitle.textContent='Script presets';contentBody.innerHTML='<div class="placeholder-card"><p>Loading script presets...</p></div>';try{const st=await callBackend('get_script_presets'),ps=st.presets||[];contentBody.innerHTML=`<div class="preset-grid">${ps.map(p=>{const c=Array.isArray(p.command)?p.command.join(' '):String(p.command||'');return `<div class="placeholder-card preset-card"><h4>${escapeHtml(p.name)}</h4><div class="path-text">cwd: ${escapeHtml(p.cwd||'')}</div><pre class="preset-command path-text">${escapeHtml(c)}</pre><div class="warehouse-actions"><button class="win-btn" onclick="runScriptPreset('${escapeJs(p.id)}')">Run</button><span id="presetStatus-${escapeHtml(p.id)}" class="status-pill">Ready.</span></div><pre id="presetOutput-${escapeHtml(p.id)}" class="runner-output preset-output">No output yet.</pre></div>`;}).join('')}</div>`;}catch(e){contentBody.innerHTML=`<div class="placeholder-card"><h4>Preset backend unavailable</h4><p>${escapeHtml(e.message)}</p></div>`;}};
    window.runScriptPreset=async id=>{const status=document.getElementById(`presetStatus-${id}`),out=document.getElementById(`presetOutput-${id}`);if(status)status.textContent='Running...';try{const r=await callBackend('run_script_preset',{id});if(out)out.textContent=text(r);if(!r.ok)throw new Error(r.error||r.stderr||'Preset failed');if(status)status.textContent='Done.';}catch(e){if(status)status.textContent=`Error: ${e.message}`;if(out&&!out.textContent.trim())out.textContent=String(e.stack||e.message||e);}};
    if(typeof routeSubmenu==='function'&&!window.__projectsRouteInstalled){const orig=routeSubmenu;routeSubmenu=function(sub,parent){if(sub?.id==='project-github')return renderProjectsGitHub();if(sub?.id==='project-zip')return renderProjectsZip();if(sub?.id==='project-repomix')return renderProjectsRepomix();if(sub?.id==='project-settings')return renderProjectsSettings();if(sub?.id==='script-presets')return renderScriptPresets();return orig(sub,parent);};window.__projectsRouteInstalled=true;}
  })();
  </script>
"""


def patch_index_html(html: str) -> str:
    html = base.patch_index_html(html)
    if "installProjectsUiIntegration" not in html:
        html = html.replace("</body>", PROJECTS_UI_SCRIPT + "\n</body>", 1)
    return html


def install_py_controller_integration() -> None:
    global _base_run_warehouse_action
    base.install_py_controller_integration()
    if _base_run_warehouse_action is None:
        _base_run_warehouse_action = BackendApi.run_warehouse_action
    BackendApi.run_warehouse_action = _run_project_action  # type: ignore[method-assign]
    BackendApi.get_script_presets = _get_script_presets  # type: ignore[attr-defined]
    BackendApi.run_script_preset = _run_script_preset  # type: ignore[attr-defined]
    api_module._zip_project_with_7zip = _zip_project_with_7zip
