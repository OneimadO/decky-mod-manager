import React, {useEffect,useRef,useState} from "react";
import {ButtonItem,PanelSection,PanelSectionRow,ConfirmModal,showModal,staticClasses} from "@decky/ui";
import {callable,definePlugin,toaster} from "@decky/api";

type Stage={status:string;percent?:number;missing:number};
type Status={ready:boolean;busy:boolean;error?:string;version?:string;game?:string;free?:number;stages:Record<string,Stage>;profiles:{id:string;label:string}[];save?:boolean;dependencies?:Record<string,string>;snapshot?:boolean;protontricks?:boolean;job?:{action?:string;running?:boolean;ok?:boolean;message?:string;estimate?:number};log?:string};
const getStatus=callable<[],Status>("get_status");
const startAction=callable<[string],{ok:boolean;message:string}>("start_action");
const title="GTA IV – Liberty City RP";
const colors={green:"#88d4b2",yellow:"#edc777",red:"#f39492",muted:"#9da9b8",surface:"#1e2938"};

function Content(){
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
    try{const next=await getStatus();if(alive.current){setS(next);setError("");}}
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
      const res=await startAction(a);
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
  const mod=(key:string,label:string,desc:string)=>{
    const rec=stage(key);
    return button((rec?"Désactiver · ":"Activer · ")+label,(rec?"off:":"on:")+key,
        rec?rec.missing?rec.missing+" fichiers manquants · retirer puis réinstaller":rec.status:desc,
        rec?!ready:!permitted,!!rec,
        rec?"Les fichiers du module seront désactivés et conservés dans une archive de récupération. Le nettoyage complet effacera ensuite ces archives.":"Installe depuis la source publique du mod. Les autres mods et les fichiers existants ne seront pas écrasés.");
  };
  return <div>
    <PanelSection>
      <PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:12}}>
        <div style={{fontSize:10,letterSpacing:1.5,color:colors.green,fontWeight:700}}>STEAM DECK LCD · SOLO · 0.1.1</div>
        <div style={{fontSize:19,fontWeight:700,margin:"6px 0"}}>Liberty City RP</div>
        {note(ready?("GTA IV "+s?.version+" · "+Object.keys(s?.stages||{}).length+" modules suivis"):(s?.error||"Recherche de GTA IV…"),ready?colors.green:colors.yellow)}
        {s?.free!==undefined&&note("Espace libre interne : "+(s.free/1073741824).toFixed(1)+" Gio")}
        {note("Sources publiques · aucun Nexus · aucun sudo")}
      </div></PanelSectionRow>
      {busy&&<PanelSectionRow>{note(s?.job?.action?"Opération : "+s.job.action+"… Ne lance pas le jeu.":"Vérification…",colors.yellow)}</PanelSectionRow>}
      {s?.job&&!s.job.running&&s.job.message&&<PanelSectionRow>{note(s.job.message,s.job.ok?colors.green:colors.red)}</PanelSectionRow>}
      {error&&<PanelSectionRow>{note(error,colors.red)}</PanelSectionRow>}
      {!ready&&<PanelSectionRow>{note("Installe GTA IV Complete Edition (Steam). Lance-le une fois et connecte Rockstar avant de quitter.")}</PanelSectionRow>}
      {ready&&!permitted&&<PanelSectionRow>{note("Installation bloquée : version ciblée 1.2.0.59.",colors.red)}</PanelSectionRow>}
      <PanelSectionRow><ButtonItem disabled={starting} onClick={()=>void refresh()}>Actualiser</ButtonItem></PanelSectionRow>
    </PanelSection>
    <PanelSection title="PACK PRINCIPAL">
      {!s?.protontricks&&button("Installer Protontricks","install_protontricks","Flatpak officiel Flathub (sans sudo)",!ready)}
      {button("Installer / reprendre le pack","base","FusionFix, intérieurs, textures, voitures, PNJ +25 %, partie libre si profil unique.",!permitted,false,"Le pack installe les dépendances Proton nécessaires (une copie de sécurité peut prendre plusieurs Gio), puis les mods et une sauvegarde dans un nouvel emplacement. Ferme GTA IV et Rockstar.")}
      {button("Préparer Proton","prepare_proton","Installe d3dx9_43 puis remet Windows 10 dans le préfixe de GTA IV.",!permitted)}
      {button("Réparer Windows / Proton","repair_windows","Erreur Windows XP/Vista après .NET ? Rétablit Windows 10 sans réinitialiser le préfixe.",!ready||!s?.protontricks,false,"Quitte GTA IV et Rockstar Launcher. Cette commande rétablit la version Windows 10 du préfixe Proton GTA IV, sans supprimer les mods, les sauvegardes ni .NET.")}
      <PanelSectionRow>{note('FusionFix : choisis Proton Experimental, ou ajoute dans les propriétés Steam du jeu : WINEDLLOVERRIDES="dinput8=n,b" %command%. Une seule fois.')}</PanelSectionRow>
      {mod("fusionfix","FusionFix","Base graphique et ASI loader")}
      {mod("unlocked","Liberty Unlocked","Intérieurs accessibles")}
      {mod("textures","Textures HD légères","Pack de textures divers")}
      {mod("cars","Voitures réelles","GCU Car Pack")}
    </PanelSection>
    <PanelSection title="POPULATION">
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
    <PanelSection title="RP EXPÉRIMENTAL">
      <PanelSectionRow>{note("Si .NET échoue, ne réessaie pas en boucle : utilise Réparer Windows / Proton puis le mode libre sans .NET.",colors.yellow)}</PanelSectionRow>
      {button("Installer GTA IV Overhaul","rp","Carrière criminelle, économie ; ScriptHookDotNet, .NET 4.7.2 et C++.",!permitted||!stage("fusionfix"),false,"Option expérimentale non validée sur Steam Deck. Elle ajoute .NET et Visual C++ au préfixe, éventuellement plusieurs Gio. Ne l'installe qu'après avoir testé le pack de base.")}
      {mod("overhaul","Overhaul","Nécessite le hook complet")}
      <PanelSectionRow><ButtonItem disabled={busy} onClick={()=>setAdvanced(!advanced)}>{advanced?"Masquer options avancées":"Options avancées"}</ButtonItem></PanelSectionRow>
      {advanced&&<>
        {mod("hook","ScriptHookDotNet","Dépend de .NET 4.7.2")}
        {mod("native","Hook natif","Pour trainer sans .NET")}
      </>}
    </PanelSection>
    <PanelSection title="STOCKAGE / RETOUR D'ORIGINE">
      {button("Estimer l'espace récupérable","measure","Mods, téléchargements, archives Proton et shaders GTA IV.",!ready)}
      {typeof s?.job?.estimate==="number"&&<PanelSectionRow>{note("Estimation : "+(s.job.estimate/1073741824).toFixed(2)+" Gio",colors.green)}</PanelSectionRow>}
      {button("Vider le cache","cache","Archives téléchargées + shaders GTA IV uniquement.",false,true,"Efface les téléchargements du pack et le cache shader de GTA IV. Les shaders pourront être retéléchargés ou recréés. Garde les mods actifs et les sauvegardes.")}
      {button("Désinstaller + libérer l'espace","clean","Retire tous les modules suivis et leurs archives, restaure Proton si une copie existe.",!ready,true,"Suppression définitive des mods suivis, de leurs archives, caches GTA IV et copies Proton du pack. Les saves sont sauvegardées et le jeu d'origine conservé. Les dossiers de mods créés par notre pack (plugins/update/scripts) seront supprimés avec leurs résidus, y compris tes éventuels ajouts manuels dans ces dossiers. Les autres fichiers non suivis ne sont pas supprimés. Quitte GTA IV et Rockstar avant de confirmer.")}
      {button("Restaurer / nettoyer Proton","clean_proton","Seulement après retrait des mods ; copies de sauvegardes préservées.",!ready||Object.keys(s?.stages||{}).length>0,true,"Restaure le préfixe Proton sauvegardé (si disponible) et efface les anciennes copies du pack. Les données et paramètres hors sauvegardes de l'ancien préfixe ne seront plus récupérables.")}
      <PanelSectionRow>{note("Désinstalle les mods depuis ce menu AVANT de désinstaller le plugin Decky. Ne supprime jamais le compatdata actif manuellement.")}</PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={()=>setLog(!log)}>{log?"Masquer journal":"Afficher journal"}</ButtonItem></PanelSectionRow>
      {log&&<PanelSectionRow><div style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",fontSize:11,background:"#111820",padding:8,color:"#d4dce8"}}>{s?.log||"Journal vide."}</div></PanelSectionRow>}
    </PanelSection>
  </div>;
}
export default definePlugin(()=>({name:"GTA IV - Liberty City RP",title:<div className={staticClasses.Title}>GTA IV · Liberty RP</div>,content:<Content/>,icon:<span style={{fontWeight:900,fontSize:14}}>IV</span>,onDismount(){}}));
