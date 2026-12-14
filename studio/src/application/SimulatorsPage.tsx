"use client";

import { useState } from "react";
import type { Catalog } from "../workbench/types";
import { useResource } from "./useResource";
import styles from "./application.module.css";
import local from "./simulators.module.css";

export default function SimulatorsPage() {
  const { data, error, loading, refresh } = useResource<Catalog>("/catalog");
  const [search, setSearch] = useState("");
  const [suite, setSuite] = useState("all");
  const terms = search.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const tasks = (data?.presets ?? []).filter(
    (task) =>
      (suite === "all" || task.category === suite) &&
      terms.every((term) =>
        `${task.name} ${task.description}`.toLowerCase().includes(term),
      ),
  );
  return (
    <main className={styles.page}>
      <section className={styles.intro}>
        <span className={styles.eyebrow}>LIBERO · FRANKA PANDA</span>
        <h1>One robot. Forty tasks.</h1>
        <p>
          Choose a task from the four suites covered by the Panda training
          dataset. Every task uses LIBERO's native scene, wrist camera and pose
          controller.
        </p>
        <p>
          These are task definitions. Check the selected policy's support and
          measure its outcome on each task.
        </p>
      </section>
      {loading && <p role="status">Loading LIBERO tasks…</p>}
      {error && (
        <div role="alert">
          <p>{error}</p>
          <button onClick={() => void refresh()}>Retry</button>
        </div>
      )}
      <label>
        Suite
        <select
          aria-label="LIBERO suite"
          className={local.field}
          value={suite}
          onChange={(e) => setSuite(e.target.value)}
        >
          <option value="all">All four suites</option>
          <option value="libero_spatial">Spatial</option>
          <option value="libero_object">Object</option>
          <option value="libero_goal">Goal</option>
          <option value="libero_10">Long horizon</option>
        </select>
      </label>
      <label>
        Search tasks
        <input
          className={local.field}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="bowl, drawer, stove…"
        />
      </label>
      <p role="status">{tasks.length} tasks shown</p>
      <div className={`${styles.grid} ${styles.twoColumns}`}>
        {tasks.map((task) => (
          <article className={styles.card} key={task.id}>
            <div className={styles.cardContent}>
              <span className={styles.tag}>
                {task.category.replaceAll("_", " ")}
              </span>
              <h2>{task.description}</h2>
              <a
                className={styles.primary}
                href={`/simulate/?preset=${encodeURIComponent(task.id)}`}
              >
                Open task
              </a>
            </div>
          </article>
        ))}
      </div>
    </main>
  );
}
