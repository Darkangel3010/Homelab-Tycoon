import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { platform } from "./platformApi";

type Clock = {
  real_time: string;
  elapsed_ms: number;
  technology_year: number;
  speed: number;
  status: "running" | "paused" | "delayed" | "inactive";
};

export function SimulationClock({ worldId }: { worldId: string }): JSX.Element {
  const { t, i18n } = useTranslation();
  const [clock, setClock] = useState<Clock>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh(): Promise<void> {
      try {
        const snapshot = await platform<Clock>(`/worlds/${worldId}/simulation`);
        if (!cancelled) {
          setClock(snapshot);
          setFailed(false);
        }
      } catch {
        if (!cancelled) {
          setClock(undefined);
          setFailed(true);
        }
      } finally {
        if (!cancelled) timer = setTimeout(() => void refresh(), 5000);
      }
    }
    void refresh();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [worldId]);

  const status = {
    running: t("simulation.running"),
    paused: t("simulation.paused"),
    delayed: t("simulation.delayed"),
    inactive: t("simulation.inactive"),
  };
  const number = new Intl.NumberFormat(i18n.resolvedLanguage, { maximumFractionDigits: 0 });
  const duration = new Intl.NumberFormat(i18n.resolvedLanguage, {
    style: "unit",
    unit: "second",
    maximumFractionDigits: 1,
  });
  const date = new Intl.DateTimeFormat(i18n.resolvedLanguage, {
    dateStyle: "medium",
    timeStyle: "medium",
  });

  return (
    <section aria-labelledby="simulation-heading">
      <h3 id="simulation-heading">{t("simulation.heading")}</h3>
      {clock ? (
        <dl>
          <dt>{t("simulation.status")}</dt>
          <dd>{status[clock.status]}</dd>
          <dt>{t("simulation.real_time")}</dt>
          <dd>
            <time dateTime={clock.real_time}>{date.format(new Date(clock.real_time))}</time>
          </dd>
          <dt>{t("simulation.elapsed")}</dt>
          <dd>{duration.format(clock.elapsed_ms / 1000)}</dd>
          <dt>{t("simulation.technology_year")}</dt>
          <dd>{number.format(clock.technology_year)}</dd>
          <dt>{t("simulation.speed")}</dt>
          <dd>{t("simulation.multiplier", { value: number.format(clock.speed) })}</dd>
        </dl>
      ) : (
        <p>{failed ? t("simulation.unavailable") : t("simulation.loading")}</p>
      )}
    </section>
  );
}
