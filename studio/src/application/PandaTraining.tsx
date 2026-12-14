"use client";

import { useResource } from "./useResource";
import { CopyCommands } from "./RuntimeGate";
import styles from "./application.module.css";

type Guide = {
  working_directory: string;
  dataset: {
    episodes: number;
    tasks: number;
    files_present: boolean;
    directory: string | null;
  };
  setup_commands: string[];
  training_commands: string[];
  release_commands: string[];
  requirements: string;
  scope: string;
};

export default function PandaTraining() {
  const { data, error, loading, refresh } =
    useResource<Guide>("/panda-training");
  return (
    <>
      <section className={styles.intro}>
        <span className={styles.eyebrow}>TRAIN · PANDA / LIBERO</span>
        <h1>Fine-tune a Panda policy.</h1>
        <p>
          Start from the published π0.5 LIBERO checkpoint. RoboPolicy fine-tunes
          its action expert using camera images, robot state, task instructions
          and recorded actions.
        </p>
      </section>
      {loading && <p role="status">Checking the training setup…</p>}
      {error && (
        <div role="alert">
          <p>{error}</p>
          <button onClick={() => void refresh()}>Retry</button>
        </div>
      )}
      {data && (
        <>
          <section className={styles.section}>
            <h2>LIBERO demonstration dataset</h2>
            <p>
              {data.dataset.episodes.toLocaleString()} demonstrations across{" "}
              {data.dataset.tasks} tasks, using the same Panda robot. The recipe
              reserves episodes for validation.
            </p>
            <p>
              {data.dataset.files_present
                ? "Local dataset files are present."
                : "Download the pinned dataset during setup."}
            </p>
            {data.dataset.directory && (
              <p>
                <code>{data.dataset.directory}</code>
              </p>
            )}
            <p>
              Dataset frames are recorded at 10 Hz. The existing policy binding
              runs native LIBERO control at 20 Hz; retain the recipe and binding
              conventions.
            </p>
            <a
              href="https://huggingface.co/datasets/lerobot/libero"
              target="_blank"
              rel="noreferrer"
            >
              Dataset source
            </a>
          </section>
          <section className={styles.section}>
            <h2>Run fine-tuning through RoboPolicy</h2>
            <p>{data.requirements}</p>
            <p>{data.scope}</p>
            <p>
              Working directory: <code>{data.working_directory}</code>
            </p>
            {data.setup_commands.length > 0 ? (
              <details>
                <summary>Setup commands</summary>
                <CopyCommands commands={data.setup_commands} />
              </details>
            ) : (
              <p>
                Local runtime, model and tokenizer files are present. Training
                checks their recorded identities.
              </p>
            )}
            <p>
              The starting experiment uses 2,000 updates at batch size two. Each
              command below uses a fresh output directory.
            </p>
            <CopyCommands commands={data.training_commands} />
          </section>
          <section className={styles.section}>
            <h2>Release, run and compare</h2>
            <p>
              After training finishes, use the same terminal to prepare an
              inference release. It will appear in Models when the RoboPolicy
              and RoboGoGoGo checkouts are siblings.
            </p>
            <CopyCommands commands={data.release_commands} />
            <p>
              Run the frozen parent and trained policy on the same tasks and
              reset seeds. Compare task success and inspect failures. A lower
              prediction loss alone does not establish a better policy.
            </p>
            <a className={styles.primary} href="/models/">
              Open saved policies
            </a>
          </section>
        </>
      )}
    </>
  );
}
