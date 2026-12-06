import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import {
  platform,
  PlatformError,
  type Account,
  type Player,
  type World,
  type WorldChoice,
} from "./platformApi";

import { SimulationClock } from "./SimulationClock";
import { WorldAdministration } from "./WorldAdministration";

type Mode = "login" | "register" | "verify" | "reset" | "complete";

export function Platform(): JSX.Element {
  const { t } = useTranslation();
  const [account, setAccount] = useState<Account>();
  const [mode, setMode] = useState<Mode>("login");
  const [worlds, setWorlds] = useState<WorldChoice[]>([]);
  const [selected, setSelected] = useState<World>();
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<number>();
  const [retryUsername, setRetryUsername] = useState(false);
  const [applicationSent, setApplicationSent] = useState(false);
  const [notice, setNotice] = useState<"mail" | "done">();

  useEffect(() => {
    let cancelled = false;
    void platform<Account>("/auth/me")
      .then((result) => {
        if (!cancelled) setAccount(result);
      })
      .catch((cause: unknown) => {
        if (!cancelled && !(cause instanceof PlatformError && cause.status === 401)) setError(503);
      })
      .finally(() => {
        if (!cancelled) setReady(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!account) return;
    let cancelled = false;
    void platform<WorldChoice[]>("/worlds")
      .then((result) => {
        if (!cancelled) setWorlds(result);
      })
      .catch(() => {
        if (!cancelled) setError(503);
      });
    return () => {
      cancelled = true;
    };
  }, [account]);

  async function refreshWorlds(): Promise<void> {
    setWorlds(await platform<WorldChoice[]>("/worlds"));
  }

  function requestMembership(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const id = encodeURIComponent(String(new FormData(event.currentTarget).get("world_id")).trim());
    void perform(async () => {
      setApplicationSent(false);
      await platform(`/worlds/${id}/enrollment/applications`, "POST");
      await refreshWorlds();
      setApplicationSent(true);
    });
  }

  function changeMode(next: Mode): void {
    setMode(next);
    setRetryUsername(false);
    setError(undefined);
    setNotice(undefined);
  }

  async function perform(action: () => Promise<void>): Promise<void> {
    setBusy(true);
    setError(undefined);
    try {
      await action();
    } catch (cause) {
      if (mode === "verify" && cause instanceof PlatformError && cause.status === 409) {
        setRetryUsername(true);
      }
      setError(cause instanceof PlatformError ? cause.status : 503);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<
      string,
      string
    >;
    if (mode === "verify" && !body.username) delete body.username;
    void perform(async () => {
      switch (mode) {
        case "login":
          setAccount(await platform<Account>("/auth/login", "POST", body));
          setNotice(undefined);
          break;
        case "register":
        case "reset":
          await platform(mode === "register" ? "/auth/register" : "/auth/reset", "POST", body);
          setMode(mode === "register" ? "verify" : "complete");
          setNotice("mail");
          break;
        case "verify":
        case "complete":
          await platform(mode === "verify" ? "/auth/verify" : "/auth/reset/complete", "POST", body);
          setMode("login");
          setNotice("done");
          break;
      }
    });
  }

  const titles = {
    login: t("platform.login"),
    register: t("platform.register"),
    verify: t("platform.verify"),
    reset: t("platform.reset"),
    complete: t("platform.complete"),
  };
  const errorText =
    error === 401
      ? t("platform.credentials")
      : error === 429
        ? t("errors.rate_limited")
        : error === 400
          ? t("errors.invalid_code")
          : error === 404 || error === 403
            ? t("platform.access")
            : error === 409 && mode === "verify"
              ? t("errors.username_unavailable")
              : error === 409 && account
                ? t("errors.enrollment_unavailable")
                : error === 422
                  ? t("errors.invalid_input")
                  : t("errors.api_unavailable");

  return (
    <section aria-labelledby="platform-heading">
      <h2 id="platform-heading">{account ? t("platform.worlds") : titles[mode]}</h2>
      {error !== undefined && <p role="alert">{errorText}</p>}
      {notice && <p role="status">{notice === "mail" ? t("platform.mail") : t("platform.done")}</p>}
      {account ? (
        <>
          <p>{account.username}</p>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void perform(async () => {
                try {
                  await platform("/auth/logout", "POST");
                } catch (cause) {
                  if (!(cause instanceof PlatformError && cause.status === 401)) throw cause;
                }
                setAccount(undefined);
                setWorlds([]);
                setApplicationSent(false);
                setSelected(undefined);
              })
            }
          >
            {t("platform.logout")}
          </button>
          {selected && (
            <p role="status">
              {t("platform.entered", {
                world: selected.name,
                interpolation: { escapeValue: false },
              })}
            </p>
          )}
          {selected && <SimulationClock key={selected.id} worldId={selected.id} />}
          {worlds.length === 0 ? (
            <p>{t("platform.no_worlds")}</p>
          ) : (
            <ul>
              {worlds.map((world) => (
                <li key={world.id}>
                  {world.can_enter ? (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void perform(async () => {
                          setSelected(undefined);
                          await platform<Player>(`/worlds/${world.id}/entry`, "POST");
                          setSelected(world);
                          await refreshWorlds();
                        })
                      }
                    >
                      {world.name}
                    </button>
                  ) : (
                    <span>{world.name}</span>
                  )}
                  {!world.can_enter && world.enrollment === "closed" && (
                    <span> · {t("enrollment.closed")}</span>
                  )}
                  {!world.can_enter && world.enrollment === "invitation" && world.invitation_id && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void perform(async () => {
                          await platform<Player>(
                            `/worlds/${world.id}/enrollment/invitations/${world.invitation_id}/redeem`,
                            "POST",
                          );
                          await refreshWorlds();
                        })
                      }
                    >
                      {t("enrollment.redeem")}
                    </button>
                  )}
                  {!world.can_enter &&
                    world.enrollment === "invitation" &&
                    !world.invitation_id && <span> · {t("enrollment.invitation")}</span>}
                  {!world.can_enter &&
                    world.enrollment === "approval" &&
                    (world.application_status === "pending" ? (
                      <span> · {t("enrollment.pending")}</span>
                    ) : (
                      <>
                        {world.application_status === "rejected" && (
                          <span> · {t("enrollment.rejected")}</span>
                        )}
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void perform(async () => {
                              await platform(`/worlds/${world.id}/enrollment/applications`, "POST");
                              await refreshWorlds();
                            })
                          }
                        >
                          {t("enrollment.apply")}
                        </button>
                      </>
                    ))}
                </li>
              ))}
            </ul>
          )}
          <form onSubmit={requestMembership}>
            <label>
              {t("enrollment.unlisted_world")} <input name="world_id" required maxLength={36} />
            </label>
            <button type="submit" disabled={busy}>
              {t("enrollment.apply")}
            </button>
          </form>
          {applicationSent && <p role="status">{t("enrollment.pending")}</p>}
          <WorldAdministration
            global={account.role === "administrator"}
            reloadWorlds={refreshWorlds}
          />
        </>
      ) : (
        ready && (
          <>
            <form key={mode} onSubmit={submit}>
              <fieldset disabled={busy}>
                {(mode === "login" || mode === "register") && (
                  <label>
                    {t("platform.username")}{" "}
                    <input
                      name="username"
                      required
                      minLength={3}
                      maxLength={32}
                      autoComplete="username"
                    />
                  </label>
                )}
                {(mode === "register" || mode === "reset") && (
                  <label>
                    {t("platform.email")}{" "}
                    <input
                      name="email"
                      required
                      type="email"
                      maxLength={254}
                      autoComplete="email"
                    />
                  </label>
                )}
                {mode === "verify" && retryUsername && (
                  <label>
                    {t("platform.alternate_username")}{" "}
                    <input name="username" minLength={3} maxLength={32} autoComplete="username" />
                  </label>
                )}
                {(mode === "verify" || mode === "complete") && (
                  <label>
                    {t("platform.code")}{" "}
                    <input
                      name="code"
                      required
                      minLength={43}
                      maxLength={43}
                      autoComplete="one-time-code"
                    />
                  </label>
                )}
                {(mode === "login" || mode === "verify" || mode === "complete") && (
                  <label>
                    {t("platform.password")}{" "}
                    <input
                      name="password"
                      required
                      type="password"
                      minLength={mode === "login" ? 1 : 12}
                      maxLength={128}
                      autoComplete={mode === "login" ? "current-password" : "new-password"}
                    />
                  </label>
                )}
                <button type="submit">{titles[mode]}</button>
              </fieldset>
            </form>
            <div>
              {mode !== "login" && (
                <button type="button" disabled={busy} onClick={() => changeMode("login")}>
                  {titles.login}
                </button>
              )}
              {mode !== "register" && (
                <button type="button" disabled={busy} onClick={() => changeMode("register")}>
                  {titles.register}
                </button>
              )}
              {mode !== "verify" && (
                <button type="button" disabled={busy} onClick={() => changeMode("verify")}>
                  {titles.verify}
                </button>
              )}
              {mode !== "reset" && (
                <button type="button" disabled={busy} onClick={() => changeMode("reset")}>
                  {titles.reset}
                </button>
              )}
              {mode !== "complete" && (
                <button type="button" disabled={busy} onClick={() => changeMode("complete")}>
                  {titles.complete}
                </button>
              )}
            </div>
          </>
        )
      )}
    </section>
  );
}
