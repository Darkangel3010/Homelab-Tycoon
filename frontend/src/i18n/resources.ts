import type { Resource, ResourceLanguage } from "i18next";

type Manifest = { locale: string; name: string };

const manifests = import.meta.glob<Manifest>("../../../content-packs/locales/*/manifest.json", {
  eager: true,
  import: "default",
});
const bundles = import.meta.glob<ResourceLanguage["common"]>(
  "../../../content-packs/locales/*/common.json",
  { eager: true, import: "default" },
);

export const locales = Object.values(manifests);
export const resources: Resource = Object.fromEntries(
  Object.entries(manifests).map(([path, { locale }]) => [
    locale,
    { common: bundles[path.replace("manifest.json", "common.json")] },
  ]),
);
