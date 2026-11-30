import React, {useEffect,useRef,useState} from "react";
import {ButtonItem,PanelSection,PanelSectionRow,ConfirmModal,showModal,staticClasses} from "@decky/ui";
import {callable,definePlugin,toaster} from "@decky/api";

import {Status,getStatus,startAction,title,colors,VERSION,formatBytes} from "../common";
export function GTAIV({gameId,onBack}:{gameId:string;onBack:()=>void}){
  const [s,setS]=useState<Status|null>(null);
  const [starting,setStarting]=useState(false);
  const [error,setError]=useState("");
  const [log,setLog]=useState(false);
  const [advanced,setAdvanced]=useState(false);
  const alive=useRef(true);
  const reading=useRef(false);
  const refresh=async()=>{
    if(reading.current)return;
    reading.current=true;
    try{const next=await getStatus(gameId);if(alive.current){setS(next);setError("");}}
    catch(ex){if(alive.current)setError(String(ex));}
    finally{reading.current=false;}
  };
  useEffect(()=>{
    alive.current=true;void refresh();
    const t=setInterval(()=>void refresh(),3500);
    return()=>{alive.current=false;clearInterval(t);};
  },[]);
  const busy=starting||!s||s.busy;
  const ready=!!s?.ready;
  const permitted=ready&&s?.version==="1.2.0.59";
  const stage=(key:string)=>s?.stages[key];
  const run=async(a:string)=>{
    setStarting(true);
    try{
      const res=await startAction(gameId,a);
      toaster.toast({title,body:res.message});
      if(!res.ok)setError(res.message);
      else setS(old=>old?{...old,busy:true,job:{running:true,action:a}}:old);
    }catch(ex){setError(String(ex));}
    finally{setStarting(false);void refresh();}
  };
  const ask=(action:string,label:string,message:string,destructive=false)=>{
    showModal(<ConfirmModal strTitle={label} strDescription={message} strOKButtonText={destructive?"Confirmer":"Continuer"}
              strCancelButtonText="Annuler" bDestructiveWarning={destructive} onOK={()=>void run(action)}/>);
  };
  const note=(v:React.ReactNode,color=colors.muted)=><div style={{fontSize:12,color,lineHeight:"1.45",padding:"4px 0",whiteSpace:"pre-wrap"}}>{v}</div>;
  const button=(label:string,act:string,desc:string,disable=false,destructive=false,confirm?:string)=><PanelSectionRow>
      <ButtonItem layout="below" description={desc} disabled={busy||disable} onClick={()=>ask(act,label,confirm||"GTA IV et Rockstar Launcher doivent être fermés. L'opération va modifier uniquement les fichiers suivis de ce jeu.",destructive)}>{label}</ButtonItem>
    </PanelSectionRow>;
  const labels:Record<string,string>={verified:"✓ Fichiers vérifiés",anomaly:"⚠ Anomalie de fichiers",legacy:"? Ancien installateur · empreintes absentes",stale:"↻ Vérification requise",config:"⚠ Configuration modifiée"};
  const mod=(key:string,label:string,desc:string,retired=false)=>{
    const rec=stage(key);
    const stored=s?.storage?.mods[key];
    if(retired&&!rec&&!stored?.download_bytes&&!stored?.archive_bytes)return null;
    const color=rec?.integrity==="verified"?colors.green:rec?.integrity==="anomaly"?colors.red:colors.yellow;
    return <React.Fragment>
      {rec&&<PanelSectionRow>{note(label+" · "+(labels[rec.integrity]||"À vérifier")+(rec.tested?" · Test en jeu confirmé":"")+"\n"+rec.verified+"/"+rec.files+" empreintes conformes"+(rec.missing?" · "+rec.missing+" absents":"")+(rec.changed?" · "+rec.changed+" modifiés":"")+(rec.config?" · "+rec.config+" réglages modifiés":"")+(rec.unknown?" · "+rec.unknown+" sans empreinte":""),color)}</PanelSectionRow>}
      {rec&&rec.disk_bytes!==undefined&&<PanelSectionRow>{note("Sur disque : "+formatBytes(rec.disk_bytes)+(rec.owned_bytes!==undefined&&rec.owned_bytes<rec.disk_bytes?" · dont "+formatBytes(rec.owned_bytes)+" propres à ce mod":""),colors.green)}</PanelSectionRow>}
      {!!stored&&(stored.download_bytes>0||stored.archive_bytes>0||!stored.archives_complete)&&<PanelSectionRow>{note("Cache : "+formatBytes(stored.download_bytes)+" · archives : "+(stored.archives_complete?"":"≥ ")+formatBytes(stored.archive_bytes),colors.yellow)}</PanelSectionRow>}
      {!rec&&!retired&&(!stored||!stored.archive_bytes)&&<PanelSectionRow>{note("Non installé · taille réelle connue après installation.")}</PanelSectionRow>}
      {(!retired||rec)&&button((rec?"Désactiver · ":"Activer · ")+label,(rec?"off:":"on:")+key,rec?rec.status:desc,rec?!ready:!permitted,!!rec,
        rec?"Les fichiers suivis sont retirés et archivés. Relance le jeu après toute modification.":"Installe depuis la source publique, sans écraser d'autres mods. Ferme GTA IV.")}
      {rec&&button("Désinstaller + libérer · "+label,"remove_mod:"+key,"Retire les fichiers propres au mod, ses archives et son téléchargement.",!ready,true,"Supprimer définitivement ce mod et ses copies de récupération ? Les fichiers partagés et les sauvegardes restent protégés.")}
      {!rec&&!!stored?.archive_bytes&&button("Purger les archives · "+label,"purge_mod:"+key,"Supprime uniquement les copies de récupération de ce mod.",!ready,true,"Supprimer définitivement toutes les archives de récupération de ce mod ?")}
      {!!stored?.download_bytes&&button("Supprimer téléchargement · "+label,"purge_download:"+key,"Conserve le mod installé et les copies de récupération.",!ready,true,"Supprimer le téléchargement géré par le plugin ? Il sera retéléchargé si nécessaire.")}
      {rec&&advanced&&button("Vérifier · "+label,"verify:"+key,"Empreintes SHA-256 de tous les fichiers, sans modifier le jeu.",!ready)}
      {rec&&advanced&&rec.integrity==="verified"&&!rec.tested&&button("Confirmer test · "+label,"confirm:"+key,"Seulement après avoir constaté le fonctionnement réel dans le jeu.",!ready,false,"As-tu réellement relancé GTA IV et observé ce mod en fonctionnement ? Quitte le jeu avant de confirmer.")}
      {rec&&advanced&&rec.details?.map((x,i)=><PanelSectionRow key={i}>{note(x,colors.yellow)}</PanelSectionRow>)}
    </React.Fragment>;
  };
  return <div>
    <PanelSection>
      <PanelSectionRow><ButtonItem onClick={onBack}>← Bibliothèque de jeux</ButtonItem></PanelSectionRow>
      <PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:12}}>
        <div style={{fontSize:10,letterSpacing:1.5,color:colors.green,fontWeight:700}}>STEAM DECK LCD · SOLO · {VERSION}</div>
        <div style={{fontSize:19,fontWeight:700,margin:"6px 0"}}>Liberty City RP</div>
        {note(ready?("GTA IV "+s?.version+" · "+Object.keys(s?.stages||{}).length+" modules suivis"):(s?.error||"Recherche de GTA IV…"),ready?colors.green:colors.yellow)}
        {s?.free!==undefined&&note("Disque des téléchargements : "+formatBytes(s.free)+" libres")}
        {s?.game_free!==undefined&&note("Disque du jeu : "+formatBytes(s.game_free)+" libres")}
        {note("Sources publiques · aucun Nexus · aucune nouvelle installation .NET")}
      </div></PanelSectionRow>
      {busy&&<PanelSectionRow>{note(s?.job?.action?"Opération : "+s.job.action+"… Ne lance pas le jeu.":"Vérification…",colors.yellow)}</PanelSectionRow>}
      {s?.job&&!s.job.running&&s.job.message&&<PanelSectionRow>{note(s.job.message,s.job.ok?colors.green:colors.red)}</PanelSectionRow>}
      {error&&<PanelSectionRow>{note(error,colors.red)}</PanelSectionRow>}
      {!ready&&<PanelSectionRow>{note("Installe GTA IV Complete Edition (Steam). Lance-le une fois et connecte Rockstar avant de quitter.")}</PanelSectionRow>}
      {ready&&!permitted&&<PanelSectionRow>{note("Installation bloquée : version ciblée 1.2.0.59.",colors.red)}</PanelSectionRow>}
      <PanelSectionRow><ButtonItem disabled={starting} onClick={()=>void refresh()}>Actualiser</ButtonItem></PanelSectionRow>
    </PanelSection>
    <PanelSection title="RÉPARER LE DÉMARRAGE">
      <PanelSectionRow>{note("Erreur Windows XP / Vista, Rockstar ou ancien .NET ? Commence ici. Aucune nouvelle installation .NET.",colors.yellow)}</PanelSectionRow>
      {!s?.protontricks&&button("Installer Protontricks","install_protontricks","Flatpak officiel Flathub (sans sudo)",false)}
      {button("Réparer Windows / Proton","repair_windows","Rétablit Windows 10 et contrôle la version Wine annoncée.",!ready||!s?.protontricks,false,"Ferme GTA IV et Rockstar. Le registre du préfixe GTA IV est sauvegardé; le réglage Windows et les exceptions Rockstar anciennes sont corrigés. Tes sauvegardes restent intactes.")}
      {s?.windows_repair&&<PanelSectionRow>{note("Dernier contrôle Wine : "+s.windows_repair.version+" · "+s.windows_repair.overrides+" exceptions corrigées",colors.green)}</PanelSectionRow>}
      {button("Isoler les mods · démarrage test","safe_launch","Archive les modules suivis, répare Windows et conserve les sauvegardes.",!ready||!s?.protontricks,false,"Les modules installés par ce gestionnaire sont retirés et archivés sans effacer le cache, les autres mods ou les sauvegardes. Ensuite, lance GTA IV pour tester. Tu pourras réinstaller les modules un à un.")}
    </PanelSection>
    <PanelSection title="CONTRÔLE DES MODS">
      {button("Vérifier tous les mods","verify","Relit tous les fichiers et contrôle SHA-256. Aucun changement dans le jeu.",!ready,false,"Lancer une vérification complète ? Elle peut prendre quelques minutes sur les packs volumineux.")}
      <PanelSectionRow>{note("Vert = fichiers conformes, pas preuve de chargement en jeu. Les anciens modules sans empreinte restent non certifiés. Relance GTA IV pour appliquer les changements.")}</PanelSectionRow>
      <PanelSectionRow><ButtonItem disabled={busy} onClick={()=>setAdvanced(!advanced)}>{advanced?"Masquer les détails":"Détails / confirmer les tests en jeu"}</ButtonItem></PanelSectionRow>
    </PanelSection>
    <PanelSection title="PACK PRINCIPAL">
      {button("Installer / reprendre le pack","base","FusionFix, intérieurs, textures, voitures, PNJ +25 %, partie libre si profil unique.",!permitted,false,"Le pack installe les dépendances Proton nécessaires (une copie de sécurité peut prendre plusieurs Gio), puis les mods et une sauvegarde dans un nouvel emplacement. Ferme GTA IV et Rockstar.")}
      {button("Préparer Proton","prepare_proton","Installe d3dx9_43 puis remet Windows 10 dans le préfixe de GTA IV.",!permitted)}
      <PanelSectionRow>{note('FusionFix : choisis Proton Experimental, ou ajoute dans les propriétés Steam du jeu : WINEDLLOVERRIDES="dinput8=n,b" %command%. Une seule fois.')}</PanelSectionRow>
      {mod("fusionfix","FusionFix","Base graphique et ASI loader")}
      {mod("unlocked","Liberty Unlocked","Intérieurs accessibles")}
      {mod("textures","Textures HD légères","Pack de textures divers")}
      {mod("dayl","DayL Natural Timecycle","Lumière naturelle · option expérimentale sans ENB. Arrêt si conflit.")}
      {mod("cars","Voitures réelles","GCU Car Pack")}
    </PanelSection>
    <PanelSection title="POPULATION">
      {mod("population","Densité de piétons","+25 % conseillé")}
      {mod("pedactions","Various Pedestrian Actions","Animations PNJ · option expérimentale, variante standard seulement.")}
      <PanelSectionRow>{note(stage("population")?"Plafonds piétons : +"+stage("population")?.percent+" %":"Population d'origine")}</PanelSectionRow>
      {[15,25,40,0].map(p=><React.Fragment key={p}>{button(p===0?"Population d'origine":"+"+p+" %","pop:"+p,p===25?"Conseillé sur LCD":p===40?"Expérimental":p===0?"Retire le changement":"Prudent",!permitted||!stage("fusionfix"),p===0)}</React.Fragment>)}
    </PanelSection>
    <PanelSection title="PARTIE LIBRE">
      <PanelSectionRow>{note(s?.save?"✓ Une partie importée est présente. Pause → Jeu → Charger une partie.":"Histoire terminée à 100 % : explore Liberty City sans refaire les missions.",s?.save?colors.green:colors.muted)}</PanelSectionRow>
      {s?.profiles?.length===1?button("Importer partie libre","save","Nouvel emplacement ; tes saves restent intactes.",!permitted||!!s.save):
       s?.profiles?.map(p=><React.Fragment key={p.id}>{button("Importer · "+p.label,"save:"+p.id,"Sélectionne le profil Rockstar à utiliser.",!permitted||!!s.save)}</React.Fragment>)}
      {!s?.profiles?.length&&<PanelSectionRow>{note("Aucun profil détecté. Démarre le jeu jusqu'au premier moment jouable, puis quitte.")}</PanelSectionRow>}
      {button("Retirer la partie importée","save_remove","Seulement si la save créée ici est restée identique.",!ready||!s?.save,true,"Supprime uniquement la sauvegarde importée par ce plugin si elle n'a jamais été modifiée. Toutes tes parties et ta progression personnelle sont conservées.")}
    </PanelSection>
    <PanelSection title="MODE LIBRE SANS .NET">
      <PanelSectionRow>{note("Alternative conseillée si Overhaul échoue. Liberty's Legacy nécessite son archive 2.4.1 de l'auteur (GTAForums), dans Téléchargements. Le hook natif est installé automatiquement si nécessaire.")}</PanelSectionRow>
      {mod("trainer","Liberty's Legacy","Personnages, véhicules et options libres ; sans .NET")}
    </PanelSection>
    <PanelSection title="ANCIENS MODULES / AVANCÉ">
      <PanelSectionRow>{note("Le RP .NET n’est plus proposé. Les anciens fichiers sont détectés et peuvent être retirés. Le trainer natif ne remplace pas un véritable système RP complet.",colors.yellow)}</PanelSectionRow>
      {mod("overhaul","Overhaul historique","",true)}
      {mod("activities","Activities historique","",true)}
      {mod("survival","Survival historique","",true)}
      {mod("hook","ScriptHookDotNet historique","",true)}
      {advanced&&mod("native","Hook natif","Pour trainer sans .NET")}
      {advanced&&<PanelSectionRow>{note("Réglages LCD : résolution 1280×800, limite 30 FPS, textures élevées, ombres moyennes, distance de vue 25, détail 30, circulation 30. À ajuster après test.")}</PanelSectionRow>}
    </PanelSection>
    <PanelSection title="STOCKAGE / RETOUR D'ORIGINE">
      {s?.storage&&<PanelSectionRow>{note("Téléchargements : "+(s.storage.downloads.complete?"":"≥ ")+formatBytes(s.storage.downloads.bytes)+" · archives : "+(s.storage.archives.complete?"":"≥ ")+formatBytes(s.storage.archives.bytes),colors.green)}</PanelSectionRow>}
      {button("Supprimer les téléchargements","downloads_clean","Garde les mods installés, les sauvegardes et les shaders.",!ready,true,"Supprimer les téléchargements et fichiers temporaires du gestionnaire ? Les sources importées manuellement sont conservées.")}
      {button("Purger les archives des mods","archives_clean","Copies de récupération reconnues uniquement. Mods actifs conservés.",!ready,true,"Supprimer définitivement les copies de récupération des mods ? Les fichiers inconnus et les sauvegardes restent conservés.")}
      {button(s?.storage?.auto_clean_downloads?"✓ Auto-nettoyage téléchargements : activé":"Auto-nettoyage téléchargements : désactivé",s?.storage?.auto_clean_downloads?"auto_downloads_off":"auto_downloads_on","Après une installation réussie, efface le cache du mod concerné.",!ready,false,"Modifier le réglage ? Aucun téléchargement actuel ne sera supprimé immédiatement.")}

      {button("Estimer l'espace récupérable","measure","Mods, téléchargements, archives Proton et shaders GTA IV.",!ready)}
      {typeof s?.job?.estimate==="number"&&<PanelSectionRow>{note("Estimation : "+(s.job.estimate/1073741824).toFixed(2)+" Gio",colors.green)}</PanelSectionRow>}
      {button("Vider le cache","cache","Archives téléchargées + shaders GTA IV uniquement.",false,true,"Efface les téléchargements du pack et le cache shader de GTA IV. Les shaders pourront être retéléchargés ou recréés. Garde les mods actifs et les sauvegardes.")}
      {button("Désinstaller + libérer l'espace","clean","Retire tous les modules suivis et leurs archives, restaure Proton si une copie existe.",!ready,true,"Suppression définitive des mods suivis, de leurs archives, caches GTA IV et copies Proton du pack. Les saves sont sauvegardées et le jeu d'origine conservé. Les dossiers vides sont supprimés ; les fichiers non suivis, y compris tes ajouts manuels, restent en place. Quitte GTA IV et Rockstar avant de confirmer.")}
      {button("Restaurer / nettoyer Proton","clean_proton","Seulement après retrait des mods ; copies de sauvegardes préservées.",!ready||Object.keys(s?.stages||{}).length>0,true,"Restaure le préfixe Proton sauvegardé (si disponible) et efface les anciennes copies du pack. Les données et paramètres hors sauvegardes de l'ancien préfixe ne seront plus récupérables.")}
      <PanelSectionRow>{note("Désinstalle les mods depuis ce menu AVANT de désinstaller le plugin Decky. Ne supprime jamais le compatdata actif manuellement.")}</PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={()=>setLog(!log)}>{log?"Masquer journal":"Afficher journal"}</ButtonItem></PanelSectionRow>
      {log&&<PanelSectionRow><div style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",fontSize:11,background:"#111820",padding:8,color:"#d4dce8"}}>{s?.log||"Journal vide."}</div></PanelSectionRow>}
    </PanelSection>
  </div>;
}
