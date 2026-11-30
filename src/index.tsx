import React, {useEffect,useRef,useState} from "react";
import {ButtonItem,PanelSection,PanelSectionRow,ConfirmModal,showModal,staticClasses} from "@decky/ui";
import {callable,definePlugin,toaster} from "@decky/api";

import {Status,getStatus,title,colors} from "./common";
import {GTAIV} from "./games/gtaiv";
type Game={id:string;name:string;provider:string;appid:string};
const getGames=callable<[],Game[]>("get_games");
function Content(){
  const [games,setGames]=useState<Game[]>([]);
  const [selected,setSelected]=useState("");
  const [err,setErr]=useState("");
  const [statuses,setStatuses]=useState<Record<string,Status>>({});
  useEffect(()=>{let active=true;
    const load=async()=>{
      try{
        const list=await getGames();if(!active)return;setGames(list);
        for(const g of list){const st=await getStatus(g.id);if(active)setStatuses(prev=>({...prev,[g.id]:st}));}
      }catch(e){if(active)setErr(String(e));}
    };
    void load();return()=>{active=false;};
  },[selected]);
  if(selected==="gtaiv")return <GTAIV gameId={selected} onBack={()=>setSelected("")}/>;
  return <div>
    <PanelSection title="MES JEUX">
      <PanelSectionRow><div style={{background:colors.surface,borderRadius:8,padding:12}}><strong>Decky Mod Manager</strong><div style={{fontSize:12,color:colors.muted,marginTop:8}}>v0.2.0 bêta · Un seul plugin, plusieurs jeux. Sélectionne un jeu pour gérer ses mods.</div></div></PanelSectionRow>
      {err&&<PanelSectionRow>{err}</PanelSectionRow>}
      {games.map(g=><PanelSectionRow key={g.id}><ButtonItem layout="below" description={g.provider+" · "+(statuses[g.id]?.ready?Object.keys(statuses[g.id].stages).length+" modules suivis":statuses[g.id]?"Jeu ou préfixe à préparer":"Détection…")} onClick={()=>setSelected(g.id)}>{g.name} →</ButtonItem></PanelSectionRow>)}
      <PanelSectionRow><div style={{fontSize:12,color:colors.muted}}>Autres jeux : futurs modules Steam / non-Steam. Aucun mod non pris en charge n'est modifié.</div></PanelSectionRow>
    </PanelSection>
  </div>;
}
export default definePlugin(()=>({name:title,title:<div className={staticClasses.Title}>Decky Mod Manager</div>,content:<Content/>,icon:<span style={{fontWeight:900,fontSize:14}}>MOD</span>,onDismount(){}}));
