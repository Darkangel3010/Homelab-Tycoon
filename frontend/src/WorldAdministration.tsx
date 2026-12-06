import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { platform, PlatformError, type Policy, type World } from "./platformApi";

type Invitation = {
  id: string;
  username: string;
  expires_at: string;
  status: "pending" | "redeemed" | "revoked" | "expired";
};
type Application = { id: string; username: string; status: "pending" | "approved" | "rejected" };
const policies: Policy[] = ["public", "invitation", "approval", "closed"];

type Queue = { invitations: Invitation[]; applications: Application[] };

export function WorldAdministration({
  global,
  reloadWorlds,
}: {
  global: boolean;
  reloadWorlds: () => Promise<void>;
}): JSX.Element | null {
  const { t, i18n } = useTranslation();
  const [worlds, setWorlds] = useState<World[]>([]);
  const [world, setWorld] = useState<World>();
  const [initialPolicy, setInitialPolicy] = useState<Policy>("invitation");
  const [visibility, setVisibility] = useState<World["access"]>("restricted");
  const [kind, setKind] = useState("main");
  const [policy, setPolicy] = useState<Policy>("invitation");
  const [queue, setQueue] = useState<Queue>();
  const [error, setError] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [opened, setOpened] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void platform<World[]>("/worlds/manage").then(
      (items) => {
        if (!cancelled) setWorlds(items);
      },
      () => {
        if (!cancelled) setError(503);
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const labels = {
    public: t("enrollment.public"),
    invitation: t("enrollment.invitation"),
    approval: t("enrollment.approval"),
    closed: t("enrollment.closed"),
    pending: t("enrollment.pending"),
    approved: t("enrollment.approved"),
    rejected: t("enrollment.rejected"),
    redeemed: t("enrollment.redeemed"),
    revoked: t("enrollment.revoked"),
    expired: t("enrollment.expired"),
  };

  function run(action: () => Promise<void>, announce = true): void {
    setBusy(true);
    setError(undefined);
    setSaved(false);
    void action()
      .then(() => setSaved(announce))
      .catch((cause: unknown) => setError(cause instanceof PlatformError ? cause.status : 503))
      .finally(() => setBusy(false));
  }

  async function load(current: World): Promise<void> {
    setWorld(current);
    setPolicy(current.enrollment);
    setQueue(undefined);
    setQueue(await platform<Queue>(`/worlds/${current.id}/enrollment/queue`));
  }

  function submit(
    event: FormEvent<HTMLFormElement>,
    action: (values: FormData) => Promise<void>,
  ): void {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    run(() => action(values));
  }

  if (!global && worlds.length === 0) return null;
  const path = world ? `/worlds/${world.id}/enrollment` : "";
  const formatExpiry = new Intl.DateTimeFormat(i18n.resolvedLanguage, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  return (
    <section aria-labelledby="world-administration">
      <h3 id="world-administration">{t("enrollment.administration")}</h3>
      <button type="button" aria-expanded={opened} onClick={() => setOpened(!opened)}>
        {t("enrollment.manage")}
      </button>
      {opened && (
        <>
          {error !== undefined && (
            <p role="alert">
              {error === 409
                ? t("enrollment.operation_conflict")
                : error === 403 || error === 404
                  ? t("platform.access")
                  : error === 422
                    ? t("errors.invalid_input")
                    : t("errors.api_unavailable")}
            </p>
          )}
          {saved && <p role="status">{t("enrollment.saved")}</p>}
          <fieldset disabled={busy}>
            {global && (
              <form
                onSubmit={(event) =>
                  submit(event, async (values) => {
                    const created = await platform<World>("/admin/worlds", "POST", {
                      name: String(values.get("name")),
                      access: String(values.get("access")),
                      kind: String(values.get("kind")),
                      enrollment: initialPolicy,
                      start_year: Number(values.get("start_year")),
                    });
                    setWorlds((items) => [...items, created]);
                    await load(created);
                    await reloadWorlds();
                  })
                }
              >
                <label>
                  {t("enrollment.world_name")} <input name="name" required maxLength={80} />
                </label>
                <label>
                  {t("enrollment.start_year")}{" "}
                  <input
                    name="start_year"
                    type="number"
                    defaultValue={2000}
                    min={1900}
                    max={2200}
                    required
                  />
                </label>
                <label>
                  {t("enrollment.visibility")}{" "}
                  <select
                    name="access"
                    value={visibility}
                    onChange={(event) => {
                      const next = event.target.value as World["access"];
                      setVisibility(next);
                      if (next === "restricted" && initialPolicy === "public")
                        setInitialPolicy("invitation");
                    }}
                  >
                    <option value="restricted">{t("enrollment.restricted")}</option>
                    <option value="open" disabled={kind !== "main"}>
                      {t("enrollment.listed")}
                    </option>
                  </select>
                </label>
                <label>
                  {t("enrollment.world_kind")}{" "}
                  <select
                    name="kind"
                    value={kind}
                    onChange={(event) => {
                      const next = event.target.value;
                      setKind(next);
                      if (next !== "main") {
                        setVisibility("restricted");
                        if (initialPolicy === "public") setInitialPolicy("invitation");
                      }
                    }}
                  >
                    <option value="main">{t("enrollment.main_world")}</option>
                    <option value="private">{t("enrollment.private_world")}</option>
                    <option value="development">{t("enrollment.development_world")}</option>
                  </select>
                </label>
                <label>
                  {t("enrollment.initial_policy")}{" "}
                  <select
                    value={initialPolicy}
                    onChange={(event) => setInitialPolicy(event.target.value as Policy)}
                  >
                    {policies.map((value) => (
                      <option
                        key={value}
                        value={value}
                        disabled={value === "public" && visibility !== "open"}
                      >
                        {labels[value]}
                      </option>
                    ))}
                  </select>
                </label>
                <button type="submit">{t("enrollment.create_world")}</button>
              </form>
            )}
            <label>
              {t("enrollment.select_world")}{" "}
              <select
                value={world?.id ?? ""}
                onChange={(event) => {
                  const selected = worlds.find((item) => item.id === event.target.value);
                  if (selected) run(() => load(selected), false);
                }}
              >
                <option value="" disabled>
                  {t("enrollment.select_world")}
                </option>
                {worlds.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            {world && (
              <>
                <button
                  type="button"
                  onClick={() =>
                    run(async () => {
                      const current = await platform<World[]>("/worlds/manage");
                      setWorlds(current);
                      const selected = current.find((item) => item.id === world.id);
                      if (selected) await load(selected);
                      else {
                        setWorld(undefined);
                        setQueue(undefined);
                      }
                    }, false)
                  }
                >
                  {t("enrollment.refresh")}
                </button>
                <p>
                  {t("enrollment.world_id")}: <code>{world.id}</code>
                </p>
                <form
                  onSubmit={(event) =>
                    submit(event, async () => {
                      const changed = await platform<World>(`${path}/policy`, "PUT", {
                        enrollment: policy,
                        version: world.version,
                      });
                      setWorlds((items) =>
                        items.map((item) => (item.id === changed.id ? changed : item)),
                      );
                      await load(changed);
                      await reloadWorlds();
                    })
                  }
                >
                  <label>
                    {t("enrollment.policy")}{" "}
                    <select
                      value={policy}
                      onChange={(event) => setPolicy(event.target.value as Policy)}
                    >
                      {policies.map((value) => (
                        <option
                          key={value}
                          value={value}
                          disabled={value === "public" && world.access !== "open"}
                        >
                          {labels[value]}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="submit">{t("enrollment.save_policy")}</button>
                </form>
                {global && (
                  <form
                    onSubmit={(event) =>
                      submit(event, async (values) => {
                        const username = encodeURIComponent(String(values.get("username")));
                        const account = await platform<{ id: string }>(
                          `/admin/accounts/${username}`,
                        );
                        await platform(`/admin/worlds/${world.id}/access/${account.id}`, "PUT", {
                          role: String(values.get("role")),
                        });
                      })
                    }
                  >
                    <label>
                      {t("platform.username")} <input name="username" required maxLength={32} />
                    </label>
                    <label>
                      {t("enrollment.world_role")}{" "}
                      <select name="role">
                        <option value="administrator">{t("enrollment.world_admin")}</option>
                        <option value="operator">{t("enrollment.operator")}</option>
                        <option value="player">{t("enrollment.player")}</option>
                      </select>
                    </label>
                    <button type="submit">{t("enrollment.assign_role")}</button>
                  </form>
                )}
                {world.enrollment === "invitation" && (
                  <form
                    onSubmit={(event) =>
                      submit(event, async (values) => {
                        await platform(`${path}/invitations`, "POST", {
                          username: String(values.get("username")),
                          expires_hours: Number(values.get("hours")),
                        });
                        await load(world);
                      })
                    }
                  >
                    <label>
                      {t("enrollment.invitee")} <input name="username" required maxLength={32} />
                    </label>
                    <label>
                      {t("enrollment.expiry_hours")}{" "}
                      <input
                        name="hours"
                        type="number"
                        min={1}
                        max={720}
                        defaultValue={24}
                        required
                      />
                    </label>
                    <button type="submit">{t("enrollment.create_invitation")}</button>
                  </form>
                )}
                {queue && (
                  <>
                    <h4>{t("enrollment.invitations")}</h4>
                    {queue.invitations.length === 0 && <p>{t("enrollment.no_invitations")}</p>}
                    <ul>
                      {queue.invitations.map((item) => (
                        <li key={item.id}>
                          {item.username} · {labels[item.status]} ·{" "}
                          {formatExpiry.format(new Date(item.expires_at))}
                          {item.status === "pending" && (
                            <button
                              type="button"
                              onClick={() =>
                                run(async () => {
                                  await platform(`${path}/invitations/${item.id}`, "DELETE");
                                  await load(world);
                                })
                              }
                            >
                              {t("enrollment.revoke")}
                            </button>
                          )}
                        </li>
                      ))}
                    </ul>
                    <h4>{t("enrollment.applications")}</h4>
                    {queue.applications.length === 0 && <p>{t("enrollment.no_applications")}</p>}
                    <ul>
                      {queue.applications.map((item) => (
                        <li key={item.id}>
                          {item.username} · {labels[item.status]}
                          {item.status === "pending" && (
                            <>
                              <button
                                type="button"
                                disabled={world.enrollment !== "approval"}
                                onClick={() =>
                                  run(async () => {
                                    await platform(`${path}/applications/${item.id}`, "PUT", {
                                      status: "approved",
                                    });
                                    await load(world);
                                  })
                                }
                              >
                                {t("enrollment.accept")}
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  run(async () => {
                                    await platform(`${path}/applications/${item.id}`, "PUT", {
                                      status: "rejected",
                                    });
                                    await load(world);
                                  })
                                }
                              >
                                {t("enrollment.reject")}
                              </button>
                            </>
                          )}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </>
            )}
          </fieldset>
        </>
      )}
    </section>
  );
}
