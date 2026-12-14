"use client";

import { CopyCommands } from "./RuntimeGate";
import { useResource } from "./useResource";
import styles from "./application.module.css";
import local from "./catalog.module.css";

type FormatReference = {
  workspace_root: string;
  workspace: string;
  components?: Record<string, { name: string; responsibility: string }>;
  formats: {
    id: string;
    name: string;
    files: string;
    storage: string;
    load: string;
    schema_owner?: string;
    portability?: string;
  }[];
};

export default function HelpPage() {
  const formats = useResource<FormatReference>("/formats");
  return (
    <main className={styles.page}>
      <section className={styles.intro}>
        <span className={styles.eyebrow}>GET STARTED</span>
        <h1>Start with a live robot run.</h1>
        <p>
          Start pairs a pretrained policy with its robot and environment.
          Simulate shows the camera and outcomes; Train provides the Panda
          fine-tuning path; Runs keeps your history. Library contains the
          resources for custom experiments.
        </p>
        <div className={styles.actions}>
          <a className={styles.primary} href="/">
            Go to Start
          </a>
          <a className={styles.secondaryButton} href="/examples/">
            Browse examples
          </a>
        </div>
      </section>
      <section id="training" className={styles.section}>
        <h2>Train the Panda policy</h2>
        <p>
          Open Train for the pinned LIBERO dataset and π0.5 fine-tuning
          commands. Training runs in RoboPolicy's terminal runtime. Prepare a
          release, open it in Models, then compare it with the parent on the
          same tasks and seeds.
        </p>
        <a href="/train/">Open Panda training</a>
      </section>
      <div className={styles.helpGrid}>
        <section>
          <h2>Your first run</h2>
          <ol className={styles.steps}>
            <li>
              <strong>Open Start and press Run Panda pushing.</strong>
              <p>
                The matching robot, environment and pretrained policy are
                selected for you.
              </p>
            </li>
            <li>
              <strong>Follow setup and watch the camera.</strong>
              <p>
                First use installs dependencies. Progress and logs stay visible
                while the environment and policy load.
              </p>
            </li>
            <li>
              <strong>Inspect the result.</strong>
              <p>
                Native task outcomes appear next to the camera. Play the saved
                recording or run another attempt.
              </p>
            </li>
            <li>
              <strong>Continue your experiment.</strong>
              <p>
                Train describes dataset-based Panda fine-tuning. Runs reopens
                simulations and checkpoints; Library holds models, data and
                reusable packages.
              </p>
            </li>
          </ol>
        </section>
        <section>
          <h2>Common questions</h2>
          <article className={styles.answer}>
            <h3>Why is the robot still?</h3>
            <p>
              Check Selected control. Zero actions deliberately sends zero
              commands. Choose Try motion check and run again to test movement,
              or select your compatible learned policy.
            </p>
          </article>
          <article className={styles.answer}>
            <h3>Which robot and controller are used?</h3>
            <p>
              The active setup is Franka Panda in LIBERO, with scene and wrist
              cameras and its native pose controller. A saved policy must match
              those observation and action conventions. Existing experiments
              keep their original robot and runtime definitions.
            </p>
          </article>
          <article className={styles.answer}>
            <h3>Can I leave the workbench during a run?</h3>
            <p>
              Yes. Jobs continue in the local server. Returning restores the
              selected run, logs and cancel control. Runs lists the other saved
              jobs.
            </p>
          </article>
        </section>
      </div>
      <section className={styles.section} id="data-formats">
        <h2>Data formats and storage</h2>
        <p>
          Environments, policies, pipelines, workflows and settings share one
          portable package format. Install a package directory or ZIP in{" "}
          <a href="/packages/">Packages</a>. Put the source anywhere on the
          machine running this server, then install it; copying files into a
          folder alone does not register them.
        </p>
        <p>
          RoboGoGoGo executes policies and records robot behavior. RoboPolicy
          trains and exports policies. The shared SDK defines portable package
          contracts; each native dataset or checkpoint keeps its own format.
          Moving content preserves its identity. Running it on another robot or
          backend requires a compatible observation/action adapter.
        </p>
        {formats.loading && <p>Loading the format reference…</p>}
        {formats.error && (
          <p role="alert">
            {formats.error}{" "}
            <button
              className={styles.secondaryButton}
              onClick={() => void formats.refresh().catch(() => {})}
            >
              Retry
            </button>
          </p>
        )}
        {formats.data && (
          <>
            <p>
              Your server workspace (W):{" "}
              <code>{formats.data.workspace_root}</code>
            </p>
            <div className={local.tableWrap}>
              <table>
                <caption>
                  Supported formats, storage locations and loading steps
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Part and format</th>
                    <th scope="col">Contract owner</th>
                    <th scope="col">Where to store it</th>
                    <th scope="col">How to load it</th>
                  </tr>
                </thead>
                <tbody>
                  {formats.data.formats.map((item) => (
                    <tr key={item.id}>
                      <th scope="row">
                        {item.name}
                        <br />
                        <code>{item.files}</code>
                        {item.portability && (
                          <p>
                            {
                              (
                                {
                                  "portable-content": "Portable content",
                                  "native-artifact":
                                    "Native framework or recording format",
                                  "host-bound":
                                    "Workspace or machine-specific record",
                                } as Record<string, string>
                              )[item.portability]
                            }
                          </p>
                        )}
                      </th>
                      <td>
                        {formats.data?.components?.[item.schema_owner ?? ""]
                          ?.name ?? "Format-specific"}
                      </td>
                      <td>{item.storage}</td>
                      <td>{item.load}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
        <p>
          <a
            href="https://github.com/RoboGoGoGo/RoboGoGoGo/blob/main/docs/data-standard.md"
            target="_blank"
            rel="noreferrer"
          >
            Shared data standard and project responsibilities
          </a>
        </p>
        <h3>From robopolicy to this workbench</h3>
        <p>
          Export a compatible prepared release as a ZIP, then install the ZIP in
          Packages and choose Open package workflow.
        </p>
        <CopyCommands
          commands={[
            "robopolicy release package --release models/lift --id mylab/lift --archive --output runs/packages/lift.zip",
          ]}
        />
        <p>
          Add <code>--evaluation</code> to use the recorded seeds and step cap.
          Environment and policy components use <code>--kind environment</code>{" "}
          or <code>--kind policy</code>. The release must declare a supported
          simulator and controller binding.
        </p>
      </section>
      <section className={styles.section}>
        <h2>Start the main app</h2>
        <p>
          From a checkout, use the local launcher. It creates its own Python
          environment and serves the bundled frontend.
        </p>
        <CopyCommands commands={["./robogogogo"]} />
        <p className={styles.secondary}>
          The workbench uses port 8765. Use <code>--port</code> to choose
          another port, or run <code>make robogogogo PORT=8876</code>.
        </p>
      </section>
      <section className={styles.section}>
        <h2>Detailed guides</h2>
        <div className={styles.prototypeLinks}>
          <a
            href="https://github.com/RoboGoGoGo/RoboGoGoGo/blob/main/docs/data-formats.md"
            target="_blank"
            rel="noreferrer"
          >
            Data formats and storage reference
          </a>
          <a
            href="https://github.com/RoboGoGoGo/RoboGoGoGo/blob/main/docs/visual-workflows.md"
            target="_blank"
            rel="noreferrer"
          >
            Workflow guide
          </a>
          <a
            href="https://github.com/RoboGoGoGo/RoboGoGoGo/blob/main/docs/simulation-library.md"
            target="_blank"
            rel="noreferrer"
          >
            Robot & asset library
          </a>
          <a
            href="https://github.com/RoboGoGoGo/RoboGoGoGo/blob/main/docs/platform.md"
            target="_blank"
            rel="noreferrer"
          >
            Policy integration
          </a>
        </div>
      </section>
    </main>
  );
}
