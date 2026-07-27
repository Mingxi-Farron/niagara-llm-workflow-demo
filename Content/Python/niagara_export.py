"""
Niagara System Exporter v2 — T3D text serialization
====================================================
Bypasses Python reflection 'protected' restriction by using UE's
text export (T3D) serialization, which dumps all UPROPERTY data.

Usage (UE5 Editor → Output Log → Python):

    import niagara_export
    niagara_export.export("/Game/NS_Fountain")

    # After script changes:
    import importlib; importlib.reload(niagara_export)

Output: <ProjectDir>/.claude/niagara/<AssetName>.t3d  (raw backup)
        <ProjectDir>/.claude/niagara/<AssetName>.txt  (filtered, LLM-optimized)
"""

import unreal
import os
import re

_DIR = os.path.join(
    str(unreal.Paths.project_dir()).replace("\\", "/"),
    ".claude", "niagara"
)

# ── Block-level skip: entire Begin/End Object blocks to discard ──
_SKIP_BLOCKS = {
    # Compiled VM data (bytecode, hashes)
    "FNiagaraVMExecutableData",
    "FNiagaraVMExecutableDataId",
    "NiagaraCompileHash",
    # Editor-only UI state
    "NiagaraEmitterEditorData",
    "NiagaraStackEditorData",
    "NiagaraSystemEditorData",
    # Editor hierarchy (summary view, module inputs)
    "HierarchyRoot",
    "HierarchyCategory",
    "HierarchyModule",
    "HierarchyModuleInput",
    "NiagaraHierarchyModuleInput",
    "NiagaraHierarchyModule",
    "NiagaraHierarchyScriptParameter",
    "SummaryViewRoot",
    # Embedded assets
    "Texture2D",
    "AssetImportData",
    "MaterialInstanceEditorOnlyData",
    "MaterialInstanceConstant",
}

# ── Line-level skip: individual property lines to discard ──
_SKIP_LINE = re.compile(
    r"^\s*("
    # IDs, GUIDs, hashes
    r"PersistentGuid="
    r"|UniqueEmitterName="
    r"|ChangeId="
    r"|CompileHash="
    r"|VersionGuid="
    r"|NodeGuid="
    r"|ScriptExecutionBoundGuid="
    r"|RapidIterationParametersBoundGuid="
    r"|DeprecatedShaderStageCompileHash="
    r"|CachedChangeId="
    # Compiled data
    r"|ByteCode\("
    r"|ScriptByteCode\("
    r"|ExternalDependencies\("
    r"|CachedScriptVM"
    r"|LastCompileStatus="
    r"|CustomVersionSerialize\b"
    # Graph node layout (positions, sizes)
    r"|NodePosX="
    r"|NodePosY="
    r"|NodeWidth="
    r"|NodeHeight="
    # Graph node metadata
    r"|ErrorMsg="
    r"|NodeComment=\"\""
    r"|bCommentBubbleVisible="
    r"|bCommentBubblePinned="
    r"|bHasCompilerMessage="
    r"|CompilerMessageSeverity="
    r"|EnabledState="
    r"|bIsRenamePending="
    # Pin connection data (CustomProperties Pin ...)
    r"|CustomProperties\s+Pin\s*\("
    # Serialized node arrays (Nodes(...) = ...)
    r"|Nodes\("
    # Pin ID mappings
    r"|PinOutputToPinDefaultPersistentId\("
    # Shader LUT data
    r"|ShaderLUT\("
    # Sync versions
    r"|LastSyncedVersion="
    # Object metadata
    r"|ObjectFlags="
    r"|ExportPath="
    r"|Source=\"/Script/"
    r")",
    re.IGNORECASE,
)

# ── Strip ExportPath from Begin Object lines ──
_EXPORT_PATH_RE = re.compile(r'\s+ExportPath="[^"]*"')


def export(asset_path, out_dir=None):
    """
    Export a Niagara System's structure via T3D serialization.

    Args:
        asset_path: e.g. "/Game/NS_Fountain"
        out_dir: output directory (default: .claude/niagara/)

    Returns:
        Path to filtered output file, or None on failure.
    """
    out_dir = out_dir or _DIR
    os.makedirs(out_dir, exist_ok=True)

    obj = unreal.load_asset(asset_path)
    if not obj:
        unreal.log_error(f"[NiagaraExport] Cannot load: {asset_path}")
        return None

    name = asset_path.split("/")[-1].split(".")[0]
    t3d_path = os.path.join(out_dir, f"{name}.t3d")

    # ── T3D Export ──
    task = unreal.AssetExportTask()
    task.set_editor_property("Object", obj)
    task.set_editor_property("Filename", t3d_path)
    task.set_editor_property("bAutomated", True)
    task.set_editor_property("bReplaceIdentical", True)
    task.set_editor_property("bPrompt", False)

    if not unreal.Exporter.run_asset_export_task(task):
        errs = []
        try:
            errs = list(task.get_editor_property("Errors"))
        except Exception:
            pass
        unreal.log_error(f"[NiagaraExport] T3D export failed: {errs}")
        return None

    raw_size = os.path.getsize(t3d_path)
    unreal.log(f"[NiagaraExport] T3D raw: {t3d_path} ({raw_size:,} bytes)")

    # ── Filter for LLM reading ──
    txt_path = os.path.join(out_dir, f"{name}.txt")
    stats = _filter(t3d_path, txt_path)
    txt_size = os.path.getsize(txt_path)

    unreal.log(
        f"[NiagaraExport] Filtered: {txt_path} "
        f"({txt_size:,} bytes, {stats['kept']} lines, "
        f"{stats['skipped']} skipped, {stats['blocks_skipped']} blocks skipped)"
    )

    print(f"\n{'='*60}")
    print(f"  Asset:       {asset_path}")
    print(f"  T3D raw:     {t3d_path} ({raw_size:,} bytes)")
    print(f"  Filtered:    {txt_path} ({txt_size:,} bytes)")
    print(f"  Reduction:   {100 - txt_size * 100 // max(raw_size, 1)}%")
    print(f"{'='*60}\n")

    return txt_path


def _filter(src, dst):
    """Filter T3D text: skip noise blocks, noise lines, strip ExportPath."""
    stats = {"kept": 0, "skipped": 0, "blocks_skipped": 0}
    skip_depth = 0  # >0 means we're inside a block to skip

    with open(src, "rb") as probe:
        prefix = probe.read(4)

    if prefix.startswith(b"\xff\xfe"):
        input_encoding = "utf-16-le"
    elif prefix.startswith(b"\xfe\xff"):
        input_encoding = "utf-16-be"
    elif len(prefix) >= 4 and prefix[1] == 0 and prefix[3] == 0:
        input_encoding = "utf-16-le"
    elif len(prefix) >= 4 and prefix[0] == 0 and prefix[2] == 0:
        input_encoding = "utf-16-be"
    else:
        input_encoding = "utf-8"

    with open(src, "r", encoding=input_encoding, errors="replace") as fin, \
         open(dst, "w", encoding="utf-8") as fout:

        for line in fin:
            stripped = line.strip()

            # ── Inside a skipped block: track depth ──
            if skip_depth > 0:
                if stripped.startswith("Begin "):
                    skip_depth += 1
                elif stripped.startswith("End "):
                    skip_depth -= 1
                stats["skipped"] += 1
                continue

            # ── Check if entering a block to skip ──
            if stripped.startswith("Begin "):
                should_skip = False
                for block_name in _SKIP_BLOCKS:
                    if block_name in stripped:
                        should_skip = True
                        break
                if should_skip:
                    skip_depth = 1
                    stats["blocks_skipped"] += 1
                    stats["skipped"] += 1
                    continue

                # Strip ExportPath from Begin Object lines (very long, redundant)
                line = _EXPORT_PATH_RE.sub("", line)

            # ── Skip empty lines ──
            if not stripped:
                stats["skipped"] += 1
                continue

            # ── Skip noise property lines ──
            if _SKIP_LINE.match(stripped):
                stats["skipped"] += 1
                continue

            # ── Skip very long lines (serialized binary/array data) ──
            if len(stripped) > 1000:
                stats["skipped"] += 1
                continue

            fout.write(line)
            stats["kept"] += 1

    return stats


# ── Load message ──
unreal.log("[NiagaraExport v2] Ready. Usage:")
unreal.log("  import niagara_export")
unreal.log("  niagara_export.export('/Game/NS_Fountain')")
