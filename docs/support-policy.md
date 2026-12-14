# Setup and troubleshooting

The current application supports Panda policy execution in LIBERO, live camera
inspection, recorded episodes, compatible model imports and a RoboPolicy
training handoff. Arbitrary instruction following remains unreliable; a robot
that moves or reaches a native benchmark goal has not necessarily completed a
user's request.

## Diagnose an installation

Open **Settings → Installation and runtime checks**, or run:

```sh
./robogogogo doctor
./robogogogo doctor --json
./robogogogo doctor --self-test
```

The self-test inspects a supplied recording. It does not run fresh model
inference or establish policy competence. Optional simulator/model runtimes
are prepared separately when needed.

## Common problems

| Problem | What to check |
|---|---|
| Scene or model is preparing | Open run details for setup progress; first use can download large assets |
| GPU unavailable | Check the driver and selected device; the CPU policy path is slower |
| Policy repeats the benchmark task | This is a known command-following limitation, not proof that a new instruction was obeyed |
| Native task success appears for a different request | The benchmark evaluator still checks the scene's original criterion |
| Session stopped | Inspect its error before resetting; earlier recordings remain available |
| Model import rejected | Match the robot, cameras, action convention, processors and required runtime |

## Update a running checkout

Wait for active instructions and jobs to finish, close the robot session, stop
the server, and launch it again after updating application code. Reloading a
browser does not update Python modules already imported by the server.

Keep the workspace when updating. It contains recordings, assets and isolated
runtimes. A new runtime profile can use a separate directory without removing
an earlier setup. Preserve the original policy and runtime identities when
reproducing an older result.

Logs and diagnostic output remain local. Review paths, credentials and dataset
contents before choosing to share them in an issue. No diagnostic upload is
required to use the application.
