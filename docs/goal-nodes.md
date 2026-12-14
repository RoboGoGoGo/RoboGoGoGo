# Instructions and goal nodes

The robot application accepts text instructions beside the scene. In the
advanced editor, a Goal node supplies the same kind of text input to a compatible
policy or planner.

The submitted text is delivered to the language-conditioned policy. It does not
change the environment's physics or original task evaluator. A state-only or
numeric-goal policy does not gain language understanding from a Goal node.

Follow-up instructions in the robot application preserve scene state and clear
cached action chunks. Pause and Reset are explicit controls; they are separate
from learned interpretation of a sentence.

## Outcome interpretation

- Instruction delivery means the model received text input.
- Native task success means the original simulator criterion was met.
- Requested-goal completion needs an independent evaluator; otherwise it stays
  unknown.

Current policies can repeat the benchmark task despite changed instructions.
See [robot application limits](robot-application.md) and
[evaluation suites](evaluation-suites.md).
