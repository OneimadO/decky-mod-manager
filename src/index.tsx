import React, {useEffect,useState,useRef} from "react";
import {ButtonItem,PanelSection,PanelSectionRow,TextField,ConfirmModal,showModal,staticClasses} from "@decky/ui";
import {callable,definePlugin,toaster} from "@decky/api";
import {title,colors,VERSION,formatBytes,Measure} from "./common";
import {Updates,UpdateIcon,startUpdates} from "./updates";
import {GTAIV} from "./games/gtaiv";

type Game={id:string;name:string;provider:string;steam:boolean;appid?:string;path?:string;executable?:string;path_kind?:string;hint?:string;adapter?:string;supported:boolean;enabled:boolean;can_enable:boolean;manual?:boolean;declared_bytes?:number;install_root?:string};
type Result={games:Game[];warnings:string[];error?:string};
type Reply={ok:boolean;message:string};
const measureGame=callable<[string,boolean],Measure>("measure_game");
const getGames=callable<[],Result>("get_games");
const enable=callable<[string,boolean],Reply>("enable_game");
const addManual=callable<[string,string],Reply>("add_manual");
const associate=callable<[string,string],Reply>("associate_path");
const forget=callable<[string],Reply>("forget_manual");
type Filter="supported"|"all"|"steam"|"nonsteam"|"enabled";
const filters:{key:Filter;label:string}[]=[{key:"supported",label:"Compatibles"},{key:"all",label:"Tous"},{key:"steam",label:"Steam"},{key:"nonsteam",label:"Non-Steam"},{key:"enabled",label:"Activés"}];
function Content(){
  const [games,setGames]=useState<Game[]>([]);
  const [sizes,setSizes]=useState<Record<string,Measure>>({});
  const [measuring,setMeasuring]=useState(false);
  const [storageEpoch,setStorageEpoch]=useState(0);
  const [selected,setSelected]=useState("");
  const [catalog,setCatalog]=useState("");
  const [err,setErr]=useState("");
  const [warnings,setWarnings]=useState<string[]>([]);
  const [busy,setBusy]=useState(true);
  const [filter,setFilter]=useState<Filter>("all");
  const [query,setQuery]=useState("");
  const [page,setPage]=useState(0);
  const [editing,setEditing]=useState("");
  const [name,setName]=useState("");
  const [path,setPath]=useState("");
  const alive=useRef(true);
  const note=(v:React.ReactNode,color=colors.muted)=><div style={{fontSize:12,color,lineHeight:"1.5",overflowWrap:"anywhere",whiteSpace:"pre-wrap",padding:"4px 0"}}>{v}</div>;
  const load=async()=>{
    setBusy(true);setErr("");
    try{const r=await getGames();if(alive.current){setGames(r.games||[]);setWarnings(r.warnings||[]);setErr(r.error||"");setSizes({});setStorageEpoch(n=>n+1);}}
    catch(e){if(alive.current)setErr(String(e));}
    finally{if(alive.current)setBusy(false);}
  };
  useEffect(()=>{alive.current=true;void load();return()=>{alive.current=false;};},[]);
  const mutate=async(fn:()=>Promise<Reply>,after?:()=>void)=>{
    setBusy(true);setErr("");
    try{const r=await fn();if(!r.ok){setErr(r.message);return;}
      toaster.toast({title,body:r.message});after?.();await load();
    }catch(e){setErr(String(e));}
    finally{setBusy(false);}
  };
  const g=games.find(x=>x.id===selected);
  const active=games.find(x=>x.id===catalog);
  const allVisible=games.filter(x=>(filter==="all"||filter==="steam"&&x.steam||filter==="nonsteam"&&!x.steam||filter==="supported"&&x.supported||filter==="enabled"&&x.enabled)&&(!query||x.name.toLowerCase().includes(query.toLowerCase())));
  const pageIndex=Math.min(page,Math.max(0,Math.ceil(allVisible.length/16)-1));
  const visibleIds=allVisible.slice(pageIndex*16,(pageIndex+1)*16).filter(x=>x.path).map(x=>x.id).join(",");
  useEffect(()=>{
    let stop=false;
    if(catalog)return;
    const ids=selected?[selected]:visibleIds.split(",").filter(Boolean);
    void (async()=>{for(const id of ids){if(stop)return;try{const r=await measureGame(id,false);if(!stop&&alive.current)setSizes(old=>({...old,[id]:r}));}catch{}}})();
    return()=>{stop=true;};
  },[visibleIds,selected,catalog,storageEpoch]);
  const sizeText=(x:Game)=>{
    const m=sizes[x.id];
    if(m&&!m.error)return (m.complete?"":"≥ ")+formatBytes(m.bytes)+" sur disque"+(m.complete?"":" (partiel)");
    if(x.declared_bytes!==undefined)return formatBytes(x.declared_bytes)+" · estimation Steam";
    return x.path?"Taille à mesurer":"Taille inconnue";
  };
  const measureSelected=async(id:string)=>{
    setMeasuring(true);try{const r=await measureGame(id,true);if(alive.current)setSizes(old=>({...old,[id]:r}));}catch(e){if(alive.current)setErr(String(e));}finally{if(alive.current)setMeasuring(false);}
  };
  if(active?.adapter==="gtaiv"&&active.enabled)return <GTAIV gameId={active.id} onBack={()=>{setCatalog("");void load();}}/>;
  const status=(x:Game)=>x.enabled?"✓ Gestion activée":x.can_enable?"✓ Pris en charge":x.supported?"⚠ À configurer":"Non pris en charge";
  const pathForm=(id:string)=> <>
      {id==="new"&&<PanelSectionRow><TextField label="Nom du jeu" value={name} onChange={e=>setName(e.target.value)}/></PanelSectionRow>}
      <PanelSectionRow><TextField label="Dossier d’installation" placeholder="/home/deck/Games/Mon jeu" value={path} onChange={e=>setPath(e.target.value)}/></PanelSectionRow>
      <PanelSectionRow><ButtonItem disabled={busy||!path.trim()||(id==="new"&&!name.trim())} onClick={()=>void mutate(()=>id==="new"?addManual(name,path):associate(id,path),()=>{setEditing("");setPath("");setName("");})}>Enregistrer le dossier</ButtonItem></PanelSectionRow>
      <PanelSectionRow><ButtonItem disabled={busy} onClick={()=>setEditing("")}>Annuler</ButtonItem></PanelSectionRow>
    </>;
  if(g)return <div><PanelSection title="FICHE DU JEU">
      <PanelSectionRow><ButtonItem onClick={()=>{setSelected("");setEditing("");}}>← Bibliothèque</ButtonItem></PanelSectionRow>
      <PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:12}}>
        <strong>{g.name}</strong>{note(g.provider)}
        {note(status(g),g.can_enable?colors.green:g.supported?colors.yellow:colors.muted)}
        {note("Installation : "+(g.path||"Non résolue"))}
        {note(sizeText(g),colors.green)}
        {sizes[g.id]?.free!==undefined&&note(formatBytes(sizes[g.id].free!)+" libres sur ce disque")}
        {note("Taille du dossier installé, mods/archives présents inclus ; préfixe Proton et shaders externes non inclus.")}
        {g.path_kind&&note("Source du chemin : "+g.path_kind)}
        {g.executable&&note("Exécutable : "+g.executable)}
        {g.hint&&note(g.hint,colors.yellow)}
        {!g.supported&&note("Aucun catalogue compatible pour cette édition. Aucun mod ne sera installé automatiquement.")}
      </div></PanelSectionRow>
      {err&&<PanelSectionRow>{note(err,colors.red)}</PanelSectionRow>}
      {g.path&&<PanelSectionRow><ButtonItem disabled={measuring} onClick={()=>void measureSelected(g.id)}>{measuring?"Mesure…":"Actualiser la taille sur disque"}</ButtonItem></PanelSectionRow>}
      {g.can_enable&&!g.enabled&&<PanelSectionRow><ButtonItem disabled={busy} layout="below" description="Ajoute le jeu à Mes jeux activés. Ne modifie aucun fichier de jeu." onClick={()=>void mutate(()=>enable(g.id,true))}>Activer la gestion des mods</ButtonItem></PanelSectionRow>}
      {g.enabled&&<>
        <PanelSectionRow><ButtonItem disabled={busy} description="Choisir, installer, désactiver et vérifier les mods." layout="below" onClick={()=>setCatalog(g.id)}>Ouvrir le catalogue de mods →</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem disabled={busy} layout="below" description="Masque la gestion ; les mods installés sont conservés." onClick={()=>showModal(<ConfirmModal strTitle="Désactiver la gestion ?" strDescription="Ne désinstalle ni le jeu ni ses mods. Pour retirer des mods, utilise d’abord le catalogue." onOK={()=>void mutate(()=>enable(g.id,false))}/>)}>Désactiver la gestion</ButtonItem></PanelSectionRow>
      </>}
      {!g.steam&&editing!==g.id&&<PanelSectionRow><ButtonItem disabled={busy} onClick={()=>{setEditing(g.id);setPath(g.path||"");}}>{g.path?"Modifier / confirmer le dossier":"Associer le dossier du jeu"}</ButtonItem></PanelSectionRow>}
      {editing===g.id&&pathForm(g.id)}
      {g.manual&&<PanelSectionRow><ButtonItem disabled={busy} description="Retire uniquement la fiche, sans supprimer de fichiers." onClick={()=>showModal(<ConfirmModal strTitle="Retirer cette fiche ?" strDescription="Le jeu et son dossier restent intacts." onOK={()=>void mutate(()=>forget(g.id),()=>setSelected(""))}/>)}>Retirer de la bibliothèque</ButtonItem></PanelSectionRow>}
    </PanelSection></div>;
  const visible=games.filter(x=>(filter==="all"||filter==="steam"&&x.steam||filter==="nonsteam"&&!x.steam||filter==="supported"&&x.supported||filter==="enabled"&&x.enabled)&&(!query||x.name.toLowerCase().includes(query.toLowerCase())));
  const limit=16;const p=Math.min(page,Math.max(0,Math.ceil(visible.length/limit)-1));
  const cycleFilter=()=>{const i=filters.findIndex(x=>x.key===filter);setFilter(filters[(i+1)%filters.length].key);setPage(0);};
  return <div>
    <Updates/>
    <PanelSection title="BIBLIOTHÈQUE LOCALE">
      <PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:12}}>
        <strong>Decky Mod Manager</strong>
        {note("v"+VERSION+" · "+games.length+" installations détectées")}
        {note(games.filter(x=>x.steam).length+" Steam · "+games.filter(x=>!x.steam).length+" non-Steam")}
        {note(games.filter(x=>x.supported).length+" prises en charge · "+games.filter(x=>x.enabled).length+" activées",colors.green)}
      </div></PanelSectionRow>
      {err&&<PanelSectionRow>{note(err,colors.red)}</PanelSectionRow>}
      <PanelSectionRow><ButtonItem disabled={busy} onClick={()=>void load()}>{busy?"Détection…":"Actualiser la bibliothèque"}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><TextField label="Rechercher un jeu" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}} bShowClearAction/></PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={cycleFilter}>Filtre : {filters.find(x=>x.key===filter)?.label} ↻</ButtonItem></PanelSectionRow>
      {!visible.length&&!busy&&<PanelSectionRow>{note("Aucune installation correspondant à ce filtre.")}</PanelSectionRow>}
      {visible.slice(p*limit,(p+1)*limit).map(x=><PanelSectionRow key={x.id}><ButtonItem layout="below" description={<div><span style={{color:x.can_enable?colors.green:x.supported?colors.yellow:colors.muted}}>{status(x)}</span><div>{x.provider} · {x.path?"Dossier détecté":"Dossier à associer"}</div><div>{sizeText(x)}</div></div>} onClick={()=>{setSelected(x.id);setErr("");setEditing("");}}>{x.name} →</ButtonItem></PanelSectionRow>)}
      {visible.length>limit&&<PanelSectionRow><ButtonItem onClick={()=>setPage((p+1)%Math.ceil(visible.length/limit))}>Page {p+1}/{Math.ceil(visible.length/limit)} · suivante</ButtonItem></PanelSectionRow>}
      {warnings.map((w,i)=><PanelSectionRow key={i}>{note(w,colors.yellow)}</PanelSectionRow>)}
    </PanelSection>
    <PanelSection title="AJOUTER UN JEU NON-STEAM">
      <PanelSectionRow>{note("Steam, raccourcis non-Steam, Heroic / Legendary et Lutris détectés en lecture seule. Si ton jeu reste introuvable, indique son dossier ici.")}</PanelSectionRow>
      {editing==="new"?pathForm("new"):<PanelSectionRow><ButtonItem disabled={busy} onClick={()=>{setEditing("new");setPath("");setName("");}}>Ajouter manuellement</ButtonItem></PanelSectionRow>}
      <PanelSectionRow>{note("Les jeux non pris en charge sont affichés, pas modifiés. Notre catalogue de mods local ne s’abonne pas au Steam Workshop.")}</PanelSectionRow>
    </PanelSection>
  </div>;
}
export default definePlugin(()=>{const stop=startUpdates();return {name:title,title:<div className={staticClasses.Title}>Decky Mod Manager</div>,content:<Content/>,icon:<UpdateIcon/>,onDismount(){stop();}};});
