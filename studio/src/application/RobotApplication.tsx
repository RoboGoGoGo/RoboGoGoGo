"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../workbench/client";
import styles from "./application.module.css";
import local from "./robot-application.module.css";

type Message = {
  id: string;
  instruction: string;
  status: string;
  steps?: number;
  error?: string;
  observed_grasps?: string[];
};
type Snapshot = {
  policy: { recipe: string; device: string };
  session: string;
  job_status: string;
  error: string | null;
  messages: Message[];
  application: { phase: string; feedback?: { held_objects: string[] } };
};
type Scene = {
  available: boolean;
  observation?: { images: Record<string, string> };
};
const stopped = new Set(["succeeded", "failed", "cancelled", "interrupted"]);

function reply(message: Message) {
  if (message.error) return message.error;
  if (message.status === "running")
    return "Instruction sent to the policy. Its behavior is shown in the camera.";
  if (message.status === "queued") return "Queued while the robot prepares.";
  if (message.status === "paused") return "Paused in the current scene.";
  if (message.status === "replaced")
    return "Continuing with your next instruction.";
  if (message.observed_grasps?.length)
    return `Contact and lift observed: ${message.observed_grasps.join(", ")}. Check the camera for the current state.`;
  return `Attempt ended after ${message.steps ?? 0} steps. Goal completion is unverified.`;
}

export default function RobotApplication() {
  const [session, setSession] = useState("");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [scene, setScene] = useState<Scene | null>(null);
  const [instruction, setInstruction] = useState("");
  const [camera, setCamera] = useState("agentview");
  const [policy, setPolicy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const mounted = useRef(false);
  const end = useRef<HTMLDivElement>(null);
  const start = async () => {
    setError("");
    setSnapshot(null);
    setScene(null);
    try {
      const config = await api<{ policy_note: string }>("/robot");
      const value = await api<{ session: string }>("/robot/start", {});
      if (mounted.current) {
        setPolicy(config.policy_note);
        setSession(value.session);
      }
    } catch (failure) {
      if (mounted.current) setError((failure as Error).message);
    }
  };
  useEffect(() => {
    mounted.current = true;
    void start();
    return () => {
      mounted.current = false;
    };
  }, []);
  useEffect(() => {
    if (!session) return;
    let live = true,
      pending = false;
    const refresh = async () => {
      if (pending) return;
      pending = true;
      try {
        const [value, frame] = await Promise.all([
          api<Snapshot>(`/robot/${session}`),
          api<Scene>(`/jobs/${session}/scene`),
        ]);
        if (live) {
          setSnapshot(value);
          setScene(frame);
        }
      } catch (failure) {
        if (live) setError((failure as Error).message);
      } finally {
        pending = false;
      }
    };
    void refresh();
    const timer = setInterval(() => void refresh(), 800);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [session]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [snapshot?.messages.length]);
  const send = async (event?: FormEvent) => {
    event?.preventDefault();
    if (!instruction.trim() || !session || busy) return;
    const text = instruction;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api("/robot/instructions", { session, instruction: text });
      setInstruction("");
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const pause = async () => {
    if (!session) return;
    try {
      await api(`/robot/${session}/pause`, {});
      setNotice("Pause requested.");
    } catch (failure) {
      setError((failure as Error).message);
    }
  };
  const reset = async () => {
    setBusy(true);
    try {
      if (session) await api(`/robot/${session}/close`, {});
      setSession("");
      setNotice("");
      await start();
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const terminal = snapshot && stopped.has(snapshot.job_status);
  const picture = scene?.observation?.images[camera];
  const phase = snapshot?.application.phase ?? "preparing";
  return (
    <main className={styles.page}>
      <section className={styles.intro}>
        <span className={styles.eyebrow}>PANDA · LIBERO</span>
        <h1>Panda instructions.</h1>
        <p>
          Current checkpoints do not reliably follow changed instructions. They
          can repeat a scene's benchmark routine. Use the camera and recorded
          outcomes to inspect what the policy actually does.
        </p>
      </section>
      <div className={local.application}>
        <section className={local.scene} aria-label="Live robot scene">
          <div className={local.viewport}>
            {picture ? (
              <img
                src={picture}
                alt={
                  camera === "agentview"
                    ? "Live Panda scene camera"
                    : "Live Panda wrist camera"
                }
              />
            ) : (
              <p role="status">Preparing the robot, cameras and policy…</p>
            )}
          </div>
          <div className={local.toolbar}>
            <button
              aria-pressed={camera === "agentview"}
              onClick={() => setCamera("agentview")}
            >
              Scene camera
            </button>
            <button
              aria-pressed={camera === "robot0_eye_in_hand"}
              onClick={() => setCamera("robot0_eye_in_hand")}
            >
              Wrist camera
            </button>
            <button
              onClick={() => void pause()}
              disabled={!session || !!terminal}
            >
              Pause
            </button>
            <button onClick={() => void reset()} disabled={busy}>
              Reset scene
            </button>
          </div>
          <p role="status">
            {terminal
              ? `Session ${snapshot.job_status}.`
              : phase.replaceAll("_", " ")}
            {notice && ` · ${notice}`}
          </p>
          <p className={local.note}>
            {snapshot
              ? `${snapshot.policy.recipe === "pi05-libero" ? "π0.5" : "SmolVLA"} · ${snapshot.policy.device.toUpperCase()}`
              : policy}
          </p>
          {!!snapshot?.application.feedback?.held_objects.length && (
            <p>
              Contact and lift detected:{" "}
              {snapshot.application.feedback.held_objects.join(", ")}
            </p>
          )}
          {session && (
            <a href={`/simulate/?job=${session}`}>Open run details</a>
          )}
        </section>
        <section className={local.conversation} aria-label="Robot conversation">
          <h2>Instructions</h2>
          <p className={local.note}>
            Describe the object by color when several are visible, for example
            “grab the white cup.”
          </p>
          <div
            className={local.messages}
            role="log"
            aria-label="Instruction history"
            aria-live="polite"
          >
            {snapshot?.messages.map((message) => (
              <div key={message.id}>
                <p className={local.user}>
                  <strong>You</strong>
                  <br />
                  {message.instruction}
                </p>
                <p className={local.robot}>
                  <strong>Panda</strong>
                  <br />
                  {reply(message)}
                </p>
              </div>
            ))}
            <div ref={end} />
          </div>
          {(error || snapshot?.error) && (
            <p role="alert">{error || snapshot?.error}</p>
          )}
          <form
            onSubmit={(event) => void send(event)}
            className={local.composer}
          >
            <label htmlFor="robot-instruction">Tell the robot what to do</label>
            <textarea
              id="robot-instruction"
              value={instruction}
              maxLength={1000}
              rows={3}
              placeholder="Grab the white cup"
              onChange={(event) => setInstruction(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void send();
                }
              }}
            />
            <button
              className={styles.primary}
              type="submit"
              disabled={busy || !session || !!terminal || !instruction.trim()}
            >
              {busy ? "Sending…" : "Send instruction"}
            </button>
          </form>
        </section>
      </div>
      <nav className={styles.actions} aria-label="Research tools">
        <a href="/runs/">Saved runs</a>
        <a href="/train/">Train a policy</a>
        <a href="/library/">Library</a>
      </nav>
    </main>
  );
}
