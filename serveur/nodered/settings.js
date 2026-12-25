// Réglages du Node-RED de démonstration : éditeur et API seulement sur la machine locale.
module.exports = {
  uiHost: "127.0.0.1",
  uiPort: 1880,
  flowFile: "flows.json",
  flowFilePretty: true,
  // Pas de credentialSecret ici : Node-RED en génère un et chiffre les identifiants (clé TTN) avec.
  logging: { console: { level: "info", metrics: false, audit: false } },
  editorTheme: { projects: { enabled: false } },
};
