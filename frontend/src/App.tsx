import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { fetchSystemStatus, type ServiceStatus } from "./api/client";
import { locales } from "./i18n/resources";
import { Platform } from "./Platform";

export function App(): JSX.Element {
  const { i18n, t } = useTranslation();
  const [status, setStatus] = useState<ServiceStatus>();
  const [error, setError] = useState(false);
  const officialLanguageNames = { en: t("language.en"), de: t("language.de") };

  useEffect(() => {
    void fetchSystemStatus()
      .then(setStatus)
      .catch(() => {
        setError(true);
      });
  }, []);

  useEffect(() => {
    document.title = t("app.title");
    document.documentElement.lang = i18n.resolvedLanguage ?? "en";
  }, [i18n.resolvedLanguage, t]);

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
          {locales.map(({ locale, name }) => (
            <option key={locale} value={locale}>
              {locale === "en" || locale === "de" ? officialLanguageNames[locale] : name}
            </option>
          ))}
        </select>
      </label>
      {status ? <p>{t("api.status_healthy", { version: status.api_version })}</p> : null}
      {error ? <p role="alert">{t("errors.api_unavailable")}</p> : null}
      {!status && !error ? <p>{t("api.status_loading")}</p> : null}
      <Platform />
    </main>
  );
}
