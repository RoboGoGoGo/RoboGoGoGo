"use client";

import styles from "./application.module.css";
import SourceBadge from "./SourceBadge";

const examples = [
  {
    id: "pi05-libero",
    title: "Run π0.5 with Panda",
    tag: "Live policy · NVIDIA GPU required",
    image: "openvla",
    description:
      "Run the published π0.5 checkpoint with its LIBERO cameras, state and pose-control binding. Inspect native task outcomes and retain every attempt.",
    action: "Open Panda simulation",
  },
  {
    id: "vla-demo",
    title: "Inspect a recorded Panda attempt",
    tag: "Supplied recording · no GPU needed",
    image: "openvla",
    description:
      "Replay an existing LIBERO OpenVLA episode with scene and wrist cameras, robot state and actions. Playback does not run a model.",
    action: "Open recording",
  },
];

export default function ExamplesPage() {
  return (
    <main className={styles.page}>
      <section className={styles.intro}>
        <span className={styles.eyebrow}>WORKFLOW EXAMPLES</span>
        <h1>Choose a starting point.</h1>
        <p>
          Run a policy or inspect a recording on the same Panda robot. Choose
          additional tasks from the LIBERO task library.
        </p>
      </section>
      <section aria-label="Workbench examples">
        <div className={`${styles.grid} ${styles.twoColumns}`}>
          {examples.map((example) => (
            <article className={styles.card} key={example.id}>
              <img
                src={`/examples/${example.image}.jpg`}
                alt="Franka Panda in LIBERO"
              />
              <div className={styles.cardContent}>
                <SourceBadge
                  origin={example.id === "vla-demo" ? "example" : "published"}
                >
                  {example.id === "vla-demo"
                    ? "Bundled example"
                    : "Starter setup · no run yet"}
                </SourceBadge>
                <span className={styles.tag}>{example.tag}</span>
                <h2>{example.title}</h2>
                <p>{example.description}</p>
                <a
                  className={styles.primary}
                  href={
                    example.id === "vla"
                      ? "/models/"
                      : `/simulate/?template=${example.id}`
                  }
                >
                  {example.action}
                </a>
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
