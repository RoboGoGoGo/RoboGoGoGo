"use client";

import { useEffect, useState } from "react";
import RobotApplication from "./RobotApplication";

export default function StartPage() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const url = new URL(location.href);
    if (
      ["job", "template", "preset", "draft", "policy", "package"].some((key) =>
        url.searchParams.has(key),
      ) ||
      ["#library", "#runs"].includes(url.hash)
    ) {
      location.replace("/workbench/" + url.search + url.hash);
    } else {
      setReady(true);
    }
  }, []);
  return ready ? (
    <RobotApplication />
  ) : (
    <p role="status">Opening robot application…</p>
  );
}
