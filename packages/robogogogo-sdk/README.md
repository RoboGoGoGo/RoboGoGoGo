# RoboGoGoGo Package SDK

Build, verify and share robot experiments from Python. A workflow can
depend on a pipeline, which in turn depends on an environment and a policy.
The SDK checks the exact versions and files you received before you load
them into a workbench.

The distribution is `robogogogo-sdk`. Import it as `robogogogo_sdk`.
It runs independently of the browser application, simulators and model
frameworks. Python 3.11+ and `jsonschema` are sufficient for the SDK.

## Install

Install the SDK alone from the public repository with Git and pip.

```sh
python -m pip install "robogogogo-sdk @ git+https://github.com/RoboGoGoGo/RoboGoGoGo.git#subdirectory=packages/robogogogo-sdk"
```

To follow the examples, use a checkout instead. Run the snippets below
from the **RoboGoGoGo repository root**.

```sh
git clone https://github.com/RoboGoGoGo/RoboGoGoGo.git
cd RoboGoGoGo
python -m pip install -e packages/robogogogo-sdk
```

## Verify a package

The repository includes a complete [Pendulum example](../../examples/packages).
This check reads the workflow manifest, validates its entry and checks
the declared inventory. It runs without starting a simulation.

```python
from pathlib import Path
from robogogogo_sdk import PackageReference, verify_package

path = Path("examples/packages/pendulum-workflow")
manifest = verify_package(path)
identity = PackageReference.from_directory(path)
print(manifest["kind"], identity.id, identity.version)
print(identity.sha256)
```

The first line prints `workflow example/pendulum-workflow 0.1.0`.
The second is the SHA-256 of the original `package.json` bytes.
Reformatting the JSON changes that identity even if the parsed data
stays the same. Record the digest alongside the package ID and version.

## Choose a package kind

| Kind | What it contains | Example |
| --- | --- | --- |
| `environment` | Task presets, observations and controls | [Pendulum](../../examples/packages/pendulum-environment) |
| `policy` | A controller description or model recipe | [Zero actions](../../examples/packages/zero-policy) |
| `pipeline` | Reusable graph with input and output ports | [Simulation pipeline](../../examples/packages/pendulum-pipeline) |
| `workflow` | An experiment that connects nodes and outputs | [Pendulum workflow](../../examples/packages/pendulum-workflow) |
| `settings` | Defaults such as seeds and step budgets | [Short run](../../examples/packages/short-settings) |

Use `manifest_schema()` to configure an editor for `package.json` and
`entry_schema("workflow")` for the workflow entry. The workbench also
checks graph connections, runtime adapters and action semantics at
execution time. A structurally valid policy can still fail its task.

## Export and verify a complete bundle

This workflow pins a pipeline that uses two other packages. Provide all
four directories. The optional settings profile is outside this dependency
tree. Choose fresh output paths when you repeat the example.

```python
from pathlib import Path
from zipfile import ZipFile

from robogogogo_sdk import PackageReference, verify_bundle
from robogogogo_sdk.bundles import export_bundle

base = Path("examples/packages")
folders = [base / name for name in (
    "pendulum-environment", "zero-policy", "pendulum-pipeline", "pendulum-workflow"
)]
root = PackageReference.from_directory(folders[-1])
export_bundle(folders, "pendulum.zip", root=root.sha256)

with ZipFile("pendulum.zip") as bundle:
    bundle.extractall("pendulum-check")
verified = verify_bundle("pendulum-check")
assert verified["root"]["sha256"] == root.sha256
print(verified["root"]["id"], len(verified["packages"]))  # example/pendulum-workflow 4
```

This example extracts the archive you just created locally. The bundle
contains `bundle.json` and one `packages/<manifest-sha>/` directory per
package. Each inventory retains its own licenses, model weights and entry
document. Runtime adapters and Python environments are installed separately.

| Problem | What to check |
| --- | --- |
| Changed file | Compare the byte count and SHA-256 against the manifest. |
| Missing dependency | Include the exact ID, version and manifest digest declared by the parent. |
| Unexpected extra package | Provide only the root and its transitive dependencies. |
| Changed model or configuration | Seal a new version and update the manifests that depend on it. |
| Valid bundle, failed execution | Check the installed adapter, native simulator and model input contract. |

Choose `export_package` if the recipient already has the dependencies.
Choose `export_bundle` to carry all of them together. For a destination
running the application, use **Packages → Verify and install package**
to import the bundle.

## Author a package from a model release

The following sections cover release bindings, portable references and
the contracts introduced across SDK versions. Examples using `models/lift`
assume an existing RoboPolicy inference release.

```python
from robogogogo_sdk.builders import from_release

from_release(
    "models/lift", "packages/lift", identity="example/lift",
    package_version="0.1.0", evaluation=True,
)
```

This verifies a data-only RoboPolicy release, copies only its declared inventory
and preserves its model card, license and evidence. The native adapter currently
supports robomimic 0.5.0 / robosuite 1.5.1 / MuJoCo 3.3.7. Unsupported bindings fail
before writing an output package. New outputs are published atomically after
verification; existing releases and package directories are never overwritten.

The default `workflow` kind includes one 400-step demonstration. `evaluation=True`
uses the recorded simulation seeds and step cap (at most 32 distinct seeds below
2^32, matching the local workbench). `kind="environment"` and `kind="policy"`
create reusable components. Evaluation applies only to complete workflows.
Packages require RoboGoGoGo 0.20.0+; paths resolve when installed on the executing
machine. No simulator, application, `torch` or `robopolicy` import is needed to author
or verify them. Creating a package does not add benchmark evidence.

See the [package standard](../../docs/package-standard.md) for migration details.

## Schemas and single-package archives

Version 0.3 adds `entry_schema(kind)` for all five package kinds and validates
entries during `verify_package()`. These are structural schemas; the application
still validates graph ports, native adapters and model contracts. `data_formats()`
returns the common format/storage/import catalog used by both CLIs and Help.

```python
from robogogogo_sdk import entry_schema, data_formats
from robogogogo_sdk.archives import export_package

schema = entry_schema("pipeline")
export_package("packages/lift", "exports/lift.zip")
```

ZIP export inventories only verified declared files, preserves the manifest and
never overwrites its output. Dependencies remain separate packages. See
[the format and storage guide](../../docs/data-formats.md) and
[all five examples](../../examples/packages/README.md).

## Bundle format and limits

Version 0.4 adds self-contained dependency bundles. A bundle's `bundle.json`
(`robogogogo-package-bundle-v1`) pins one root and every transitive dependency by
ID, version and manifest SHA256. Each unchanged package inventory lives at
`packages/<manifest-sha>/`; original entry documents, licenses and weights keep
their hashes. The verifier rejects missing/conflicting dependencies, cycles,
unrelated packages, unlisted files and changed inventories.

```python
from robogogogo_sdk import bundle_schema, verify_bundle
from robogogogo_sdk.bundles import export_bundle
from robogogogo_sdk.packages import sha256

export_bundle(
    ["packages/environment", "packages/policy", "packages/workflow"],
    "exports/experiment-bundle.zip",
    root=sha256("packages/workflow/package.json"),
)
# verify_bundle("extracted-bundle") checks the complete directory without an app.
```

Provide the exact transitive closure; this API does not scan a workspace or fetch
missing packages. Bundles allow at most 256 distinct package IDs and 65,537 files
including manifests. Application import adds an aggregate byte budget, native
graph checks and atomic publication of the complete set. `export_package` retains
its original single-package behavior. Runtime adapters and Python environments
are installed separately by the consuming application.

## Portable references

Version 0.5 exposes `BlobReference`, `PackageReference` and
`reference_schema("blob" | "package")`. Their schemas derive from the existing
package-v1 inventory and dependency fields; no new wire shape or storage provider
is introduced. Bundles and local locks use the same package identity models.

```python
from robogogogo_sdk import BlobReference, PackageReference

package = PackageReference.from_directory("packages/lift")
manifest = BlobReference.from_file("packages/lift/package.json")
assert package.sha256 == manifest.sha256
manifest.verify_file("downloaded/package.json")
```

Persistence adapters can store these references in private DB records and resolve
them through their chosen storage layer. Keep ownership IDs, locations, access
URLs, cache state and dispatch/lease data outside the shared reference. Preserve
the original manifest bytes; JSON reserialization is not identity-preserving.

Version 0.6 adds schema owners, producers/consumers, portability classes and
compatibility gates to `data_formats()`. The [shared data standard](../../docs/data-standard.md)
defines their meaning. Wire formats and existing content hashes remain unchanged;
training runs, resume checkpoints and workbench evaluation suites are cataloged
separately from inference releases and portable packages.

## Model bindings and datasets

Version 0.7 adds an explicit `pi05-libero-v1` inference-release binding. It
checks environment/tokenizer identities, saved model semantics and the separate
qualified model runtime. Its default workflow uses native Panda LIBERO cameras,
EEF state and OSC actions with a 280-step cap; RoboGoGoGo 0.21.0+ is required.
The binding permits execution in declared LIBERO suites and makes no task-success
claim. Offline evidence cannot be exported as a recorded simulation evaluation.
Existing robomimic bindings and their 0.20.0+ package requirement remain supported.
Gemma model terms remain attached to derived PI05 weights; application-code
licensing does not replace upstream weight terms.

Version 0.7.1 accepts Hugging Face `tokenizer.json` assets up to 64 MB. Literal
vocabulary, merge and added-token text may contain slashes; other fields retain
portable-path checks. Manifest, entry and ordinary JSON limits remain 8 MB.
Every tokenizer asset still requires its inventory size and SHA256 to match.

Version 0.8 adds bounded online SAC requests and the `sb3-sac-state-v1` release
binding. Native task/controller semantics, observation structure, reward settings,
actor configuration and normalization travel with the existing release format.
Inference artifacts contain safetensors and JSON; optimizer/replay state remains
in private training checkpoints. The SDK imports no simulator or model framework.

Physical settings use `robogogogo_sdk.physics.settings(...)`. The versioned
`robogogogo-physics-v1` profile records units and native physical conditions.
Policy interface identity includes observation semantics; mass and friction
conditions remain in the full environment definition and evaluation evidence.

Native generated datasets use the existing `robopolicy-dataset-v1` index and
`robogogogo-workbench-episode-v1` recordings. `robogogogo_sdk.datasets` provides
`canonical_contract`, `contract_hash`, `read_dataset_manifest` and safe relative
file resolution without importing a simulator or learner. Contract hashes remain
compatible with existing RoboPolicy checkpoints. Train/validation layout seeds
must be disjoint; native failures remain indexed. File hashes and actual episode
contents are verified by RoboGoGoGo before transfer or inspection.

## Scenario component models

SDK 0.11 adds `robogogogo_sdk.scenarios`: versioned environment, robot, sensor rig,
asset, task, skill, program, binding and scenario definitions; exact component
references; composition/generation schemas; and portable resolution-lock integrity
checks. These domain models fit inside existing environment content. They do not
add package kinds or change existing episode, dataset or inference-release bytes.
The module imports no application, simulator, NumPy or model framework. Native
execution compatibility is established separately by installed provider bindings.

The SDK is licensed under [Apache-2.0](LICENSE).
