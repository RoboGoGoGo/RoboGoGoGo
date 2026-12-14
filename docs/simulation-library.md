# Panda task library

The default catalog contains 40 tasks using one Panda robot in LIBERO:
Spatial, Object, Goal and LIBERO-10. Open **Library → Environments** to filter
by suite or search task descriptions.

Selecting a task selects its native scene, initial-state distribution and
benchmark success criterion. It does not train a policy or establish that a
checkpoint can solve the task. Choose a compatible policy before running.

All active tasks use the declared Panda pose-control binding, scene/wrist
cameras and the policy's saved preprocessing. Do not substitute joint targets
for end-effector action channels or mix normalization from another checkpoint.

The home-page application keeps one scene alive across instructions. Changing
its requested instruction does not redefine the original LIBERO benchmark
criterion. See [the application guide](robot-application.md) for controls and
behavior limits.

Older environment definitions remain available to reopen saved experiments.
They are outside the default catalog; their observation/action contracts and
runtime dependencies remain attached to the original configurations.
