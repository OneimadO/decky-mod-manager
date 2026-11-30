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

const getStatus = callable("get_status");
const startAction = callable("start_action");
const title = "Decky Mod Manager";
const colors = { green: "#88d4b2", yellow: "#edc777", red: "#f39492", muted: "#9da9b8", surface: "#1e2938" };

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
        if (retired && !rec)
            return null;
        const color = rec?.integrity === "verified" ? colors.green : rec?.integrity === "anomaly" ? colors.red : colors.yellow;
        return SP_REACT.createElement(SP_REACT.Fragment, null,
            rec && SP_REACT.createElement(DFL.PanelSectionRow, null, note(label + " · " + (labels[rec.integrity] || "À vérifier") + (rec.tested ? " · Test en jeu confirmé" : "") + "\n" + rec.verified + "/" + rec.files + " empreintes conformes" + (rec.missing ? " · " + rec.missing + " absents" : "") + (rec.changed ? " · " + rec.changed + " modifiés" : "") + (rec.config ? " · " + rec.config + " réglages modifiés" : "") + (rec.unknown ? " · " + rec.unknown + " sans empreinte" : ""), color)),
            button((rec ? "Désactiver · " : "Activer · ") + label, (rec ? "off:" : "on:") + key, rec ? rec.status : desc, rec ? !ready : !permitted, !!rec, rec ? "Les fichiers suivis sont retirés et archivés. Relance le jeu après toute modification." : "Installe depuis la source publique, sans écraser d'autres mods. Ferme GTA IV."),
            rec && advanced && button("Vérifier · " + label, "verify:" + key, "Empreintes SHA-256 de tous les fichiers, sans modifier le jeu.", !ready),
            rec && advanced && rec.integrity === "verified" && !rec.tested && button("Confirmer test · " + label, "confirm:" + key, "Seulement après avoir constaté le fonctionnement réel dans le jeu.", !ready, false, "As-tu réellement relancé GTA IV et observé ce mod en fonctionnement ? Quitte le jeu avant de confirmer."),
            rec && advanced && rec.details?.map((x, i) => SP_REACT.createElement(DFL.PanelSectionRow, { key: i }, note(x, colors.yellow))));
    };
    return SP_REACT.createElement("div", null,
        SP_REACT.createElement(DFL.PanelSection, null,
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: onBack }, "\u2190 Tous les jeux")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 12 } },
                    SP_REACT.createElement("div", { style: { fontSize: 10, letterSpacing: 1.5, color: colors.green, fontWeight: 700 } }, "STEAM DECK LCD \u00B7 SOLO \u00B7 0.2.0 B\u00CATA"),
                    SP_REACT.createElement("div", { style: { fontSize: 19, fontWeight: 700, margin: "6px 0" } }, "Liberty City RP"),
                    note(ready ? ("GTA IV " + s?.version + " · " + Object.keys(s?.stages || {}).length + " modules suivis") : (s?.error || "Recherche de GTA IV…"), ready ? colors.green : colors.yellow),
                    s?.free !== undefined && note("Espace libre interne : " + (s.free / 1073741824).toFixed(1) + " Gio"),
                    note("Sources publiques · aucun Nexus · aucune nouvelle installation .NET"))),
            busy && SP_REACT.createElement(DFL.PanelSectionRow, null, note(s?.job?.action ? "Opération : " + s.job.action + "… Ne lance pas le jeu." : "Vérification…", colors.yellow)),
            s?.job && !s.job.running && s.job.message && SP_REACT.createElement(DFL.PanelSectionRow, null, note(s.job.message, s.job.ok ? colors.green : colors.red)),
            error && SP_REACT.createElement(DFL.PanelSectionRow, null, note(error, colors.red)),
            !ready && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Installe GTA IV Complete Edition (Steam). Lance-le une fois et connecte Rockstar avant de quitter.")),
            ready && !permitted && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Installation bloquée : version ciblée 1.2.0.59.", colors.red)),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: starting, onClick: () => void refresh() }, "Actualiser"))),
        SP_REACT.createElement(DFL.PanelSection, { title: "CONTR\u00D4LE DES MODS" },
            button("Vérifier tous les mods", "verify", "Relit tous les fichiers et contrôle SHA-256. Aucun changement dans le jeu.", !ready, false, "Lancer une vérification complète ? Elle peut prendre quelques minutes sur les packs volumineux."),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Vert = fichiers conformes, pas preuve de chargement en jeu. Les anciens modules sans empreinte restent non certifiés. Relance GTA IV pour appliquer les changements.")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { disabled: busy, onClick: () => setAdvanced(!advanced) }, advanced ? "Masquer les détails" : "Détails / confirmer les tests en jeu"))),
        SP_REACT.createElement(DFL.PanelSection, { title: "PACK PRINCIPAL" },
            !s?.protontricks && button("Installer Protontricks", "install_protontricks", "Flatpak officiel Flathub (sans sudo)", !ready),
            button("Installer / reprendre le pack", "base", "FusionFix, intérieurs, textures, voitures, PNJ +25 %, partie libre si profil unique.", !permitted, false, "Le pack installe les dépendances Proton nécessaires (une copie de sécurité peut prendre plusieurs Gio), puis les mods et une sauvegarde dans un nouvel emplacement. Ferme GTA IV et Rockstar."),
            button("Préparer Proton", "prepare_proton", "Installe d3dx9_43 puis remet Windows 10 dans le préfixe de GTA IV.", !permitted),
            button("Réparer Windows / Proton", "repair_windows", "Erreur Windows XP/Vista après .NET ? Rétablit Windows 10 sans réinitialiser le préfixe.", !ready || !s?.protontricks, false, "Quitte GTA IV et Rockstar Launcher. Cette commande rétablit la version Windows 10 du préfixe Proton GTA IV, sans supprimer les mods, les sauvegardes ni .NET."),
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
            button("Estimer l'espace récupérable", "measure", "Mods, téléchargements, archives Proton et shaders GTA IV.", !ready),
            typeof s?.job?.estimate === "number" && SP_REACT.createElement(DFL.PanelSectionRow, null, note("Estimation : " + (s.job.estimate / 1073741824).toFixed(2) + " Gio", colors.green)),
            button("Vider le cache", "cache", "Archives téléchargées + shaders GTA IV uniquement.", false, true, "Efface les téléchargements du pack et le cache shader de GTA IV. Les shaders pourront être retéléchargés ou recréés. Garde les mods actifs et les sauvegardes."),
            button("Désinstaller + libérer l'espace", "clean", "Retire tous les modules suivis et leurs archives, restaure Proton si une copie existe.", !ready, true, "Suppression définitive des mods suivis, de leurs archives, caches GTA IV et copies Proton du pack. Les saves sont sauvegardées et le jeu d'origine conservé. Les dossiers de mods créés par notre pack (plugins/update/scripts) seront supprimés avec leurs résidus, y compris tes éventuels ajouts manuels dans ces dossiers. Les autres fichiers non suivis ne sont pas supprimés. Quitte GTA IV et Rockstar avant de confirmer."),
            button("Restaurer / nettoyer Proton", "clean_proton", "Seulement après retrait des mods ; copies de sauvegardes préservées.", !ready || Object.keys(s?.stages || {}).length > 0, true, "Restaure le préfixe Proton sauvegardé (si disponible) et efface les anciennes copies du pack. Les données et paramètres hors sauvegardes de l'ancien préfixe ne seront plus récupérables."),
            SP_REACT.createElement(DFL.PanelSectionRow, null, note("Désinstalle les mods depuis ce menu AVANT de désinstaller le plugin Decky. Ne supprime jamais le compatdata actif manuellement.")),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement(DFL.ButtonItem, { onClick: () => setLog(!log) }, log ? "Masquer journal" : "Afficher journal")),
            log && SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { whiteSpace: "pre-wrap", overflowWrap: "anywhere", fontSize: 11, background: "#111820", padding: 8, color: "#d4dce8" } }, s?.log || "Journal vide."))));
}

const getGames = callable("get_games");
function Content() {
    const [games, setGames] = SP_REACT.useState([]);
    const [selected, setSelected] = SP_REACT.useState("");
    const [err, setErr] = SP_REACT.useState("");
    const [statuses, setStatuses] = SP_REACT.useState({});
    SP_REACT.useEffect(() => {
        let active = true;
        const load = async () => {
            try {
                const list = await getGames();
                if (!active)
                    return;
                setGames(list);
                for (const g of list) {
                    const st = await getStatus(g.id);
                    if (active)
                        setStatuses(prev => ({ ...prev, [g.id]: st }));
                }
            }
            catch (e) {
                if (active)
                    setErr(String(e));
            }
        };
        void load();
        return () => { active = false; };
    }, [selected]);
    if (selected === "gtaiv")
        return SP_REACT.createElement(GTAIV, { gameId: selected, onBack: () => setSelected("") });
    return SP_REACT.createElement("div", null,
        SP_REACT.createElement(DFL.PanelSection, { title: "MES JEUX" },
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { background: colors.surface, borderRadius: 8, padding: 12 } },
                    SP_REACT.createElement("strong", null, "Decky Mod Manager"),
                    SP_REACT.createElement("div", { style: { fontSize: 12, color: colors.muted, marginTop: 8 } }, "v0.2.0 b\u00EAta \u00B7 Un seul plugin, plusieurs jeux. S\u00E9lectionne un jeu pour g\u00E9rer ses mods."))),
            err && SP_REACT.createElement(DFL.PanelSectionRow, null, err),
            games.map(g => SP_REACT.createElement(DFL.PanelSectionRow, { key: g.id },
                SP_REACT.createElement(DFL.ButtonItem, { layout: "below", description: g.provider + " · " + (statuses[g.id]?.ready ? Object.keys(statuses[g.id].stages).length + " modules suivis" : statuses[g.id] ? "Jeu ou préfixe à préparer" : "Détection…"), onClick: () => setSelected(g.id) },
                    g.name,
                    " \u2192"))),
            SP_REACT.createElement(DFL.PanelSectionRow, null,
                SP_REACT.createElement("div", { style: { fontSize: 12, color: colors.muted } }, "Autres jeux : futurs modules Steam / non-Steam. Aucun mod non pris en charge n'est modifi\u00E9."))));
}
var index = definePlugin(() => ({ name: title, title: SP_REACT.createElement("div", { className: DFL.staticClasses.Title }, "Decky Mod Manager"), content: SP_REACT.createElement(Content, null), icon: SP_REACT.createElement("span", { style: { fontWeight: 900, fontSize: 14 } }, "MOD"), onDismount() { } }));

export { index as default };
//# sourceMappingURL=index.js.map
