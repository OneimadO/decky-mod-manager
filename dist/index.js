const manifest = {"name":"Decky Mod Manager"};
const API_VERSION = 2;
const internalAPIConnection = window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;
if (!internalAPIConnection) {
    throw new Error('[@decky/api]: Failed to connect to the loader as as the loader API was not initialized. This is likely a bug in Decky Loader.');
}
let api;
try {
    api = internalAPIConnection.connect(API_VERSION, manifest.name);
}
catch {
    api = internalAPIConnection.connect(1, manifest.name);
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version 1. Some features may not work.`);
}
if (api._version != API_VERSION) {
    console.warn(`[@decky/api] Requested API version ${API_VERSION} but the running loader only supports version ${api._version}. Some features may not work.`);
}
const callable = api.callable;
const toaster = api.toaster;
const definePlugin = (fn) => {
    return (...args) => {
        return fn(...args);
    };
};

var version = "0.4.0";
var pkg = {
	version: version};

const VERSION = pkg.version;
const getStatus = callable("get_status");
const startAction = callable("start_action");
const title = "Decky Mod Manager";
const colors = { green: "#88d4b2", yellow: "#edc777", red: "#f39492", muted: "#9da9b8", surface: "#1e2938" };
function formatBytes(n) { return n >= 1024 ** 3 ? (n / 1024 ** 3).toFixed(2) + " Gio" : n >= 1024 ** 2 ? (n / 1024 ** 2).toFixed(1) + " Mio" : n >= 1024 ? (n / 1024).toFixed(0) + " Kio" : n + " o"; }

const check = callable("check_update");
const stage = callable("stage_update");
let info = { installed: VERSION };
let checking = false;
let timer;
let notified = "";
let generation = 0;
const listeners = new Set();
function refreshUI() { listeners.forEach(x => x()); }
async function refresh(manual = false) {
    if (checking)
        return;
    const gen = generation;
    checking = true;
    refreshUI();
    try {
        const value = await check();
        if (gen !== generation)
            return;
        info = value;
        if (info.available && info.latest && info.latest !== notified) {
            notified = info.latest;
            toaster.toast({ title, body: "Mise à jour " + info.latest + " disponible dans Decky Mod Manager." });
        }
    }
    catch (e) {
        if (gen === generation)
            info = { installed: VERSION, error: String(e) };
    }
    finally {
        if (gen === generation) {
            checking = false;
            refreshUI();
        }
    }
}
function startUpdates() {
    generation++;
    checking = false;
    if (timer !== undefined)
        clearInterval(timer);
    void refresh();
    timer = setInterval(() => void refresh(), 4 * 60 * 60 * 1000);
    return () => { generation++; checking = false; if (timer !== undefined)
        clearInterval(timer); timer = undefined; listeners.clear(); };
}
function useUpdates() {
    const [, render] = SP_REACT.useState(0);
    SP_REACT.useEffect(() => { const cb = () => render(x => x + 1); listeners.add(cb); cb(); return () => { listeners.delete(cb); }; }, []);
    return { info, checking };
}
function nativeRouter() { return window.DeckyBackend; }
async function nativeInstall(p, expected, rollback) {
    if (p.error)
        throw new Error(p.error);
    if (p.name !== title || p.version !== expected || p.rollback !== rollback || !p.hash || !p.artifact ||
        !/^[a-f0-9]{64}$/.test(p.hash) ||
        !/^file:\/\/\/[^\0\r\n]+\/\.local\/share\/decky-mod-manager\/updates\/(update|backup)-\d+\.\d+\.\d+-[a-f0-9]{64}\.zip$/.test(p.artifact) ||
        !p.artifact.endsWith("-" + p.hash + ".zip"))
        throw new Error("Paquet local non valide.");
    const router = nativeRouter();
    if (typeof router?.call !== "function")
        throw new Error("Installateur Decky indisponible. Mets Decky Loader à jour; le paquet vérifié est conservé.");
    const r = await router.call("utilities/install_plugin", p.artifact, p.name, p.version, p.hash, rollback ? 3 : 2);
    if (r === false || (r && typeof r === "object" && "success" in r && r.success === false))
        throw new Error("Decky n'a pas accepté la demande.");
}
function UpdateIcon() {
    const { info } = useUpdates();
    return SP_REACT.createElement("span", { style: { fontWeight: 900, fontSize: 14, position: "relative" } },
        "MOD",
        info.available && SP_REACT.createElement("span", { style: { position: "absolute", right: -4, top: -4, width: 7, height: 7, borderRadius: "50%", background: colors.green } }));
}
function Updates() {
    const { info, checking } = useUpdates();
    const [busy, setBusy] = SP_REACT.useState(false);
    const [message, setMessage] = SP_REACT.useState("");
    const note = (v, c = colors.muted) => SP_REACT.createElement("div", { style: { fontSize: 12, color: c, whiteSpace: "pre-wrap", overflowWrap: "anywhere" } }, v);
    const install = async (v, rollback) => {
        setBusy(true);
        setMessage("");
        try {
            if (typeof nativeRouter()?.call !== "function")
                throw new Error("Mets Decky Loader à jour pour utiliser l'installation native.");
            const p = await stage(v, rollback);
            await nativeInstall(p, v, rollback);
            setMessage("Confirme dans Decky. Après installation, ferme puis rouvre ce menu pour afficher la nouvelle version.");
        }
        catch (e) {
            setMessage(String(e));
        }
        finally {
            setBusy(false);
        }
    };
    const ask = (v, rollback) => DFL.showModal(SP_REACT.createElement(DFL.ConfirmModal, { strTitle: rollback ? "Revenir à " + v : "Mettre à jour vers " + v, strDescription: "Ferme les jeux et termine toute op\u00E9ration de mods. Le paquet sera contr\u00F4l\u00E9, la version locale sauvegard\u00E9e, puis Decky te demandera de confirmer. Aucun fichier de jeu ni sauvegarde n'est modifi\u00E9 par cette mise \u00E0 jour.", onOK: () => void install(v, rollback) }));
    return SP_REACT.createElement(DFL.PanelSection, { title: "MISES \u00C0 JOUR" },
        SP_REACT.createElement(DFL.PanelSectionRow, null, note("Version installée : " + (info.installed || VERSION))),
        checking && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Vérification sur GitHub…")),
        info.error && SP_REACT.createElement(DFL.PanelSectionRow, null, note(info.error, colors.yellow)),
        !checking && !info.error && !info.available && SP_REACT.createElement(DFL.PanelSectionRow, null, note(info.unpublished ? "Première release GitHub en attente." : info.latest ? "✓ À jour (GitHub : " + info.latest + ")" : "Recherche en attente.", colors.green)),
        info.available && SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 10 } },
                SP_REACT.createElement("strong", { style: { color: colors.green } },
                    "Nouvelle version ",
                    info.latest),
                note(info.size !== undefined ? formatBytes(info.size) + " à télécharger" : ""),
                info.notes && note(info.notes))),
        info.available && info.latest && SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.ButtonItem, { layout: "below", description: "T\u00E9l\u00E9chargement v\u00E9rifi\u00E9 et installation via Decky.", disabled: busy || checking, onClick: () => ask(info.latest, false) }, busy ? "Préparation…" : "Installer la mise à jour")),
        SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.ButtonItem, { disabled: checking || busy, onClick: () => void refresh(true) }, "Rechercher une mise \u00E0 jour")),
        info.rollback && SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.ButtonItem, { disabled: busy || checking, layout: "below", description: "Copie locale de secours. Les fichiers des jeux sont conserv\u00E9s.", onClick: () => ask(info.rollback, true) },
                "Revenir \u00E0 ",
                info.rollback)),
        message && SP_REACT.createElement(DFL.PanelSectionRow, null, note(message, colors.yellow)),
        SP_REACT.createElement(DFL.PanelSectionRow, null, note("Source : OneimadO/decky-mod-manager · vérification au chargement et toutes les 4 h. Aucun téléchargement de mise à jour sans ton accord.")));
}

function GTAIV({ gameId, onBack }) {
    const [s, setS] = SP_REACT.useState(null);
    const [starting, setStarting] = SP_REACT.useState(false);
    const [error, setError] = SP_REACT.useState("");
    const [log, setLog] = SP_REACT.useState(false);
    const [advanced, setAdvanced] = SP_REACT.useState(false);
    const alive = SP_REACT.useRef(true);
    const reading = SP_REACT.useRef(false);
    const refresh = async () => {
        if (reading.current)
            return;
        reading.current = true;
        try {
            const next = await getStatus(gameId);
            if (alive.current) {
                setS(next);
                setError("");
            }
        }
        catch (ex) {
            if (alive.current)
                setError(String(ex));
        }
        finally {
            reading.current = false;
        }
    };
    SP_REACT.useEffect(() => {
        alive.current = true;
        void refresh();
        const t = setInterval(() => void refresh(), 3500);
        return () => { alive.current = false; clearInterval(t); };
    }, []);
    const busy = starting || !s || s.busy;
    const ready = !!s?.ready;
    const permitted = ready && s?.version === "1.2.0.59";
    const stage = (key) => s?.stages[key];
    const run = async (a) => {
        setStarting(true);
        try {
            const res = await startAction(gameId, a);
            toaster.toast({ title, body: res.message });
            if (!res.ok)
                setError(res.message);
            else
                setS(old => old ? { ...old, busy: true, job: { running: true, action: a } } : old);
        }
        catch (ex) {
            setError(String(ex));
        }
        finally {
            setStarting(false);
            void refresh();
        }
    };
    const ask = (action, label, message, destructive = false) => {
        DFL.showModal(SP_REACT.createElement(DFL.ConfirmModal, { strTitle: label, strDescription: message, strOKButtonText: destructive ? "Confirmer" : "Continuer", strCancelButtonText: "Annuler", bDestructiveWarning: destructive, onOK: () => void run(action) }));
    };
    const note = (v, color = colors.muted) => SP_REACT.createElement("div", { style: { fontSize: 12, color, lineHeight: "1.45", padding: "4px 0", whiteSpace: "pre-wrap" } }, v);
    const button = (label, act, desc, disable = false, destructive = false, confirm) => SP_REACT.createElement(DFL.PanelSectionRow, null,
        SP_REACT.createElement(DFL.ButtonItem, { layout: "below", description: desc, disabled: busy || disable, onClick: () => ask(act, label, confirm || "GTA IV et Rockstar Launcher doivent être fermés. L'opération va modifier uniquement les fichiers suivis de ce jeu.", destructive) }, label));
    const labels = { verified: "✓ Fichiers vérifiés", anomaly: "⚠ Anomalie de fichiers", legacy: "? Ancien installateur · empreintes absentes", stale: "↻ Vérification requise", config: "⚠ Configuration modifiée" };
    const mod = (key, label, desc, retired = false) => {
        const rec = stage(key);
        const stored = s?.storage?.mods[key];
        if (retired && !rec && !stored?.download_bytes && !stored?.archive_bytes)
            return null;
        const color = rec?.integrity === "verified" ? colors.green : rec?.integrity === "anomaly" ? colors.red : colors.yellow;
        return SP_REACT.createElement(SP_REACT.Fragment, null,
            rec && SP_REACT.createElement(DFL.PanelSectionRow, null, note(label + " · " + (labels[rec.integrity] || "À vérifier") + (rec.tested ? " · Test en jeu confirmé" : "") + "\n" + rec.verified + "/" + rec.files + " empreintes conformes" + (rec.missing ? " · " + rec.missing + " absents" : "") + (rec.changed ? " · " + rec.changed + " modifiés" : "") + (rec.config ? " · " + rec.config + " réglages modifiés" : "") + (rec.unknown ? " · " + rec.unknown + " sans empreinte" : ""), color)),
            rec && rec.disk_bytes !== undefined && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Sur disque : " + formatBytes(rec.disk_bytes) + (rec.owned_bytes !== undefined && rec.owned_bytes < rec.disk_bytes ? " · dont " + formatBytes(rec.owned_bytes) + " propres à ce mod" : ""), colors.green)),
            !!stored && (stored.download_bytes > 0 || stored.archive_bytes > 0 || !stored.archives_complete) && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Cache : " + formatBytes(stored.download_bytes) + " · archives : " + (stored.archives_complete ? "" : "≥ ") + formatBytes(stored.archive_bytes), colors.yellow)),
            !rec && !retired && (!stored || !stored.archive_bytes) && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Non installé · taille réelle connue après installation.")),
            (!retired || rec) && button((rec ? "Désactiver · " : "Activer · ") + label, (rec ? "off:" : "on:") + key, rec ? rec.status : desc, rec ? !ready : !permitted, !!rec, rec ? "Les fichiers suivis sont retirés et archivés. Relance le jeu après toute modification." : "Installe depuis la source publique, sans écraser d'autres mods. Ferme GTA IV."),
            rec && button("Désinstaller + libérer · " + label, "remove_mod:" + key, "Retire les fichiers propres au mod, ses archives et son téléchargement.", !ready, true, "Supprimer définitivement ce mod et ses copies de récupération ? Les fichiers partagés et les sauvegardes restent protégés."),
            !rec && !!stored?.archive_bytes && button("Purger les archives · " + label, "purge_mod:" + key, "Supprime uniquement les copies de récupération de ce mod.", !ready, true, "Supprimer définitivement toutes les archives de récupération de ce mod ?"),
            !!stored?.download_bytes && button("Supprimer téléchargement · " + label, "purge_download:" + key, "Conserve le mod installé et les copies de récupération.", !ready, true, "Supprimer le téléchargement géré par le plugin ? Il sera retéléchargé si nécessaire."),
            rec && advanced && button("Vérifier · " + label, "verify:" + key, "Empreintes SHA-256 de tous les fichiers, sans modifier le jeu.", !ready),
            rec && advanced && rec.integrity === "verified" && !rec.tested && button("Confirmer test · " + label, "confirm:" + key, "Seulement après avoir constaté le fonctionnement réel dans le jeu.", !ready, false, "As-tu réellement relancé GTA IV et observé ce mod en fonctionnement ? Quitte le jeu avant de confirmer."),
            rec && advanced && rec.details?.map((x, i) => SP_REACT.createElement(DFL.PanelSectionRow, { key: i }, note(x, colors.yellow))));
    };
    return SP_REACT.createElement("div", null,
        SP_REACT.createElement(DFL.PanelSection, null,
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: onBack }, "\u2190 Biblioth\u00E8que de jeux")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 12 } },
                    SP_REACT.createElement("div", { style: { fontSize: 10, letterSpacing: 1.5, color: colors.green, fontWeight: 700 } },
                        "STEAM DECK LCD \u00B7 SOLO \u00B7 ",
                        VERSION),
                    SP_REACT.createElement("div", { style: { fontSize: 19, fontWeight: 700, margin: "6px 0" } }, "Liberty City RP"),
                    note(ready ? ("GTA IV " + s?.version + " · " + Object.keys(s?.stages || {}).length + " modules suivis") : (s?.error || "Recherche de GTA IV…"), ready ? colors.green : colors.yellow),
                    s?.free !== undefined && note("Disque des téléchargements : " + formatBytes(s.free) + " libres"),
                    s?.game_free !== undefined && note("Disque du jeu : " + formatBytes(s.game_free) + " libres"),
                    note("Sources publiques · aucun Nexus · aucune nouvelle installation .NET"))),
            busy && SP_REACT.createElement(DFL.PanelSectionRow, null, note(s?.job?.action ? "Opération : " + s.job.action + "… Ne lance pas le jeu." : "Vérification…", colors.yellow)),
            s?.job && !s.job.running && s.job.message && SP_REACT.createElement(DFL.PanelSectionRow, null, note(s.job.message, s.job.ok ? colors.green : colors.red)),
            error && SP_REACT.createElement(DFL.PanelSectionRow, null, note(error, colors.red)),
            !ready && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Installe GTA IV Complete Edition (Steam). Lance-le une fois et connecte Rockstar avant de quitter.")),
            ready && !permitted && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Installation bloquée : version ciblée 1.2.0.59.", colors.red)),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: starting, onClick: () => void refresh() }, "Actualiser"))),
        SP_REACT.createElement(DFL.PanelSection, { title: "R\u00C9PARER LE D\u00C9MARRAGE" },
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Erreur Windows XP / Vista, Rockstar ou ancien .NET ? Commence ici. Aucune nouvelle installation .NET.", colors.yellow)),
            !s?.protontricks && button("Installer Protontricks", "install_protontricks", "Flatpak officiel Flathub (sans sudo)", false),
            button("Réparer Windows / Proton", "repair_windows", "Rétablit Windows 10 et contrôle la version Wine annoncée.", !ready || !s?.protontricks, false, "Ferme GTA IV et Rockstar. Le registre du préfixe GTA IV est sauvegardé; le réglage Windows et les exceptions Rockstar anciennes sont corrigés. Tes sauvegardes restent intactes."),
            s?.windows_repair && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Dernier contrôle Wine : " + s.windows_repair.version + " · " + s.windows_repair.overrides + " exceptions corrigées", colors.green)),
            button("Isoler les mods · démarrage test", "safe_launch", "Archive les modules suivis, répare Windows et conserve les sauvegardes.", !ready || !s?.protontricks, false, "Les modules installés par ce gestionnaire sont retirés et archivés sans effacer le cache, les autres mods ou les sauvegardes. Ensuite, lance GTA IV pour tester. Tu pourras réinstaller les modules un à un.")),
        SP_REACT.createElement(DFL.PanelSection, { title: "CONTR\u00D4LE DES MODS" },
            button("Vérifier tous les mods", "verify", "Relit tous les fichiers et contrôle SHA-256. Aucun changement dans le jeu.", !ready, false, "Lancer une vérification complète ? Elle peut prendre quelques minutes sur les packs volumineux."),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Vert = fichiers conformes, pas preuve de chargement en jeu. Les anciens modules sans empreinte restent non certifiés. Relance GTA IV pour appliquer les changements.")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => setAdvanced(!advanced) }, advanced ? "Masquer les détails" : "Détails / confirmer les tests en jeu"))),
        SP_REACT.createElement(DFL.PanelSection, { title: "PACK PRINCIPAL" },
            button("Installer / reprendre le pack", "base", "FusionFix, intérieurs, textures, voitures, PNJ +25 %, partie libre si profil unique.", !permitted, false, "Le pack installe les dépendances Proton nécessaires (une copie de sécurité peut prendre plusieurs Gio), puis les mods et une sauvegarde dans un nouvel emplacement. Ferme GTA IV et Rockstar."),
            button("Préparer Proton", "prepare_proton", "Installe d3dx9_43 puis remet Windows 10 dans le préfixe de GTA IV.", !permitted),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note('FusionFix : choisis Proton Experimental, ou ajoute dans les propriétés Steam du jeu : WINEDLLOVERRIDES="dinput8=n,b" %command%. Une seule fois.')),
            mod("fusionfix", "FusionFix", "Base graphique et ASI loader"),
            mod("unlocked", "Liberty Unlocked", "Intérieurs accessibles"),
            mod("textures", "Textures HD légères", "Pack de textures divers"),
            mod("dayl", "DayL Natural Timecycle", "Lumière naturelle · option expérimentale sans ENB. Arrêt si conflit."),
            mod("cars", "Voitures réelles", "GCU Car Pack")),
        SP_REACT.createElement(DFL.PanelSection, { title: "POPULATION" },
            mod("population", "Densité de piétons", "+25 % conseillé"),
            mod("pedactions", "Various Pedestrian Actions", "Animations PNJ · option expérimentale, variante standard seulement."),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note(stage("population") ? "Plafonds piétons : +" + stage("population")?.percent + " %" : "Population d'origine")),
            [15, 25, 40, 0].map(p => SP_REACT.createElement(SP_REACT.Fragment, { key: p }, button(p === 0 ? "Population d'origine" : "+" + p + " %", "pop:" + p, p === 25 ? "Conseillé sur LCD" : p === 40 ? "Expérimental" : p === 0 ? "Retire le changement" : "Prudent", !permitted || !stage("fusionfix"), p === 0)))),
        SP_REACT.createElement(DFL.PanelSection, { title: "PARTIE LIBRE" },
            SP_REACT.createElement(DFL.PanelSectionRow, null, note(s?.save ? "✓ Une partie importée est présente. Pause → Jeu → Charger une partie." : "Histoire terminée à 100 % : explore Liberty City sans refaire les missions.", s?.save ? colors.green : colors.muted)),
            s?.profiles?.length === 1 ? button("Importer partie libre", "save", "Nouvel emplacement ; tes saves restent intactes.", !permitted || !!s.save) :
                s?.profiles?.map(p => SP_REACT.createElement(SP_REACT.Fragment, { key: p.id }, button("Importer · " + p.label, "save:" + p.id, "Sélectionne le profil Rockstar à utiliser.", !permitted || !!s.save))),
            !s?.profiles?.length && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Aucun profil détecté. Démarre le jeu jusqu'au premier moment jouable, puis quitte.")),
            button("Retirer la partie importée", "save_remove", "Seulement si la save créée ici est restée identique.", !ready || !s?.save, true, "Supprime uniquement la sauvegarde importée par ce plugin si elle n'a jamais été modifiée. Toutes tes parties et ta progression personnelle sont conservées.")),
        SP_REACT.createElement(DFL.PanelSection, { title: "MODE LIBRE SANS .NET" },
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Alternative conseillée si Overhaul échoue. Liberty's Legacy nécessite son archive 2.4.1 de l'auteur (GTAForums), dans Téléchargements. Le hook natif est installé automatiquement si nécessaire.")),
            mod("trainer", "Liberty's Legacy", "Personnages, véhicules et options libres ; sans .NET")),
        SP_REACT.createElement(DFL.PanelSection, { title: "ANCIENS MODULES / AVANC\u00C9" },
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Le RP .NET n’est plus proposé. Les anciens fichiers sont détectés et peuvent être retirés. Le trainer natif ne remplace pas un véritable système RP complet.", colors.yellow)),
            mod("overhaul", "Overhaul historique", "", true),
            mod("activities", "Activities historique", "", true),
            mod("survival", "Survival historique", "", true),
            mod("hook", "ScriptHookDotNet historique", "", true),
            advanced && mod("native", "Hook natif", "Pour trainer sans .NET"),
            advanced && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Réglages LCD : résolution 1280×800, limite 30 FPS, textures élevées, ombres moyennes, distance de vue 25, détail 30, circulation 30. À ajuster après test."))),
        SP_REACT.createElement(DFL.PanelSection, { title: "STOCKAGE / RETOUR D'ORIGINE" },
            s?.storage && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Téléchargements : " + (s.storage.downloads.complete ? "" : "≥ ") + formatBytes(s.storage.downloads.bytes) + " · archives : " + (s.storage.archives.complete ? "" : "≥ ") + formatBytes(s.storage.archives.bytes), colors.green)),
            button("Supprimer les téléchargements", "downloads_clean", "Garde les mods installés, les sauvegardes et les shaders.", !ready, true, "Supprimer les téléchargements et fichiers temporaires du gestionnaire ? Les sources importées manuellement sont conservées."),
            button("Purger les archives des mods", "archives_clean", "Copies de récupération reconnues uniquement. Mods actifs conservés.", !ready, true, "Supprimer définitivement les copies de récupération des mods ? Les fichiers inconnus et les sauvegardes restent conservés."),
            button(s?.storage?.auto_clean_downloads ? "✓ Auto-nettoyage téléchargements : activé" : "Auto-nettoyage téléchargements : désactivé", s?.storage?.auto_clean_downloads ? "auto_downloads_off" : "auto_downloads_on", "Après une installation réussie, efface le cache du mod concerné.", !ready, false, "Modifier le réglage ? Aucun téléchargement actuel ne sera supprimé immédiatement."),
            button("Estimer l'espace récupérable", "measure", "Mods, téléchargements, archives Proton et shaders GTA IV.", !ready),
            typeof s?.job?.estimate === "number" && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Estimation : " + (s.job.estimate / 1073741824).toFixed(2) + " Gio", colors.green)),
            button("Vider le cache", "cache", "Archives téléchargées + shaders GTA IV uniquement.", false, true, "Efface les téléchargements du pack et le cache shader de GTA IV. Les shaders pourront être retéléchargés ou recréés. Garde les mods actifs et les sauvegardes."),
            button("Désinstaller + libérer l'espace", "clean", "Retire tous les modules suivis et leurs archives, restaure Proton si une copie existe.", !ready, true, "Suppression définitive des mods suivis, de leurs archives, caches GTA IV et copies Proton du pack. Les saves sont sauvegardées et le jeu d'origine conservé. Les dossiers vides sont supprimés ; les fichiers non suivis, y compris tes ajouts manuels, restent en place. Quitte GTA IV et Rockstar avant de confirmer."),
            button("Restaurer / nettoyer Proton", "clean_proton", "Seulement après retrait des mods ; copies de sauvegardes préservées.", !ready || Object.keys(s?.stages || {}).length > 0, true, "Restaure le préfixe Proton sauvegardé (si disponible) et efface les anciennes copies du pack. Les données et paramètres hors sauvegardes de l'ancien préfixe ne seront plus récupérables."),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Désinstalle les mods depuis ce menu AVANT de désinstaller le plugin Decky. Ne supprime jamais le compatdata actif manuellement.")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: () => setLog(!log) }, log ? "Masquer journal" : "Afficher journal")),
            log && SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: 11, background: "#111820", padding: 8, color: "#d4dce8" } }, s?.log || "Journal vide."))));
}

const measureGame = callable("measure_game");
const getGames = callable("get_games");
const enable = callable("enable_game");
const addManual = callable("add_manual");
const associate = callable("associate_path");
const forget = callable("forget_manual");
const filters = [{ key: "supported", label: "Compatibles" }, { key: "all", label: "Tous" }, { key: "steam", label: "Steam" }, { key: "nonsteam", label: "Non-Steam" }, { key: "enabled", label: "Activés" }];
function Content() {
    const [games, setGames] = SP_REACT.useState([]);
    const [sizes, setSizes] = SP_REACT.useState({});
    const [measuring, setMeasuring] = SP_REACT.useState(false);
    const [storageEpoch, setStorageEpoch] = SP_REACT.useState(0);
    const [selected, setSelected] = SP_REACT.useState("");
    const [catalog, setCatalog] = SP_REACT.useState("");
    const [err, setErr] = SP_REACT.useState("");
    const [warnings, setWarnings] = SP_REACT.useState([]);
    const [busy, setBusy] = SP_REACT.useState(true);
    const [filter, setFilter] = SP_REACT.useState("all");
    const [query, setQuery] = SP_REACT.useState("");
    const [page, setPage] = SP_REACT.useState(0);
    const [editing, setEditing] = SP_REACT.useState("");
    const [name, setName] = SP_REACT.useState("");
    const [path, setPath] = SP_REACT.useState("");
    const alive = SP_REACT.useRef(true);
    const note = (v, color = colors.muted) => SP_REACT.createElement("div", { style: { fontSize: 12, color, lineHeight: "1.5", overflowWrap: "anywhere", whiteSpace: "pre-wrap", padding: "4px 0" } }, v);
    const load = async () => {
        setBusy(true);
        setErr("");
        try {
            const r = await getGames();
            if (alive.current) {
                setGames(r.games || []);
                setWarnings(r.warnings || []);
                setErr(r.error || "");
                setSizes({});
                setStorageEpoch(n => n + 1);
            }
        }
        catch (e) {
            if (alive.current)
                setErr(String(e));
        }
        finally {
            if (alive.current)
                setBusy(false);
        }
    };
    SP_REACT.useEffect(() => { alive.current = true; void load(); return () => { alive.current = false; }; }, []);
    const mutate = async (fn, after) => {
        setBusy(true);
        setErr("");
        try {
            const r = await fn();
            if (!r.ok) {
                setErr(r.message);
                return;
            }
            toaster.toast({ title, body: r.message });
            after?.();
            await load();
        }
        catch (e) {
            setErr(String(e));
        }
        finally {
            setBusy(false);
        }
    };
    const g = games.find(x => x.id === selected);
    const active = games.find(x => x.id === catalog);
    const allVisible = games.filter(x => (filter === "all" || filter === "steam" && x.steam || filter === "nonsteam" && !x.steam || filter === "supported" && x.supported || filter === "enabled" && x.enabled) && (!query || x.name.toLowerCase().includes(query.toLowerCase())));
    const pageIndex = Math.min(page, Math.max(0, Math.ceil(allVisible.length / 16) - 1));
    const visibleIds = allVisible.slice(pageIndex * 16, (pageIndex + 1) * 16).filter(x => x.path).map(x => x.id).join(",");
    SP_REACT.useEffect(() => {
        let stop = false;
        if (catalog)
            return;
        const ids = selected ? [selected] : visibleIds.split(",").filter(Boolean);
        void (async () => { for (const id of ids) {
            if (stop)
                return;
            try {
                const r = await measureGame(id, false);
                if (!stop && alive.current)
                    setSizes(old => ({ ...old, [id]: r }));
            }
            catch { }
        } })();
        return () => { stop = true; };
    }, [visibleIds, selected, catalog, storageEpoch]);
    const sizeText = (x) => {
        const m = sizes[x.id];
        if (m && !m.error)
            return (m.complete ? "" : "≥ ") + formatBytes(m.bytes) + " sur disque" + (m.complete ? "" : " (partiel)");
        if (x.declared_bytes !== undefined)
            return formatBytes(x.declared_bytes) + " · estimation Steam";
        return x.path ? "Taille à mesurer" : "Taille inconnue";
    };
    const measureSelected = async (id) => {
        setMeasuring(true);
        try {
            const r = await measureGame(id, true);
            if (alive.current)
                setSizes(old => ({ ...old, [id]: r }));
        }
        catch (e) {
            if (alive.current)
                setErr(String(e));
        }
        finally {
            if (alive.current)
                setMeasuring(false);
        }
    };
    if (active?.adapter === "gtaiv" && active.enabled)
        return SP_REACT.createElement(GTAIV, { gameId: active.id, onBack: () => { setCatalog(""); void load(); } });
    const status = (x) => x.enabled ? "✓ Gestion activée" : x.can_enable ? "✓ Pris en charge" : x.supported ? "⚠ À configurer" : "Non pris en charge";
    const pathForm = (id) => SP_REACT.createElement(SP_REACT.Fragment, null,
        id === "new" && SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.TextField, { label: "Nom du jeu", value: name, onChange: e => setName(e.target.value) })),
        SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.TextField, { label: "Dossier d\u2019installation", placeholder: "/home/deck/Games/Mon jeu", value: path, onChange: e => setPath(e.target.value) })),
        SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.ButtonItem, { disabled: busy || !path.trim() || (id === "new" && !name.trim()), onClick: () => void mutate(() => id === "new" ? addManual(name, path) : associate(id, path), () => { setEditing(""); setPath(""); setName(""); }) }, "Enregistrer le dossier")),
        SP_REACT.createElement(DFL.PanelSectionRow, null,
            SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => setEditing("") }, "Annuler")));
    if (g)
        return SP_REACT.createElement("div", null,
            SP_REACT.createElement(DFL.PanelSection, { title: "FICHE DU JEU" },
                SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement(DFL.ButtonItem, { onClick: () => { setSelected(""); setEditing(""); } }, "\u2190 Biblioth\u00E8que")),
                SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 12 } },
                        SP_REACT.createElement("strong", null, g.name),
                        note(g.provider),
                        note(status(g), g.can_enable ? colors.green : g.supported ? colors.yellow : colors.muted),
                        note("Installation : " + (g.path || "Non résolue")),
                        note(sizeText(g), colors.green),
                        sizes[g.id]?.free !== undefined && note(formatBytes(sizes[g.id].free) + " libres sur ce disque"),
                        note("Taille du dossier installé, mods/archives présents inclus ; préfixe Proton et shaders externes non inclus."),
                        g.path_kind && note("Source du chemin : " + g.path_kind),
                        g.executable && note("Exécutable : " + g.executable),
                        g.hint && note(g.hint, colors.yellow),
                        !g.supported && note("Aucun catalogue compatible pour cette édition. Aucun mod ne sera installé automatiquement."))),
                err && SP_REACT.createElement(DFL.PanelSectionRow, null, note(err, colors.red)),
                g.path && SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement(DFL.ButtonItem, { disabled: measuring, onClick: () => void measureSelected(g.id) }, measuring ? "Mesure…" : "Actualiser la taille sur disque")),
                g.can_enable && !g.enabled && SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, layout: "below", description: "Ajoute le jeu \u00E0 Mes jeux activ\u00E9s. Ne modifie aucun fichier de jeu.", onClick: () => void mutate(() => enable(g.id, true)) }, "Activer la gestion des mods")),
                g.enabled && SP_REACT.createElement(SP_REACT.Fragment, null,
                    SP_REACT.createElement(DFL.PanelSectionRow, null,
                        SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, description: "Choisir, installer, d\u00E9sactiver et v\u00E9rifier les mods.", layout: "below", onClick: () => setCatalog(g.id) }, "Ouvrir le catalogue de mods \u2192")),
                    SP_REACT.createElement(DFL.PanelSectionRow, null,
                        SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, layout: "below", description: "Masque la gestion ; les mods install\u00E9s sont conserv\u00E9s.", onClick: () => DFL.showModal(SP_REACT.createElement(DFL.ConfirmModal, { strTitle: "D\u00E9sactiver la gestion ?", strDescription: "Ne d\u00E9sinstalle ni le jeu ni ses mods. Pour retirer des mods, utilise d\u2019abord le catalogue.", onOK: () => void mutate(() => enable(g.id, false)) })) }, "D\u00E9sactiver la gestion"))),
                !g.steam && editing !== g.id && SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => { setEditing(g.id); setPath(g.path || ""); } }, g.path ? "Modifier / confirmer le dossier" : "Associer le dossier du jeu")),
                editing === g.id && pathForm(g.id),
                g.manual && SP_REACT.createElement(DFL.PanelSectionRow, null,
                    SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, description: "Retire uniquement la fiche, sans supprimer de fichiers.", onClick: () => DFL.showModal(SP_REACT.createElement(DFL.ConfirmModal, { strTitle: "Retirer cette fiche ?", strDescription: "Le jeu et son dossier restent intacts.", onOK: () => void mutate(() => forget(g.id), () => setSelected("")) })) }, "Retirer de la biblioth\u00E8que"))));
    const visible = games.filter(x => (filter === "all" || filter === "steam" && x.steam || filter === "nonsteam" && !x.steam || filter === "supported" && x.supported || filter === "enabled" && x.enabled) && (!query || x.name.toLowerCase().includes(query.toLowerCase())));
    const limit = 16;
    const p = Math.min(page, Math.max(0, Math.ceil(visible.length / limit) - 1));
    const cycleFilter = () => { const i = filters.findIndex(x => x.key === filter); setFilter(filters[(i + 1) % filters.length].key); setPage(0); };
    return SP_REACT.createElement("div", null,
        SP_REACT.createElement(Updates, null),
        SP_REACT.createElement(DFL.PanelSection, { title: "BIBLIOTH\u00C8QUE LOCALE" },
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 12 } },
                    SP_REACT.createElement("strong", null, "Decky Mod Manager"),
                    note("v" + VERSION + " · " + games.length + " installations détectées"),
                    note(games.filter(x => x.steam).length + " Steam · " + games.filter(x => !x.steam).length + " non-Steam"),
                    note(games.filter(x => x.supported).length + " prises en charge · " + games.filter(x => x.enabled).length + " activées", colors.green))),
            err && SP_REACT.createElement(DFL.PanelSectionRow, null, note(err, colors.red)),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => void load() }, busy ? "Détection…" : "Actualiser la bibliothèque")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.TextField, { label: "Rechercher un jeu", value: query, onChange: e => { setQuery(e.target.value); setPage(0); }, bShowClearAction: true })),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: cycleFilter },
                    "Filtre : ",
                    filters.find(x => x.key === filter)?.label,
                    " \u21BB")),
            !visible.length && !busy && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Aucune installation correspondant à ce filtre.")),
            visible.slice(p * limit, (p + 1) * limit).map(x => SP_REACT.createElement(DFL.PanelSectionRow, { key: x.id },
                SP_REACT.createElement(DFL.ButtonItem, { layout: "below", description: SP_REACT.createElement("div", null,
                        SP_REACT.createElement("span", { style: { color: x.can_enable ? colors.green : x.supported ? colors.yellow : colors.muted } }, status(x)),
                        SP_REACT.createElement("div", null,
                            x.provider,
                            " \u00B7 ",
                            x.path ? "Dossier détecté" : "Dossier à associer"),
                        SP_REACT.createElement("div", null, sizeText(x))), onClick: () => { setSelected(x.id); setErr(""); setEditing(""); } },
                    x.name,
                    " \u2192"))),
            visible.length > limit && SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: () => setPage((p + 1) % Math.ceil(visible.length / limit)) },
                    "Page ",
                    p + 1,
                    "/",
                    Math.ceil(visible.length / limit),
                    " \u00B7 suivante")),
            warnings.map((w, i) => SP_REACT.createElement(DFL.PanelSectionRow, { key: i }, note(w, colors.yellow)))),
        SP_REACT.createElement(DFL.PanelSection, { title: "AJOUTER UN JEU NON-STEAM" },
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Steam, raccourcis non-Steam, Heroic / Legendary et Lutris détectés en lecture seule. Si ton jeu reste introuvable, indique son dossier ici.")),
            editing === "new" ? pathForm("new") : SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => { setEditing("new"); setPath(""); setName(""); } }, "Ajouter manuellement")),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Les jeux non pris en charge sont affichés, pas modifiés. Notre catalogue de mods local ne s’abonne pas au Steam Workshop."))));
}
var index = definePlugin(() => { const stop = startUpdates(); return { name: title, title: SP_REACT.createElement("div", { className: DFL.staticClasses.Title }, "Decky Mod Manager"), content: SP_REACT.createElement(Content, null), icon: SP_REACT.createElement(UpdateIcon, null), onDismount() { stop(); } }; });

export { index as default };
//# sourceMappingURL=index.js.map
