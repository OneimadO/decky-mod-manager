import React,{useEffect,useState} from "react";
import {ButtonItem,PanelSection,PanelSectionRow,ConfirmModal,showModal} from "@decky/ui";
import {callable,toaster} from "@decky/api";
import {colors,title,VERSION,formatBytes} from "./common";

type Info={installed?:string;latest?:string;available?:boolean;size?:number;notes?:string;rollback?:string|null;unpublished?:boolean;error?:string};
type Staged={artifact?:string;name?:string;version?:string;hash?:string;rollback?:boolean;error?:string};
const check=callable<[],Info>("check_update");
const stage=callable<[string,boolean],Staged>("stage_update");
let info:Info={installed:VERSION};
let checking=false;
let timer:ReturnType<typeof setInterval>|undefined;
let notified="";
let generation=0;
const listeners=new Set<()=>void>();
function refreshUI(){listeners.forEach(x=>x());}
async function refresh(manual=false){
  if(checking)return;
  const gen=generation;
  checking=true;refreshUI();
  try {
    const value=await check();
    if(gen!==generation)return;
    info=value;
    if(info.available&&info.latest&&info.latest!==notified){
      notified=info.latest;
      toaster.toast({title,body:"Mise à jour "+info.latest+" disponible dans Decky Mod Manager."});
    }
  }catch(e){if(gen===generation)info={installed:VERSION,error:String(e)};}
  finally{if(gen===generation){checking=false;refreshUI();}}
}
export function startUpdates(){
  generation++;checking=false;
  if(timer!==undefined)clearInterval(timer);
  void refresh();
  timer=setInterval(()=>void refresh(),4*60*60*1000);
  return()=>{generation++;checking=false;if(timer!==undefined)clearInterval(timer);timer=undefined;listeners.clear();};
}
function useUpdates(){
  const [,render]=useState(0);
  useEffect(()=>{const cb=()=>render(x=>x+1);listeners.add(cb);cb();return()=>{listeners.delete(cb);};},[]);
  return {info,checking};
}
// This route is available on current Decky Loader but is not in @decky/api.
// Do not bypass native confirmation or directly overwrite/uninstall the running plugin.
type LoaderRouter={call:(route:string,...args:unknown[])=>Promise<unknown>};
function nativeRouter(){return (window as unknown as {DeckyBackend?:LoaderRouter}).DeckyBackend;}
async function nativeInstall(p:Staged,expected:string,rollback:boolean){
  if(p.error)throw new Error(p.error);
  if(p.name!==title||p.version!==expected||p.rollback!==rollback||!p.hash||!p.artifact||
      !/^[a-f0-9]{64}$/.test(p.hash)||
      !/^file:\/\/\/[^\0\r\n]+\/\.local\/share\/decky-mod-manager\/updates\/(update|backup)-\d+\.\d+\.\d+-[a-f0-9]{64}\.zip$/.test(p.artifact)||
      !p.artifact.endsWith("-"+p.hash+".zip"))throw new Error("Paquet local non valide.");
  const router=nativeRouter();
  if(typeof router?.call!=="function")throw new Error("Installateur Decky indisponible. Mets Decky Loader à jour; le paquet vérifié est conservé.");
  const r=await router.call("utilities/install_plugin",p.artifact,p.name,p.version,p.hash,rollback?3:2);
  if(r===false||(r&&typeof r==="object"&&"success" in r&&(r as {success?:boolean}).success===false))
    throw new Error("Decky n'a pas accepté la demande.");
}
export function UpdateIcon(){
  const {info}=useUpdates();
  return <span style={{fontWeight:900,fontSize:14,position:"relative"}}>MOD{info.available&&<span style={{position:"absolute",right:-4,top:-4,width:7,height:7,borderRadius:"50%",background:colors.green}}/>}</span>;
}
export function Updates(){
  const {info,checking}=useUpdates();
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const note=(v:React.ReactNode,c=colors.muted)=><div style={{fontSize:12,color:c,whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{v}</div>;
  const install=async(v:string,rollback:boolean)=>{
    setBusy(true);setMessage("");
    try{
      if(typeof nativeRouter()?.call!=="function")throw new Error("Mets Decky Loader à jour pour utiliser l'installation native.");
      const p=await stage(v,rollback);
      await nativeInstall(p,v,rollback);
      setMessage("Confirme dans Decky. Après installation, ferme puis rouvre ce menu pour afficher la nouvelle version.");
    }catch(e){setMessage(String(e));}finally{setBusy(false);}
  };
  const ask=(v:string,rollback:boolean)=>showModal(<ConfirmModal strTitle={rollback?"Revenir à "+v:"Mettre à jour vers "+v}
     strDescription="Ferme les jeux et termine toute opération de mods. Le paquet sera contrôlé, la version locale sauvegardée, puis Decky te demandera de confirmer. Aucun fichier de jeu ni sauvegarde n'est modifié par cette mise à jour."
     onOK={()=>void install(v,rollback)} />);
  return <PanelSection title="MISES À JOUR">
    <PanelSectionRow>{note("Version installée : "+(info.installed||VERSION))}</PanelSectionRow>
    {checking&&<PanelSectionRow>{note("Vérification sur GitHub…")}</PanelSectionRow>}
    {info.error&&<PanelSectionRow>{note(info.error,colors.yellow)}</PanelSectionRow>}
    {!checking&&!info.error&&!info.available&&<PanelSectionRow>{note(info.unpublished?"Première release GitHub en attente.":info.latest?"✓ À jour (GitHub : "+info.latest+")":"Recherche en attente.",colors.green)}</PanelSectionRow>}
    {info.available&&<PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:10}}>
      <strong style={{color:colors.green}}>Nouvelle version {info.latest}</strong>
      {note(info.size!==undefined?formatBytes(info.size)+" à télécharger":"")}
      {info.notes&&note(info.notes)}
    </div></PanelSectionRow>}
    {info.available&&info.latest&&<PanelSectionRow><ButtonItem layout="below" description="Téléchargement vérifié et installation via Decky." disabled={busy||checking} onClick={()=>ask(info.latest!,false)}>{busy?"Préparation…":"Installer la mise à jour"}</ButtonItem></PanelSectionRow>}
    <PanelSectionRow><ButtonItem disabled={checking||busy} onClick={()=>void refresh(true)}>Rechercher une mise à jour</ButtonItem></PanelSectionRow>
    {info.rollback&&<PanelSectionRow><ButtonItem disabled={busy||checking} layout="below" description="Copie locale de secours. Les fichiers des jeux sont conservés." onClick={()=>ask(info.rollback!,true)}>Revenir à {info.rollback}</ButtonItem></PanelSectionRow>}
    {message&&<PanelSectionRow>{note(message,colors.yellow)}</PanelSectionRow>}
    <PanelSectionRow>{note("Source : OneimadO/decky-mod-manager · vérification au chargement et toutes les 4 h. Aucun téléchargement de mise à jour sans ton accord.")}</PanelSectionRow>
  </PanelSection>;
}
