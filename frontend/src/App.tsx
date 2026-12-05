import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { fetchSystemStatus, type ServiceStatus } from "./api/client";

export function App(): JSX.Element {
  const { i18n, t } = useTranslation();
  const [status, setStatus] = useState<ServiceStatus>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    void fetchSystemStatus().then(setStatus).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "errors.api_unavailable");
    });
  }, []);

  useEffect(() => {
    document.title = t("app.title");
  }, [t]);

  return (
    <main>
      <h1>{t("app.title")}</h1>
      <label>
        {t("settings.language")}
        <select
          aria-label={t("settings.language")}
          value={i18n.language}
          onChange={(event) => void i18n.changeLanguage(event.target.value)}
        >
          <option value="en">{t("language.en")}</option>
          <option value="de">{t("language.de")}</option>
        </select>
      </label>
      {status ? <p>{t("api.status_healthy", { version: status.api_version })}</p> : null}
      {error ? <p role="alert">{t(error)}</p> : null}
      {!status && !error ? <p>{t("api.status_loading")}</p> : null}
    </main>
  );
}

