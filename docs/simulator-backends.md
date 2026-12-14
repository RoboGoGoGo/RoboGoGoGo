# Simulation and backend scope

The current application uses **LIBERO with Franka Panda**. Its execution binding
provides two RGB camera streams, eight state values and seven native controls
for end-effector pose and gripper motion. Control runs at 20 Hz; the selected
LeRobot demonstration dataset is recorded at 10 Hz. Retain the recipe's timing,
normalization and preprocessing conventions.

Model and simulator runtimes are isolated. The launcher prepares the required
runtime and upstream assets on first use. Assets and checkpoints retain their
upstream licenses.

A backend's reset/step interface, policy compatibility and task competence are
separate concerns. Successful setup or robot movement does not prove that an
arbitrary instruction was followed.

Additional backend adapters remain in the code for existing workflows and
explicit integrations. They are not part of the default Panda/LIBERO offering.
Use [custom environment contracts](custom-environments.md) and
[adapter development](adapter-development.md) when maintaining such bindings.
