"use client";

import { useEffect, useState } from "react";
import { useResource } from "./useResource";
import OnlineTrainingPanel from "./OnlineTrainingPanel";
import PandaTraining from "./PandaTraining";
import type { Catalog } from "../workbench/types";
import styles from "./application.module.css";

function SavedInteractionRun() {
  const { data, error } = useResource<Catalog>(
    "/catalog?include_archived=true",
  );
  if (error) return <p role="alert">{error}</p>;
  return data ? (
    <OnlineTrainingPanel presets={data.presets} />
  ) : (
    <p role="status">Opening saved training run…</p>
  );
}

export default function TrainPage() {
  const [savedRun, setSavedRun] = useState(false);
  useEffect(() => {
    setSavedRun(new URL(location.href).searchParams.has("run"));
  }, []);
  return (
    <main className={styles.page}>
      {savedRun ? <SavedInteractionRun /> : <PandaTraining />}
    </main>
  );
}
