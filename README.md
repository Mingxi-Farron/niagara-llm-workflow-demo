# Niagara LLM Workflow Demo

This is a minimal Unreal Engine demo project for the `niagara-llm-workflow` article and exporter.

The project demonstrates the base Niagara export workflow:

```text
Niagara asset
  -> Python exporter
  -> raw .t3d file
  -> filtered .txt file
  -> LLM-readable Niagara logic
```

This demo does not require Unreal MCP. The MCP plugin workflow is covered separately in `https://github.com/Mingxi-Farron/unreal_mcp_niagara_toolset.git`.

## Tested With

- Unreal Engine 5.8
- Windows 11

The original Niagara workflow is expected to work across Unreal Engine 5.x if Niagara's text export structure remains compatible, but this demo project is saved as a UE 5.8 project.

## Contents

```text
Config/
Content/
  LVL_Test.umap
  NS_Fountain.uasset
  Python/
    niagara_export.py
ExpectedExports/
  NS_Fountain.t3d
  NS_Fountain.txt
niagara-llm-workflow-demo.uproject
```

## Run The Exporter

1. Open `niagara-llm-workflow-demo.uproject` in Unreal Engine 5.8.
2. Open the Unreal Python console or Output Log command line.
3. Run:

```python
import niagara_export
niagara_export.export(
    "/Game/NS_Fountain",
    r"C:/claudeProjects/niagara-llm-workflow-demo/ExpectedExports",
)
```

The exporter writes:

```text
ExpectedExports/NS_Fountain.t3d
ExpectedExports/NS_Fountain.txt
```

Use the `.txt` file as the LLM-readable version of the Niagara system.

## Expected Output

`ExpectedExports/` contains reference output generated from the included `NS_Fountain` Niagara asset:

```text
ExpectedExports/NS_Fountain.t3d
ExpectedExports/NS_Fountain.txt
```

The expected filtered text output is about 41 KB for this small demo asset.

## Notes

- This project intentionally does not include the Unreal MCP plugin.
- Runtime/generated Unreal folders are excluded through `.gitignore`.
- Local agent folders such as `.claude/` and `.codex/` are excluded from the repo.
- The Python exporter is provided for editor-side analysis workflows, not packaged runtime gameplay.
