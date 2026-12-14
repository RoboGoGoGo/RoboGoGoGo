# Documentation

RoboGoGoGo currently focuses on Panda policy execution in LIBERO. Start with
installation and the robot application guide.

| Guide | Contents |
|---|---|
| [Installation](installation.md) | Launch the app, choose a workspace and prepare dependencies |
| [Robot application](robot-application.md) | Instructions, live cameras, pause/reset and current behavior limits |
| [Navigation](app-navigation.md) | Simulation, models, datasets, training handoff and saved runs |
| [Model releases](model-releases.md) | Import and execute a compatible inference release |
| [Data formats](data-formats.md) | Recording, dataset and model formats; local storage |
| [Shared data contracts](data-standard.md) | Observation/action compatibility and artifact identities |
| [Evaluation](evaluation-suites.md) | Compare policy versions under declared conditions |
| [Troubleshooting](support-policy.md) | Setup failures, diagnostics and restarting safely |
| [Development](development.md) | Python/frontend checks and packaging |

The instruction interface does not establish reliable arbitrary command
following. Read the behavior limits before treating an execution result as
completion of a requested goal.

Other guides document advanced or legacy interfaces. They do not expand the
active Panda/LIBERO support scope. `site.json` selects the user guides exported
to the project website.
