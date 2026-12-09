"use client";

import { useEffect, useRef, useState } from "react";

import { DashboardOverview } from "@/components/dashboard/DashboardOverview";
import styles from "@/components/dashboard/DashboardOverview.module.css";
import { ApiError } from "@/lib/api-client";
import { dashboardService, type DashboardRead } from "@/services/dashboard-service";
import { saveHorizon, type Horizon } from "@/services/profile-horizon-service";

type State =
  | { status: "loading" }
  | { status: "ready"; data: DashboardRead }
  | { status: "error"; message: string };

function errorMessage(error: unknown) {
  if (error instanceof ApiError && (error.status === 401 || error.status === 409)) {
    return error.message;
  }
  return "Impossibile calcolare la proiezione, riprova";
}

export default function DashboardPage() {
  const [state, setState] = useState<State>({ status: "loading" });
  const [revision, setRevision] = useState(0);
  const activeUpdate = useRef<AbortController | null>(null);
  const [updating, setUpdating] = useState(false);
  const [updateError, setUpdateError] = useState("");

  useEffect(() => () => activeUpdate.current?.abort(), []);

  useEffect(() => {
    const controller = new AbortController();
    dashboardService.getDashboard(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ status: "ready", data });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setState({ status: "error", message: errorMessage(error) });
      },
    );
    return () => controller.abort();
  }, [revision]);

  function reload() {
    setState({ status: "loading" });
    setRevision((value) => value + 1);
  }

  async function updateProjection(days?: Horizon) {
    if (activeUpdate.current) return;
    const controller = new AbortController();
    activeUpdate.current = controller;
    setUpdating(true);
    setUpdateError("");
    let saved = false;
    try {
      if (days !== undefined) {
        await saveHorizon(days);
        saved = true;
      }
      if (controller.signal.aborted) return;
      const data = await dashboardService.getDashboard(controller.signal);
      if (!controller.signal.aborted) setState({ status: "ready", data });
    } catch (error) {
      if (!controller.signal.aborted) {
        const message = saved
          ? "Orizzonte salvato. Impossibile leggere la nuova proiezione."
          : error instanceof ApiError ? error.message : "Impossibile aggiornare la proiezione.";
        setUpdateError(message);
      }
    } finally {
      if (!controller.signal.aborted) setUpdating(false);
      activeUpdate.current = null;
    }
  }

  return (
    <div className={styles.dashboard}>
      <div className={styles.content}>
        {state.status === "ready" ? (
          <>
            <DashboardOverview dashboard={state.data} onHorizonChange={updateProjection}
              updating={updating} />
            {updateError && (
              <div role="alert">
                {updateError} È visualizzata l’ultima proiezione caricata.{" "}
                <button className={styles.retry} onClick={() => void updateProjection()}>
                  Rileggi la proiezione
                </button>
              </div>
            )}
          </>
        ) : (
          <>
            <h1>Dashboard personale</h1>
            {state.status === "loading" ? <p role="status">Caricamento della proiezione…</p> : (
              <div role="alert">
                <p>{state.message}</p>
                <button className={styles.retry} onClick={reload}>Riprova</button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
